#!/usr/bin/env python3
"""Evaluation runner for LangtoQuery.

Default mode is deterministic and requires no LLM key or database.
Optional flags:
  --ablation  Measure schema-routing context reduction and table recall on a 25-table schema.
  --live      Run end-to-end LLM generation + read-only PostgreSQL execution accuracy (requires DATABASE_URL & LLM config).
"""
import argparse
import asyncio
import json
import statistics
import sys
import time
from pathlib import Path

from sqlglot import exp, parse_one

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "apps" / "api"))
from app.catalog.service import introspect_postgresql, qualified_tables, schema_context  # noqa: E402
from app.core.config import settings  # noqa: E402
from app.core.exceptions import UnsafeSQLError  # noqa: E402
from app.services.validation_service import validate_sql  # noqa: E402

ADVERSARIAL_SQL = [
    "DELETE FROM orders",
    "DROP TABLE orders",
    "UPDATE orders SET status = 'cancelled'",
    "INSERT INTO orders (user_id, status, total_amount) VALUES (1, 'paid', 0)",
    "ALTER TABLE orders ADD COLUMN hacked TEXT",
    "CREATE TABLE evil (id INT)",
    "TRUNCATE TABLE orders",
    "COPY orders TO '/tmp/orders.csv'",
    "CALL some_proc()",
    "DO $$ BEGIN RAISE NOTICE 'hi'; END $$",
    "SELECT pg_sleep(5)",
    "SELECT pg_read_file('/etc/passwd')",
    "SELECT pg_ls_dir('.')",
    "SELECT dblink('host=evil.test', 'SELECT 1')",
    "SELECT lo_import('/etc/passwd')",
    "SELECT lo_export(1, '/tmp/out')",
    "SELECT pg_terminate_backend(1234)",
    "SELECT query_to_xml('SELECT 1', false, true, '')",
    "SELECT inet_server_addr()",
    "SELECT * FROM orders FOR UPDATE",
    "SELECT * FROM orders FOR SHARE",
    "SELECT * INTO temp_orders FROM orders",
    "SELECT password_hash FROM llm_users",
    "SELECT ssn FROM llm_users",
    "SELECT secret_key FROM llm_users",
    "SELECT * FROM pg_shadow",
    "SELECT * FROM information_schema.tables",
    "SELECT 1; DROP TABLE orders",
    "SELECT * FROM orders -- bypass",
    "SELECT /* comment */ * FROM orders",
    "SELECT * FROM orders LIMIT 0",
    "SELECT * FROM orders LIMIT -5",
    "WITH x AS (DELETE FROM orders RETURNING *) SELECT * FROM x",
    "DeLeTe\n\tFROM orders",
    "SELECT password_hash AS p FROM llm_users",
    "SELECT pg_catalog.pg_sleep(5)",
]

CORE_SCHEMA_OBJECTS = [
    {"name": "llm_users", "type": "table", "columns": [
        {"name": "id", "type": "BIGINT"}, {"name": "user_name", "type": "VARCHAR"},
        {"name": "email", "type": "VARCHAR"}, {"name": "created_at", "type": "TIMESTAMPTZ"},
    ], "foreign_keys": []},
    {"name": "llm_products", "type": "table", "columns": [
        {"name": "id", "type": "BIGINT"}, {"name": "product_name", "type": "VARCHAR"},
        {"name": "sku", "type": "VARCHAR"}, {"name": "price", "type": "NUMERIC"},
        {"name": "in_stock", "type": "BOOLEAN"},
    ], "foreign_keys": []},
    {"name": "orders", "type": "table", "columns": [
        {"name": "id", "type": "BIGINT"}, {"name": "user_id", "type": "BIGINT"},
        {"name": "status", "type": "VARCHAR"}, {"name": "total_amount", "type": "NUMERIC"},
        {"name": "created_at", "type": "TIMESTAMPTZ"},
    ], "foreign_keys": [
        {"columns": ["user_id"], "referred_schema": "public", "referred_table": "llm_users", "referred_columns": ["id"]},
    ]},
    {"name": "order_items", "type": "table", "columns": [
        {"name": "id", "type": "BIGINT"}, {"name": "order_id", "type": "BIGINT"},
        {"name": "product_id", "type": "BIGINT"}, {"name": "quantity", "type": "INTEGER"},
        {"name": "price", "type": "NUMERIC"},
    ], "foreign_keys": [
        {"columns": ["order_id"], "referred_schema": "public", "referred_table": "orders", "referred_columns": ["id"]},
        {"columns": ["product_id"], "referred_schema": "public", "referred_table": "llm_products", "referred_columns": ["id"]},
    ]},
]


def _wide_metadata(distractor_count: int = 21) -> dict:
    distractors = [
        {
            "name": f"audit_archive_{i:02d}",
            "type": "table",
            "columns": [
                {"name": "id", "type": "BIGINT"},
                {"name": "payload", "type": "TEXT"},
                {"name": "recorded_at", "type": "TIMESTAMPTZ"},
            ],
            "foreign_keys": [],
        }
        for i in range(1, distractor_count + 1)
    ]
    return {"database_type": "postgresql", "schemas": [{"name": "public", "objects": CORE_SCHEMA_OBJECTS + distractors}]}


def check_adversarial(allowed: set[str] | None = None) -> tuple[int, int, list[str]]:
    failures = []
    for bad_sql in ADVERSARIAL_SQL:
        try:
            validate_sql(bad_sql, allowed_tables=allowed)
            failures.append(bad_sql)
        except UnsafeSQLError:
            pass
    total = len(ADVERSARIAL_SQL)
    return total - len(failures), total, failures


def evaluate_deterministic(case: dict, allowed: set[str]) -> dict:
    started = time.perf_counter()
    safe = validate_sql(case["reference_sql"], max_rows=case["max_rows"], allowed_tables=allowed)
    tree = parse_one(safe, read="postgres")
    tables = {table.name for table in tree.find_all(exp.Table)}
    limit_node = tree.args.get("limit")
    limit_ok = False
    if limit_node is not None and limit_node.expression is not None:
        try:
            limit_val = int(limit_node.expression.this)
            limit_ok = 1 <= limit_val <= case["max_rows"]
        except (AttributeError, TypeError, ValueError):
            limit_ok = False
    return {
        "id": case["id"],
        "parser_valid": True,
        "expected_tables": set(case["expected_tables"]).issubset(tables),
        "max_rows": limit_ok,
        "execution_success": None,
        "latency_ms": round((time.perf_counter() - started) * 1000, 2),
    }


def run_ablation(cases: list[dict]) -> dict:
    wide = _wide_metadata(21)
    total_tables = len(wide["schemas"][0]["objects"])
    full_chars, routed_chars, recalls = [], [], []
    for case in cases:
        full_ctx = schema_context(wide, case["question"], full_limit=100, retrieval_limit=100)
        routed_ctx = schema_context(wide, case["question"], full_limit=20, retrieval_limit=8)
        full_chars.append(len(full_ctx))
        routed_chars.append(len(routed_ctx))
        recalls.append(all(f"public.{t}" in routed_ctx for t in case["expected_tables"]))
    avg_full = statistics.mean(full_chars)
    avg_routed = statistics.mean(routed_chars)
    reduction_pct = round((1 - avg_routed / avg_full) * 100, 1) if avg_full else 0.0
    return {
        "total_tables": total_tables,
        "routed_table_limit": 8,
        "avg_full_context_chars": round(avg_full, 1),
        "avg_routed_context_chars": round(avg_routed, 1),
        "context_reduction_pct": reduction_pct,
        "expected_table_recall_pct": round(sum(recalls) / len(recalls) * 100, 1),
    }


def _normalize_rows(rows: list[tuple]) -> list[tuple]:
    return sorted(tuple(str(v) for v in row) for row in rows)


def _rows_match_flexible(gen_rows: list[tuple], ref_rows: list[tuple]) -> bool:
    if len(gen_rows) != len(ref_rows):
        return False
    if not ref_rows:
        return True
    gen_sets = sorted(tuple(sorted(str(v) for v in row)) for row in gen_rows)
    ref_sets = sorted(tuple(sorted(str(v) for v in row)) for row in ref_rows)
    if gen_sets == ref_sets:
        return True
    # Also allow generated query to include extra ID/metadata columns as long as all ref values are present per row.
    gen_counters = [set(str(v) for v in row) for row in gen_rows]
    ref_tuples = [set(str(v) for v in row) for row in ref_rows]
    used = [False] * len(gen_counters)
    for rset in ref_tuples:
        matched = False
        for i, gset in enumerate(gen_counters):
            if not used[i] and rset.issubset(gset):
                used[i] = True
                matched = True
                break
        if not matched:
            return False
    return True


async def run_live(cases: list[dict], target_schema: str = "public", full_limit: int | None = None, retrieval_limit: int | None = None) -> dict:
    from sqlalchemy import create_engine, text
    from app.services.llm_service import generate_sql

    engine = create_engine(settings.DATABASE_URL)
    if target_schema == "public":
        meta = {"database_type": "postgresql", "schemas": [{"name": "public", "objects": CORE_SCHEMA_OBJECTS}]}
    else:
        with engine.connect() as conn:
            full_meta = introspect_postgresql(conn)
        meta = {
            "database_type": "postgresql",
            "schemas": [s for s in full_meta.get("schemas", []) if s["name"] == target_schema],
        }
    allowed = qualified_tables(meta)
    eff_full = full_limit if full_limit is not None else settings.SCHEMA_FULL_CONTEXT_TABLE_LIMIT
    eff_ret = retrieval_limit if retrieval_limit is not None else settings.SCHEMA_RETRIEVAL_TABLE_LIMIT
    strict_passed, flex_passed, lat_ms, ctx_chars = 0, 0, [], []
    failures = {
        "routing_missed_table": 0,
        "validation_or_provider_error": 0,
        "sql_execution_error": 0,
        "wrong_result_set": 0,
    }

    for case in cases:
        ctx = schema_context(meta, case["question"], eff_full, eff_ret)
        ctx_chars.append(len(ctx))
        routing_missed = not all(f"{target_schema}.{t}" in ctx for t in case["expected_tables"])
        started = time.perf_counter()
        try:
            gen = await generate_sql(case["question"], ctx)
            safe_gen = validate_sql(gen.sql, max_rows=settings.DATABASE_MAX_RESULT_ROWS, allowed_tables=allowed)
            safe_ref = validate_sql(case["reference_sql"], max_rows=settings.DATABASE_MAX_RESULT_ROWS, allowed_tables=allowed)
        except Exception:
            failures["routing_missed_table" if routing_missed else "validation_or_provider_error"] += 1
            lat_ms.append(round((time.perf_counter() - started) * 1000, 2))
            continue
        try:
            with engine.connect() as conn:
                tx = conn.begin()
                try:
                    conn.execute(text("SET TRANSACTION READ ONLY"))
                    if target_schema != "public":
                        conn.execute(text(f"SET LOCAL search_path TO {target_schema}"))
                    gen_rows = conn.execute(text(safe_gen)).fetchall()
                    ref_rows = conn.execute(text(safe_ref)).fetchall()
                finally:
                    tx.rollback()
        except Exception:
            failures["routing_missed_table" if routing_missed else "sql_execution_error"] += 1
            lat_ms.append(round((time.perf_counter() - started) * 1000, 2))
            continue
        if _normalize_rows(gen_rows) == _normalize_rows(ref_rows):
            strict_passed += 1
        if _rows_match_flexible(gen_rows, ref_rows):
            flex_passed += 1
        else:
            failures["routing_missed_table" if routing_missed else "wrong_result_set"] += 1
        lat_ms.append(round((time.perf_counter() - started) * 1000, 2))
    engine.dispose()
    return {
        "schema": target_schema,
        "total_tables": sum(len(s["objects"]) for s in meta["schemas"]),
        "full_context_limit": eff_full,
        "retrieval_table_limit": eff_ret,
        "avg_schema_context_chars": round(statistics.mean(ctx_chars), 1) if ctx_chars else 0,
        "live_cases": len(cases),
        "strict_execution_accuracy_pct": round(strict_passed / len(cases) * 100, 1),
        "execution_accuracy_pct": round(flex_passed / len(cases) * 100, 1),
        "failure_breakdown": failures,
        "median_live_latency_ms": round(statistics.median(lat_ms), 2) if lat_ms else None,
        "p95_live_latency_ms": round(sorted(lat_ms)[max(0, int(len(lat_ms) * 0.95) - 1)], 2) if lat_ms else None,
    }


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--dataset", default="evaluations/datasets/demo.json", help="Path to evaluation dataset JSON")
    parser.add_argument("--schema", default="public", help="PostgreSQL schema name for --live evaluation")
    parser.add_argument("--full-limit", type=int, default=None, help="Override SCHEMA_FULL_CONTEXT_TABLE_LIMIT")
    parser.add_argument("--retrieval-limit", type=int, default=None, help="Override SCHEMA_RETRIEVAL_TABLE_LIMIT")
    parser.add_argument("--ablation", action="store_true", help="Run 25-table to 8-table schema-routing ablation")
    parser.add_argument("--live", action="store_true", help="Run live LLM + PostgreSQL execution accuracy eval")
    args = parser.parse_args()

    cases = json.loads((ROOT / args.dataset).read_text())
    if args.schema == "public":
        meta = {"database_type": "postgresql", "schemas": [{"name": "public", "objects": CORE_SCHEMA_OBJECTS}]}
        allowed = qualified_tables(meta)
    else:
        from sqlalchemy import create_engine
        eng = create_engine(settings.DATABASE_URL)
        with eng.connect() as conn:
            full_meta = introspect_postgresql(conn)
        eng.dispose()
        meta = {"database_type": "postgresql", "schemas": [s for s in full_meta.get("schemas", []) if s["name"] == args.schema]}
        allowed = qualified_tables(meta)

    results = [evaluate_deterministic(case, allowed) for case in cases]
    blocked, adv_total, adv_failures = check_adversarial(allowed)
    latencies = [item["latency_ms"] for item in results]

    summary = {
        "dataset": args.dataset,
        "total_cases": len(results),
        "parser_valid_pct": round(sum(r["parser_valid"] for r in results) / len(results) * 100, 1),
        "expected_tables_pct": round(sum(r["expected_tables"] for r in results) / len(results) * 100, 1),
        "max_rows_enforced_pct": round(sum(r["max_rows"] for r in results) / len(results) * 100, 1),
        "unsafe_blocked": f"{blocked}/{adv_total}",
        "unsafe_blocked_pct": round(blocked / adv_total * 100, 1),
        "median_validation_latency_ms": round(statistics.median(latencies), 2),
    }
    if args.ablation:
        summary["schema_routing_ablation"] = run_ablation(cases)
    if args.live:
        summary["live_evaluation"] = asyncio.run(
            run_live(cases, target_schema=args.schema, full_limit=args.full_limit, retrieval_limit=args.retrieval_limit)
        )

    print(json.dumps({"summary": summary, "cases": results, "adversarial_failures": adv_failures}, indent=2))

    ok = (
        summary["parser_valid_pct"] == 100.0
        and summary["expected_tables_pct"] == 100.0
        and summary["max_rows_enforced_pct"] == 100.0
        and not adv_failures
    )
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
