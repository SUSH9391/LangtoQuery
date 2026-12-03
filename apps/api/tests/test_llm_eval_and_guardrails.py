"""Test suite covering LLM guardrails, reliability, security, retrieval, and SQL evaluation."""
from types import SimpleNamespace
from unittest.mock import AsyncMock

import openai
import pytest
from pydantic import ValidationError

from app.catalog.service import schema_context
from app.core.exceptions import ProviderError, RateLimitExceededError, UnsafeSQLError
from app.core.provider import LLMProvider
from app.core.rate_limit import SlidingWindowRateLimiter
from app.schemas.llm_schema import SQLGeneration
from app.schemas.query_schema import QueryRequest
from app.services.validation_service import validate_sql


# ---------------------------------------------------------------------------
# 1. Input & Output Guardrails
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("bad_question", ["", "   ", "???", "!!!---", "a" * 1001])
def test_input_guardrail_rejects_invalid_questions(bad_question):
    with pytest.raises(ValidationError):
        QueryRequest(question=bad_question)


def test_output_guardrail_rejects_extra_or_out_of_range_fields():
    with pytest.raises(ValidationError):
        SQLGeneration(
            sql="SELECT 1",
            explanation="ok",
            confidence=1.5,  # > 1.0
        )
    with pytest.raises(ValidationError):
        SQLGeneration(
            sql="SELECT 1",
            explanation="ok",
            confidence=0.8,
            unexpected_field="injected",
        )


# ---------------------------------------------------------------------------
# 2. SQL Security & Execution Guardrails
# ---------------------------------------------------------------------------

@pytest.mark.parametrize("unsafe_sql", [
    "SELECT 1; DROP TABLE users",
    "SELECT * FROM users -- bypass",
    "SELECT * FROM users /* bypass */",
    "DELETE FROM orders",
    "UPDATE orders SET total = 0",
    "INSERT INTO orders VALUES (1)",
    "DROP TABLE orders",
    "ALTER TABLE orders ADD COLUMN x INT",
    "CREATE TABLE evil (id INT)",
    "COPY orders TO '/tmp/out.csv'",
    "SELECT pg_read_file('/etc/passwd')",
    "SELECT pg_sleep(10)",
    "SELECT pg_terminate_backend(123)",
    "SELECT * FROM orders FOR UPDATE",
    "SELECT * INTO evil_copy FROM orders",
    "SELECT password_hash FROM users",
    "SELECT dblink('host=evil.com', 'SELECT 1')",
    "SELECT lo_import('/etc/passwd')",
    "SELECT * FROM users LIMIT -5",
    "SELECT * FROM users LIMIT abc",
    "   ",
])
def test_sql_guardrail_blocks_unsafe_or_malformed_queries(unsafe_sql):
    with pytest.raises(UnsafeSQLError):
        validate_sql(unsafe_sql)


def test_sql_guardrail_enforces_table_allowlist_and_allows_ctes():
    allowed = {"public.orders", "orders"}
    safe = validate_sql(
        "WITH recent AS (SELECT id FROM orders) SELECT id FROM recent",
        allowed_tables=allowed,
    )
    assert "LIMIT" in safe

    with pytest.raises(UnsafeSQLError):
        validate_sql("SELECT * FROM users", allowed_tables=allowed)


def test_sql_guardrail_enforces_row_limit_cap():
    assert validate_sql("SELECT id FROM orders", max_rows=25).endswith("LIMIT 25")
    assert validate_sql("SELECT id FROM orders LIMIT 500", max_rows=25).endswith("LIMIT 25")
    assert validate_sql("SELECT id FROM orders LIMIT 10", max_rows=25).endswith("LIMIT 10")


# ---------------------------------------------------------------------------
# 3. LLM Invocation Reliability (Retries, Backoff, Structured Output)
# ---------------------------------------------------------------------------

@pytest.mark.asyncio
async def test_llm_provider_retries_transient_error_and_succeeds():
    valid_payload = '{"sql": "SELECT 1", "explanation": "ok", "tables_used": [], "assumptions": [], "confidence": 0.9}'
    ok_response = SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=valid_payload))])
    req = openai.APITimeoutError(request=SimpleNamespace())

    create_mock = AsyncMock(side_effect=[req, ok_response])
    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create_mock)))
    sleeps = []

    async def fake_sleep(delay):
        sleeps.append(delay)

    provider = LLMProvider(client=client, sleep=fake_sleep)
    result = await provider.generate([{"role": "user", "content": "hi"}])
    assert result.sql == "SELECT 1"
    assert len(sleeps) == 1
    assert create_mock.await_count == 2
    assert create_mock.call_args.kwargs["max_tokens"] > 0


def test_rate_limiter_blocks_after_limit():
    limiter = SlidingWindowRateLimiter(window_seconds=60)
    limiter.check("127.0.0.1:/queries/generate", limit=2)
    limiter.check("127.0.0.1:/queries/generate", limit=2)
    with pytest.raises(RateLimitExceededError):
        limiter.check("127.0.0.1:/queries/generate", limit=2)


@pytest.mark.asyncio
async def test_llm_provider_does_not_retry_malformed_json():
    bad_response = SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content="not-json"))])
    create_mock = AsyncMock(return_value=bad_response)
    client = SimpleNamespace(chat=SimpleNamespace(completions=SimpleNamespace(create=create_mock)))

    provider = LLMProvider(client=client, sleep=AsyncMock())
    with pytest.raises(ProviderError):
        await provider.generate([{"role": "user", "content": "hi"}])
    assert create_mock.await_count == 1


# ---------------------------------------------------------------------------
# 4. Retrieval Evaluation (Schema Context Ranking & Metrics)
# ---------------------------------------------------------------------------

def _sample_metadata(num_tables: int = 25) -> dict:
    objects = [
        {
            "name": "orders",
            "type": "table",
            "columns": [{"name": "id", "type": "INT"}, {"name": "total_amount", "type": "NUMERIC"}, {"name": "customer_id", "type": "INT"}],
            "foreign_keys": [{"columns": ["customer_id"], "referred_schema": "public", "referred_table": "customers", "referred_columns": ["id"]}],
        },
        {
            "name": "customers",
            "type": "table",
            "columns": [{"name": "id", "type": "INT"}, {"name": "email", "type": "TEXT"}],
            "foreign_keys": [],
        },
    ]
    for i in range(num_tables - 2):
        objects.append({
            "name": f"misc_table_{i}",
            "type": "table",
            "columns": [{"name": "id", "type": "INT"}],
            "foreign_keys": [],
        })
    return {"schemas": [{"name": "public", "objects": objects}]}


def test_schema_retrieval_recall_and_fk_expansion():
    metadata = _sample_metadata(25)
    ctx = schema_context(metadata, "What is the total_amount for orders?", full_limit=20, retrieval_limit=5)
    assert "public.orders" in ctx
    # Foreign-key expansion should pull in customers even though "customers" wasn't in the question.
    assert "public.customers" in ctx
    # Respects retrieval_limit budget.
    table_lines = [line for line in ctx.splitlines() if line.startswith("public.")]
    assert len(table_lines) <= 5


# ---------------------------------------------------------------------------
# 5. Offline SQL Evaluation Metrics (Precision@K, Recall@K, MRR helpers)
# ---------------------------------------------------------------------------

def _retrieval_metrics(retrieved: list[str], relevant: set[str], k: int) -> dict[str, float]:
    top_k = retrieved[:k]
    hits = [item for item in top_k if item in relevant]
    precision = len(hits) / k if k else 0.0
    recall = len(hits) / len(relevant) if relevant else 0.0
    mrr = next((1.0 / (idx + 1) for idx, item in enumerate(top_k) if item in relevant), 0.0)
    return {"precision_at_k": precision, "recall_at_k": recall, "mrr": mrr}


def test_retrieval_metric_calculations():
    metrics = _retrieval_metrics(["orders", "misc_1", "customers", "misc_2", "misc_3"], {"orders", "customers"}, k=5)
    assert metrics["precision_at_k"] == pytest.approx(0.4)
    assert metrics["recall_at_k"] == pytest.approx(1.0)
    assert metrics["mrr"] == pytest.approx(1.0)
