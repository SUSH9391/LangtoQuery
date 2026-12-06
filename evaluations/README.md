# LangtoQuery evaluations

`datasets/demo.json` contains 15 question/reference-SQL cases covering single-table aggregations, multi-table joins, `HAVING` filters, `DISTINCT` queries, and CTEs on the seeded schema.

- **Default deterministic mode** (no LLM key or database required):
  `python evaluations/runner.py`
  Checks PostgreSQL AST validity, table allowlist enforcement, `LIMIT` caps, validation latency, and a 29-case adversarial SQL suite.
- **Schema-routing ablation** (25 tables → 8 tables):
  `python evaluations/runner.py --ablation`
  Measures context-size reduction and expected-table recall for `schema_context()`.
- **Live end-to-end execution accuracy** (requires `DATABASE_URL` and configured `LLM_*`):
  `python evaluations/runner.py --live`
  Generates SQL via `generate_sql()`, validates it, executes both generated and reference SQL in read-only PostgreSQL transactions, and reports:
  - `strict_execution_accuracy_pct`: exact row-and-column tuple match.
  - `execution_accuracy_pct`: column-order- and superset-tolerant multiset match (all reference column values present per row).
  - `failure_breakdown`: categorizes misses into `routing_missed_table`, `validation_or_provider_error`, `sql_execution_error`, and `wrong_result_set`.
  - `p50` / `p95` end-to-end latency.
