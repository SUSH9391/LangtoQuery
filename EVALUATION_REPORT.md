# QueryMindAI — LLM Evaluation, Security & Readiness Report

## 1. Checklist Audit (What Exists vs. What's Missing)

| Area | Implemented in QueryMindAI | Missing / Gaps |
|---|---|---|
| **LLM Guardrails (Input)** | `QueryRequest` enforces length (`MAX_QUESTION_LENGTH=1000`) and requires alphanumeric characters. | No prompt-injection detection, PII detection/masking, content moderation, or rate limiting. |
| **LLM Guardrails (Output)** | Strict Pydantic `SQLGeneration` schema (`extra="forbid"`, `confidence` 0–1). | No hallucination/faithfulness check against returned rows, no refusal handling, no output sanitization. |
| **SQL Execution Guardrails** | `sqlglot` AST validation (`validate_sql`), single-statement `SELECT`/`WITH`, rejects DDL/DML/comments/unsafe functions, table allowlisting (BYOD), positive `LIMIT` cap, `SET TRANSACTION READ ONLY`, `statement_timeout`, `fetchmany` cap. | No column-level allowlisting (sensitive columns like `email`/`password_hash` can be queried), no row-level security (RLS). |
| **Reliable LLM Calls** | `temperature=0`, JSON mode, `LLM_TIMEOUT_SECONDS=30`, exponential backoff + jitter on transient errors (`408/409/429/5xx`), `LLM_FALLBACK_MODEL`. | No `max_tokens` limit, no token usage or cost tracking (`response.usage` ignored), no prompt versioning, no caching or streaming. |
| **Security** | Fernet-encrypted BYOD credentials, SSRF host validation (`validate_public_host`), port 5432 + SSL required, HMAC-signed session tokens, ownership checks, audit logging, `create_readonly_role.sql`. | `/auth/session` is anonymous (no real user auth/RBAC), no rate limiting on any endpoint, no dependency vulnerability scanning in CI. |
| **Retrieval & Generation Eval** | `evaluations/runner.py` checks `sqlglot` parsing, expected tables, `LIMIT`, and `DELETE` rejection on `demo.json`. | No Precision@K, Recall@K, MRR, nDCG@K for schema RAG or golden records; no execution-based SQL equivalence; no Faithfulness/Relevancy evals. |
| **Observability** | `X-Request-ID` propagation and request duration logging (`duration_ms`). | No breakdown of retrieval vs. LLM vs. DB latency, no token/cost metrics, no online evaluation or user feedback loop. |

---

## 2. Performance, Bugs & Security Gaps Found

1. **Unbounded LLM Output & Missing Cost/Token Telemetry** (`apps/api/app/core/provider.py`): `chat.completions.create()` omits `max_tokens` and discards `response.usage`, preventing token-budget enforcement and cost-per-request tracking.
2. **Incomplete Dangerous-Function Blocklist** (`apps/api/app/services/validation_service.py`): `validate_sql` only checks `exp.Anonymous` for 7 function names (`CALL`, `DO`, `PG_READ_FILE`, `PG_LS_DIR`, `DBLINK`, `LO_IMPORT`, `LO_EXPORT`). Expensive or side-effect functions like `pg_sleep`, `pg_terminate_backend`, `query_to_xml`, or `SELECT ... FOR UPDATE` / `SELECT ... INTO` should be explicitly blocked.
3. **Missing `allowed_tables` in Legacy `execute_query`** (`apps/api/app/services/query_service.py`): While `/api/v1/query` is disabled, `execute_query()` calls `validate_sql(generated.sql)` without `allowed_tables`, unlike `generate_draft()` and `execute_draft()`.
4. **Dead Code in `execute_query`** (`apps/api/app/services/query_service.py`, lines 76–77): `if isinstance(last_error, UnsafeSQLError): raise last_error` is unreachable because `UnsafeSQLError` is already re-raised on line 70.
5. **Swallowed Execution Error Details** (`apps/api/app/execution/service.py`, lines 39–40): `execute_draft` catches all `Exception`s and raises `DependencyError` without logging the underlying SQL/DB error, making production debugging difficult.
6. **No Rate Limiting**: Endpoints (`/api/v1/auth/session`, `/api/v1/queries/generate`, `/api/v1/queries/execute`) have no rate limiting, exposing the app to LLM cost abuse and DB DoS.
7. **Sequential Latency Overhead**: Each BYOD query requires two separate round-trips (`/queries/generate` -> `/queries/execute`), and `execute_draft` creates and disposes a new SQLAlchemy engine on every execution (`external_engine` + `engine.dispose()`), adding connection/TLS handshake latency.

---

## 3. What Is Pending (Prioritized Next Steps)

1. **Add Rate Limiting & Real Auth**: Protect `/queries/generate` and `/auth/session` with per-IP/user rate limits and replace anonymous sessions with real authentication + RBAC.
2. **Harden SQL & Column Guardrails**: Block `pg_sleep` / locking clauses (`FOR UPDATE`) / `SELECT INTO` in `validate_sql`, and add column-level redaction/allowlisting for PII columns.
3. **Add Token & Cost Observability**: Pass `max_tokens` in `LLMProvider.generate()`, log `prompt_tokens` / `completion_tokens`, and track retrieval/LLM/DB latency separately.
4. **Expand Offline Evaluation (`evaluations/runner.py`)**: Add execution-based SQL accuracy against a seeded Postgres test DB, retrieval metrics (Precision@K, Recall@K, MRR) for `schema_service.py` and `golden_record_service.py`, and adversarial prompt-injection test cases.
