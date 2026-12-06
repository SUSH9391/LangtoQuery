# LangtoQuery
> Ask questions, not SQL.

LangtoQuery is an open-source AI data workspace that lets users connect a read-only database and query it safely using natural language.

## Demo

https://github.com/user-attachments/assets/d2fe5011-b93d-47f4-a772-b717850ba462

## Current status

- Built **LangtoQuery**, a natural-language-to-SQL workspace evaluated on a 50-question, 22-table Spider `dev` PostgreSQL subset and a 29-case adversarial SQL suite, achieving **100% (29/29) unsafe-query blocking** and trading 2–4 percentage points of execution accuracy (`56.0%` vs. `60.0%`, or `54.0%` vs. `52.0%` strict) to cut schema prompt size by **60.7%** (22 → 8 tables) and median query latency by **25.8%** (2.04s → 1.52s).
- Designed a two-phase, defense-in-depth generation and execution pipeline that deliberately separates SQL drafting from execution via 15-minute expiring drafts tied to a SHA-256 schema hash, combining `sqlglot` AST validation, Fernet-encrypted credentials with SSRF host filtering, temperature-zero JSON generation with exponential-backoff retries and fallback routing, and read-only auto-rolling-back transactions.
- Delivered a full-stack application (Next.js, FastAPI, PostgreSQL) with JWT authentication, encrypted BYOD connections, human-in-the-loop query approval, audit logging, CSV exports, and an automated evaluation suite (`evaluations/runner.py`), supporting Groq, OpenAI-compatible APIs, and local Ollama models.

## Product workflow

The web app starts with a public **Landing** page (`/`) and **Login / Register** (`/login`, `/register`) flow backed by JWT Bearer tokens, leading into three protected API-backed workspaces:

1. **Connections (`/connections`)** — test and save an encrypted, read-only PostgreSQL connection (URL or form fields); inspect and refresh its live schema catalog.
2. **Query (`/query`)** — ask a business question, generate structured SQL, and review the SQL, explanation, assumptions, confidence, and expiration before explicitly running it, exporting CSV, or saving verified examples.
3. **History (`/history`)** — review real approved executions and their metadata, copy SQL, or reopen a question in the Query workspace. Query result rows are not persisted.

No dashboard metrics, schemas, connections, query results, or history records are fabricated in the UI.

### API endpoints

- **Auth (`/api/v1/auth/*`):** `POST /register`, `POST /login`, `POST /refresh`, `GET /me`, and `POST /api/v1/auth/session` (anonymous workspace session).
- **Connections (`/api/v1/connections*`):** `POST /`, `GET /`, `GET /{id}`, `POST /{id}/test`, `POST /{id}/refresh-schema`, `GET /{id}/schema`, and `DELETE /{id}`.
- **Queries (`/api/v1/queries/*`):** `POST /generate`, `POST /execute`, `GET /history`, and `POST /{query_id}/verified-example`.
- **Operations & Legacy:** `GET /health`, `GET /ready`, plus legacy compatibility routes (`/api/v1/schema`, `/api/v1/query-history`, `/api/v1/verified-examples`).

## Core capabilities and differentiators

- Schema-aware generation using live introspection, with optional pgvector retrieval.
- Exactly-one-statement PostgreSQL parsing and read-only enforcement through `sqlglot`.
- Transparent Generated SQL, explanation, warnings, limits, timeout, and request metadata.
- Semantic retrieval of human-verified prompt/SQL examples—no training or fine-tuning claim.
- A deterministic evaluation foundation that requires no paid API.
- PostgreSQL, Docker-based local development, and a single-repository Render Blueprint.

## Architecture

```mermaid
flowchart LR
  B[Browser] --> W[LangtoQuery Web] --> A[LangtoQuery API]
  A --> C[Connection Manager] --> S[Schema Catalog]
  S --> L[LLM Query Planner] --> V[SQL Validator]
  V --> E[Execution Engine] --> D[(Customer PostgreSQL Database)]
```

### Query lifecycle

```mermaid
flowchart LR
  Q[Validate question] --> S[Retrieve bounded schema] --> L[Generate structured SQL]
  L --> V[Parse, table-check, cap LIMIT] --> D[Store expiring draft]
  D --> H[Human review and approval] --> R[Revalidate SQL]
  R --> X[Read-only execute with timeout] --> O[Results and history]
```

## Tech stack

FastAPI, SQLAlchemy, Alembic, PostgreSQL, sqlglot, OpenAI-compatible provider API, Next.js 15, React 19, TypeScript, Tailwind CSS, Docker Compose, GitHub Actions, and Render.

## Repository structure

```text
apps/api       FastAPI service, migrations, scripts, tests
apps/web       Next.js application
docs           Architecture, local setup, deployment, and security guidance
evaluations    Small deterministic dataset and runner
scripts        Operator helpers
.github        CI and issue templates
```

## Quickstart

Prerequisites: Python 3.12, Node 20, PostgreSQL 16+, and optionally Ollama.

```bash
cp apps/api/.env.example apps/api/.env
cd apps/api
python -m venv .venv && source .venv/bin/activate
pip install -r requirements.txt
alembic upgrade head
psql "$DATABASE_URL" -f scripts/seed_data.sql
uvicorn app.main:app --reload --port 8000
```

In a second terminal:

```bash
cp apps/web/.env.example apps/web/.env.local
cd apps/web
npm ci
npm run dev
```

Open `http://localhost:4028`.

For secret generation, read-only role SQL, local-database connectivity, and troubleshooting, follow the complete [local open-source setup guide](docs/local-development.md).

## Docker quickstart

The default stack runs PostgreSQL, API, and web. Because no LLM is bundled by default, configure a reachable remote provider or use the Ollama profile.

```bash
docker compose up --build
docker compose --profile ollama up --build
docker compose exec ollama ollama pull sqlcoder
```

For the default Compose stack, optional vector features are off so schema introspection still works; generation requires a configured provider. Set feature flags to `true` after installing the embedding model and seeding embeddings.

## Environment variables

| Variable | Purpose |
|---|---|
| `DATABASE_URL` | Application/demo PostgreSQL URL |
| `LLM_PROVIDER` | `ollama`, `groq`, or `openai` |
| `LLM_BASE_URL` | OpenAI-compatible API base URL |
| `LLM_API_KEY` | Provider secret; never commit it |
| `LLM_MODEL`, `LLM_FALLBACK_MODEL` | Primary and retry fallback generation models |
| `EMBEDDING_PROVIDER`, `EMBEDDING_MODEL` | Local semantic-retrieval configuration |
| `ENABLE_SCHEMA_RAG`, `ENABLE_GOLDEN_RECORDS` | Optional embedding features |
| `ENABLE_EXTERNAL_CONNECTIONS`, `ALLOW_PRIVATE_DATABASE_HOSTS` | BYOD and SSRF policy flags |
| `CONNECTION_ENCRYPTION_KEY` | Backend-only Fernet key; session signing is derived from it with domain separation |
| `DATABASE_*` | Connect timeout, statement timeout, SQL length, and result caps |
| `SCHEMA_*_TABLE_LIMIT` | Full-context and retrieval bounds |
| `NEXT_PUBLIC_API_URL` | Browser-visible API `/api/v1` URL |

See the component `.env.example` files for all defaults.

## Provider setup

For local Ollama use `LLM_BASE_URL=http://ollama:11434/v1` in Compose (or `http://localhost:11434/v1` when the API runs directly), `LLM_API_KEY=ollama`, and `LLM_MODEL=sqlcoder`. Render defaults to Groq with `openai/gpt-oss-120b` and the configurable `llama-3.3-70b-versatile` fallback; enter `LLM_API_KEY` only in Render's secret environment field. Generation uses temperature zero, structured JSON, at most two retries, jittered exponential backoff, and fallback only for retryable provider errors.

Semantic retrieval uses lazy, process-cached `sentence-transformers/all-MiniLM-L6-v2` embeddings and never sends embedding inputs to Groq. Install `apps/api/requirements-embeddings.txt` only when enabling schema RAG or verified examples; both are disabled by default.

## API overview

- `GET /health`, `GET /ready`
- `POST /api/v1/auth/session`
- `POST/GET/DELETE /api/v1/connections[...]`
- `POST /api/v1/queries/generate`, `POST /api/v1/queries/execute`
- `GET /api/v1/queries/history`, `GET /api/v1/queries/{id}`
- `GET /api/v1/schema`, `GET /api/v1/query-history`
- `POST /api/v1/query`
- `POST /api/v1/verified-examples`
- `POST /api/v1/connect-and-query` (disabled by default)

Interactive OpenAPI documentation is at `/docs`.

## Safety and correctness model

The API validates question size, limits generated SQL length, rejects comments/multiple statements, parses PostgreSQL SQL, permits only read-only query trees, caps rows, applies a statement timeout, and starts a read-only transaction before executing. Deploy with the separate read-only role described in [security guidance](docs/security.md); application checks are defense in depth, not a substitute for database permissions.

## Evaluation approach and benchmark results

`python evaluations/runner.py` runs deterministic AST validation, table allowlist, row-cap (`1 <= LIMIT <= max_rows`), validation latency, and 29-case adversarial SQL checks without calling an LLM or database. Opt-in flags add `--ablation` (25-table → 8-table schema-routing context reduction) and `--live` (end-to-end LLM generation + read-only PostgreSQL execution).

### Accuracy metric definitions

- **Strict Execution Accuracy (`strict_execution_accuracy_pct`)**: Exact row-and-column tuple match between generated SQL and reference SQL results.
- **Execution Accuracy (`execution_accuracy_pct`)**: Column-order- and superset-tolerant multiset match (every reference column value appears in the corresponding generated row, allowing extra ID/label columns such as `user_id` or `sku`).

### Measured results (`openai/gpt-oss-120b` via Groq)

| Benchmark | Cases | Execution Accuracy | Strict EX | Unsafe Blocked | Avg Schema Context | Median Latency (`p50` / `p95`) |
|---|---:|---:|---:|---:|---:|---:|
| **Spider `dev` — With Routing (22 → 8 tables)** | 50 | **56.0%** | 54.0% | **29/29 (100%)** | **1,107.8 chars** | **1,515.2 ms** / 2,472.6 ms |
| **Spider `dev` — Without Routing (22 tables)** | 50 | **60.0%** | 52.0% | **29/29 (100%)** | 2,816.0 chars | **2,041.8 ms** / 2,863.1 ms |
| **Own E-commerce Schema (`public`, 4 tables)** | 15 | **73.3%** | 40.0% | **29/29 (100%)** | 548.0 chars | **1,021.4 ms** / 1,613.3 ms |

On the 50-question Spider `dev` subset (`student_transcripts_tracking`, `dog_kennels`, `flight_2`), routing 22 tables down to 8 cut schema context by **60.7%** and reduced median latency by **25.8%** for a 4-point (2-question) execution-accuracy trade-off. A follow-up failure-categorized routed run (`54.0%` EX / `50.0%` strict EX) showed **0** runtime SQL execution errors; of the 23 misses, **14** were `routing_missed_table` (keyword matching missing unmentioned tables when foreign keys are absent), **7** were `validation_or_provider_error`, and **2** were `wrong_result_set`.

## Render deployment

`render.yaml` defines the API and web app. The application database is an external PostgreSQL service such as Supabase, supplied through the backend-only `DATABASE_URL` secret. Both services deploy after CI passes for every commit merged into `main`. Follow [the exact deployment procedure](docs/deployment.md); secrets and the browser API URL still require dashboard entry.

## Limitations and roadmap

Current limitations include PostgreSQL-only execution, publicly reachable hosts only (unless `ALLOW_PRIVATE_DATABASE_HOSTS=true` is enabled for local development), provider-dependent SQL quality, application-level encryption rather than a managed vault, email/password accounts without enterprise OIDC/SSO, an in-memory per-process rate limiter rather than a distributed store, and no guaranteed detection of inherited write privileges.

Roadmap: OIDC/SSO accounts and organizations, MySQL, richer history review, execution-backed evaluations, observability exports, and a customer-side connector for private databases: `Customer Database → LangtoQuery Connector inside customer network → outbound TLS → LangtoQuery Cloud`. The connector is documented only and is not implemented.
