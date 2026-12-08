# Multi-Tenant NLP-to-Mongo SaaS Chatbot

[![Python](https://img.shields.io/badge/Python-3.11%2B-blue.svg)](https://www.python.org/)
[![FastAPI](https://img.shields.io/badge/FastAPI-Backend-009688.svg)](https://fastapi.tiangolo.com/)
[![MongoDB](https://img.shields.io/badge/MongoDB-7-green.svg)](https://www.mongodb.com/)
[![Redis](https://img.shields.io/badge/Redis-7-red.svg)](https://redis.io/)
[![Docker](https://img.shields.io/badge/Docker-Compose-2496ED.svg)](https://www.docker.com/)
[![License](https://img.shields.io/badge/License-MIT-yellow.svg)](#license)

A production-oriented, multi-tenant backend that converts natural-language questions into validated MongoDB aggregation pipelines. Built with FastAPI, asynchronous Motor, Redis, configurable LLM providers (Gemini, OpenAI-compatible, Azure OpenAI), and strict tenant-isolation controls.

> **Status:** Development and demonstration project. Review the security and deployment sections before using it in production.

---

## Table of Contents

- [Overview](#overview)
- [Key Features](#key-features)
- [Architecture](#architecture)
- [Security](#security)
- [Technology Stack](#technology-stack)
- [Project Structure](#project-structure)
- [Prerequisites](#prerequisites)
- [Quick Start](#quick-start)
- [Environment Configuration](#environment-configuration)
- [Database Setup](#database-setup)
- [Running the Application](#running-the-application)
- [AI Provider Configuration](#ai-provider-configuration)
- [API Documentation](#api-documentation)
- [Testing](#testing)
- [Docker Operations](#docker-operations)
- [Deployment Considerations](#deployment-considerations)
- [Troubleshooting](#troubleshooting)
- [Privacy and Data Policy](#privacy-and-data-policy)
- [Contributing](#contributing)
- [License](#license)

---

## Overview

This backend enables authenticated users to ask questions about tenant data (both structured business collections and admin-uploaded CSV Company Files) in natural language.

Example queries on the pre-seeded **BrightPath Academy** demo workspace include:

- *"How many students are in each class?"*
- *"What is the average marks in each subject?"*
- *"Show pending fee by class."*
- *"What is the average marks by fee status?"* (cross-file join across `Exam Marks` and `Students`)

The application generates a MongoDB aggregation pipeline, validates it, applies mandatory tenant scoping, and executes it through a read-only database credential.

---

## Key Features

- Multi-tenant authentication and authorization (`employee`, `company_admin`, `super_admin`)
- Natural-language-to-MongoDB aggregation generation
- Admin-uploaded CSV **Company Files** with type inference, hidden PII/sensitive columns, and cross-file **File Connections**
- Strict `company_id` enforcement on every query
- Read-only business database access for AI queries
- Aggregation pipeline size, stage, depth, and operator validation
- Opaque, hash-backed server sessions and JWT access tokens
- Immediate session revocation
- Double-submit CSRF protection
- Role-based endpoint access
- Redis-backed caching and rate limiting (with in-memory L1 fallback)
- Azure OpenAI, Google Gemini, OpenAI-compatible (Groq/OpenRouter), and deterministic `fake` provider support
- Structured auditing and usage accounting
- Docker Compose support
- Automated unit, integration, security, and evaluation tests
- OpenAPI/Swagger documentation

---

## Architecture

The project follows Clean / Hexagonal architecture principles:

```text
HTTP Request
    │
    ▼
Presentation — app/api/v1/
    │
    ▼
Application Modules — app/modules/
    │
    ▼
Domain Interfaces and Models
    │
    ▼
Infrastructure Adapters
    ├── MongoDB (app_data + business_data reader/writer)
    ├── AI Providers (Gemini / OpenAI-compatible / Azure OpenAI)
    ├── Redis (with in-memory fallback)
    ├── Azure Key Vault
    ├── Azure Blob Storage
    └── Azure Application Insights
```

### Presentation Layer

Located in `app/api/v1/`. Routers:
- Parse HTTP requests.
- Perform dependency resolution via `Depends()`.
- Call application module services.
- Return validated Pydantic response schemas.

They do not contain direct MongoDB queries or infrastructure logic.

### Business Modules

The modules in `app/modules/` contain domain behavior:
- `auth`
- `tenants`
- `users`
- `chat`
- `company_files`
- `file_connections`
- `reports`
- `audit`
- `sql_guard`

Module code depends on its own interfaces and shared `app.core` abstractions rather than database drivers or cloud SDKs.

### Infrastructure Layer

The `app/infrastructure/` package contains external system adapters:
- `db/` (Motor async MongoDB client, repositories, `MongoExecutor`, schema catalog)
- `gemini/`, `llm/`, `azure/` (AI providers, rate/concurrency limiter, Key Vault, Blob Storage, Redis cache, monitoring)
- `company_files/`, `file_connections/` (CSV parser, connection detection and enrichment)

### Composition Root

`app/container.py` is the single composition root that creates and connects concrete implementations with application dependencies.

---

## Security

### Mandatory Tenant Isolation

Every business aggregation pipeline passes through:

```python
scope_pipeline(ctx, pipeline)
```

(and `scope_file_pipeline` for `company_rows`). These choke points:
- Derive the tenant ID from authenticated server-side session/token context (`TenantContext`).
- Insert `{"$match": {"company_id": ctx.company_id}}` as the **mandatory first pipeline stage**.
- Append a result limit stage (`MAX_ROWS + 1`).
- Strip hidden columns and prevent the AI or client from replacing tenant scope.

Client-provided `company_id` values are ignored.

### Pipeline Validation

The SQL guard (`app/modules/sql_guard/`) validates aggregation pipelines before execution:
- `1–8` stages
- Maximum pipeline size of `8 KB`
- Maximum nesting depth of `6`
- Allowlisted aggregation stages
- Blocked operators and stages (forbids `$out`, `$merge`, `$lookup`, `$where`, `$function`, etc.)
- Final stage must be `$project` with `"_id": 0`

### Database Credential Isolation

| Database | Credential | Permission | Intended Use |
| :--- | :--- | :--- | :--- |
| `app_data` | `MONGODB_URL` | `readWrite` | Authentication, users, sessions, reports, audit, file metadata |
| `business_data` | `MONGODB_BUSINESS_URL_READER` | `read` | AI and report execution |
| `business_data` | `MONGODB_BUSINESS_URL_WRITER` | `readWrite` | Seeding and CSV/data ingestion only |

The writer credential must not be imported or initialized by chat or report query paths.

### Session Protection

- 256-bit cryptographically random session tokens
- Tokens stored only as SHA-256 hashes
- Immediate revocation after user deactivation or tenant suspension
- Double-submit CSRF protection (`csrf_token` cookie + `X-CSRF-Token` header) for cookie-authenticated state-changing requests

### Role-Based Access

| Endpoint Group | Authorized Roles |
| :--- | :--- |
| `/v1/auth/*` | Public or authenticated (`demo-login` limited to `employee`, `company_admin`) |
| `/v1/chat/*`, `/v1/conversations` | `employee`, `company_admin` |
| `/v1/users/*`, `/v1/invites/*` | `company_admin` |
| `/v1/company/files/*`, `/v1/company/connections/*` | `company_admin` |
| `/v1/reports/*` | `company_admin` |
| `/v1/internal/reports/run` | Internal service (`X-Service-Token`) |
| `/v1/internal/*` | `super_admin` |
| `/healthz`, `/readyz`, `/v1/health` | Public |

`super_admin` users do not receive a company tenant context (`company_id = None`) and cannot execute tenant business queries.

---

## Technology Stack

| Category | Technology |
| :--- | :--- |
| Language | Python 3.11+ |
| API Framework | FastAPI |
| Database | MongoDB 7 |
| MongoDB Driver | Motor / PyMongo Async |
| Cache | Redis 7 |
| AI | Google Gemini, OpenAI-compatible (Groq/OpenRouter), Azure OpenAI |
| Cloud Services | Azure Key Vault, Blob Storage, Application Insights |
| Containerization | Docker Compose |
| Testing | pytest |
| API Specification | OpenAPI 3 |

---

## Project Structure

```text
.
├── app/
│   ├── api/v1/          # HTTP routers, deps, and request/response schemas
│   ├── modules/         # Auth, users, chat, company_files, file_connections, reports, audit, sql_guard
│   ├── infrastructure/  # MongoDB, AI providers, Redis, CSV parser, Azure adapters
│   ├── core/            # Shared configuration, security, cache, exceptions, logging
│   ├── container.py     # Dependency composition root
│   └── main.py          # FastAPI application entry point
├── docker/
│   └── docker-compose.yml
├── docs/
│   └── openapi.json
├── scripts/
│   ├── school_data/     # Pre-seeded BrightPath Academy CSV datasets
│   ├── seed.py
│   ├── seed_business.py
│   ├── create_indexes.py
│   └── llm_check.py
├── tests/
│   ├── unit/
│   ├── integration/
│   ├── security/
│   └── eval/
├── .env.example
├── CREDENTIALS.md
├── pyproject.toml
└── README.md
```

---

## Prerequisites

Before starting, install:
- Python 3.11 or newer
- Docker Desktop & Docker Compose (for local MongoDB/Redis, or use MongoDB Atlas)
- PowerShell 7 or Windows PowerShell
- An AI provider API key, unless using `LLM_PROVIDER=fake`

Optional:
- Azure account (Azure OpenAI, Key Vault, Blob Storage, Application Insights)

---

## Quick Start

### 1. Clone the Repository

```powershell
git clone https://github.com/OWNER/REPOSITORY.git
cd REPOSITORY\backend
```

### 2. Create and Activate a Virtual Environment

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

### 3. Install the Project

```powershell
python -m pip install --upgrade pip
python -m pip install -e .
```

### 4. Configure Environment Variables

```powershell
Copy-Item .env.example .env
```

Update `.env` with your database credentials and AI provider configuration.

### 5. Start MongoDB and Redis (Local Docker)

```powershell
docker compose -f docker/docker-compose.yml up -d
```

### 6. Create Database Indexes

```powershell
python scripts/create_indexes.py
```

### 7. Seed Demo Data

```powershell
python scripts/seed.py
```

The seed process creates the **BrightPath Academy** demo workspace (`Students`, `Exam Marks`, `Teachers` from `scripts/school_data/`, plus the `Exam Marks -> Students` connection), demo users, scheduled reports, and audit events. See [CREDENTIALS.md](CREDENTIALS.md) for seeded accounts and IDs.

### 8. Start the API Server

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

Open:
- API: `http://127.0.0.1:8000`
- Swagger UI: `http://127.0.0.1:8000/docs`
- ReDoc: `http://127.0.0.1:8000/redoc`
- Liveness: `http://127.0.0.1:8000/healthz`
- Readiness: `http://127.0.0.1:8000/readyz`

---

## Environment Configuration

Use `.env.example` as the source of truth. A typical configuration is shown below:

```dotenv
ENVIRONMENT=development
MONGODB_URL=mongodb://localhost:27017
MONGODB_DB=app_data
MONGODB_BUSINESS_URL_READER=mongodb://localhost:27017
MONGODB_BUSINESS_URL_WRITER=mongodb://localhost:27017
MONGODB_BUSINESS_DB=business_data
REDIS_URL=redis://localhost:6379/0
SESSION_TTL_MINUTES=480
LLM_PROVIDER=gemini
GEMINI_API_KEY=your_api_key
GEMINI_MODEL=gemini-2.5-flash
GEMINI_MAX_RETRIES=2
LLM_MAX_REQUESTS_PER_MINUTE=10
LLM_MAX_CONCURRENCY=3
LLM_TIMEOUT_SECONDS=20.0
LLM_MAX_OUTPUT_TOKENS=2048
LLM_TEMPERATURE=0.0
LLM_FALLBACK_PROVIDER=
DEMO_MODE=true
```

> Never commit real credentials or `.env` files.

---

## Database Setup

### Application Database (`app_data`)

Stores:
- `tenants`, `users`, `invites`, `sessions`, `password_resets`
- `company_files`, `file_connections`
- `reports`, `conversations`, `messages`, `feedback`
- `audit_events`, `query_log` (TTL 30 days), `usage_counters`

### Business Database (`business_data`)

Stores:
- `company_rows` (rows ingested from Company Files CSV uploads, isolated by `company_id` and `file_id`)
- Legacy structured business collections (`customers`, `products`, `orders`, `invoices`, `stock_levels`)

Every business document must contain a non-null `company_id`.

### Required Index Pattern

Tenant-aware compound indexes begin with `company_id`:

```text
(company_id, order_date)
(company_id, region)
(company_id, status)
(company_id, customer_id)
(company_id, file_id)
```

Run:

```powershell
python scripts/create_indexes.py
```

---

## Running the Application

### Development Mode

```powershell
python -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

### Production Mode

```bash
gunicorn app.main:app \
  --worker-class uvicorn.workers.UvicornWorker \
  --workers 4 \
  --bind 0.0.0.0:8000
```

Run behind a TLS-enabled reverse proxy and use a secrets manager instead of `.env` files.

---

## AI Provider Configuration

### Google Gemini

Register for an API key at [Google AI Studio](https://aistudio.google.com/).

```dotenv
LLM_PROVIDER=gemini
GEMINI_API_KEY=your_key_here
GEMINI_MODEL=gemini-2.5-flash
GEMINI_MAX_RETRIES=2
LLM_MAX_REQUESTS_PER_MINUTE=10
LLM_MAX_CONCURRENCY=3
```

Verify the provider:

```powershell
python -m scripts.llm_check
```

### Groq (OpenAI-Compatible)

```dotenv
LLM_PROVIDER=openai_compat
LLM_API_BASE=https://api.groq.com/openai/v1
LLM_API_KEY=your_groq_key_here
LLM_MODEL=llama-3.3-70b-versatile
```

### OpenRouter (OpenAI-Compatible)

```dotenv
LLM_PROVIDER=openai_compat
LLM_API_BASE=https://openrouter.ai/api/v1
LLM_API_KEY=your_openrouter_key_here
LLM_MODEL=meta-llama/llama-3.3-70b-instruct:free
```

### Azure OpenAI

Configure `AZURE_OPENAI_ENDPOINT`, `AZURE_OPENAI_API_KEY` (or `AZURE_USE_MANAGED_IDENTITY=true`), `AZURE_OPENAI_DEPLOYMENT`, and `AZURE_OPENAI_API_VERSION`. Prefer Azure Managed Identity in Azure deployments.

### Provider Options

| Variable | Description | Default |
| :--- | :--- | :--- |
| `LLM_PROVIDER` | Active provider: `gemini`, `openai_compat`, `azure`, or `fake` | `fake` |
| `LLM_API_BASE` | OpenAI-compatible API base URL | `None` |
| `LLM_API_KEY` | OpenAI-compatible provider key | `None` |
| `LLM_MODEL` | Model or deployment identifier | `None` |
| `GEMINI_API_KEY` | Google Gemini API key | `None` |
| `GEMINI_MODEL` | Gemini model identifier | `gemini-3.5-flash-lite` |
| `GEMINI_MAX_RETRIES` | Maximum Gemini retry attempts | `2` |
| `LLM_MAX_REQUESTS_PER_MINUTE` | In-process request limit | `60` |
| `LLM_MAX_CONCURRENCY` | Maximum concurrent model requests | `10` |
| `LLM_TIMEOUT_SECONDS` | Provider HTTP timeout | `20.0` |
| `LLM_MAX_OUTPUT_TOKENS` | Maximum generated tokens | `1024` |
| `LLM_TEMPERATURE` | Model generation temperature | `0.0` |
| `LLM_FALLBACK_PROVIDER` | Optional fallback provider | `None` |

> Do not enable silent fallback in security-sensitive deployments unless provider behavior is explicitly validated.

---

## API Documentation

FastAPI exposes interactive OpenAPI documentation:
- Swagger UI: `/docs`
- ReDoc: `/redoc`
- OpenAPI JSON: `/openapi.json`

A repository copy is stored at `docs/openapi.json`. To export an updated specification:

```powershell
python scripts/export_openapi.py
```

---

## Testing

Run the complete test suite:

```powershell
python -m pytest -v
```

Run targeted test categories:

```powershell
python -m pytest tests/unit/ -v
python -m pytest tests/integration/ -v
python -m pytest tests/security/ -v
python -m pytest tests/eval/ -v
```

Run specific verification suites:
- Pipeline validation: `python -m pytest tests/unit/test_sql_guard.py -v`
- Multi-tenant isolation: `python -m pytest tests/integration/test_mongo_integration.py -v`
- Demo mode & guardrails: `python -m pytest tests/unit/test_demo_mode.py -v`
- Cross-file evaluation: `python -m pytest tests/eval/test_cross_file_packs.py -v`

---

## Docker Operations

Start services:

```powershell
docker compose -f docker/docker-compose.yml up -d
```

View logs:

```powershell
docker compose -f docker/docker-compose.yml logs -f
```

Check service status:

```powershell
docker compose -f docker/docker-compose.yml ps
```

Stop services:

```powershell
docker compose -f docker/docker-compose.yml down
```

Remove containers and volumes *(permanently deletes local database data)*:

```powershell
docker compose -f docker/docker-compose.yml down -v
```

---

## Deployment Considerations

Before production deployment:
- Enable HTTPS/TLS.
- Store secrets in Azure Key Vault or a managed secrets provider.
- Use Managed Identity where possible.
- Restrict MongoDB network access and confirm database credentials have minimum required permissions.
- Configure MongoDB audit logging.
- Configure Redis authentication and TLS.
- Restrict `ALLOWED_ORIGINS` (CORS) and set `COOKIE_SECURE=true`.
- Add reverse-proxy IP and trusted-host configuration.
- Configure log redaction and a 30-day or shorter query-log retention period.
- Configure health checks, resource limits, and quota/latency monitoring.
- Run security and tenant-isolation tests in CI.
- Back up application and business databases according to an RPO/RTO policy.

---

## Troubleshooting

- **MongoDB Will Not Connect:** Confirm Docker/Atlas services are reachable, verify database credentials and names, and check firewall/port access.
- **Redis Is Unavailable:** Confirm Redis is running and `REDIS_URL` is valid (or leave `REDIS_URL` empty to use in-memory fallback).
- **AI Requests Return `LLM_UNAVAILABLE`:** Check for invalid API keys, unavailable models, exhausted RPM/daily quotas, or timeouts.
- **Pipeline Validation Fails:** Check whether the generated pipeline uses a blocked stage/operator, exceeds stage/depth/byte limits, omits `"_id": 0` in `$project`, or includes a client/AI-supplied `company_id`.
- **Session or CSRF Errors:** Confirm cookies are enabled, `COOKIE_SECURE` matches HTTP vs HTTPS, and `X-CSRF-Token` matches the `csrf_token` cookie on state-changing requests.

---

## Privacy and Data Policy

Free AI tiers may retain, review, or use submitted prompts according to the provider's terms. Before using the system with customer, proprietary, or regulated data:
- Review provider data-processing terms and prefer a paid or enterprise API contract (e.g., Azure OpenAI or dedicated deployments).
- Confirm whether prompts and outputs are stored or used for model training.
- Apply data minimization, column hiding (on Company Files), and redaction.

This system does not guarantee provider privacy; provider selection and contractual controls remain your responsibility.

---

## Contributing

1. Fork the repository.
2. Create a feature branch:
   ```powershell
   git switch -c feature/your-feature
   ```
3. Add or update tests and run the relevant test suite.
4. Submit a pull request describing the changes, security impact, database/architecture changes, and testing steps.

Contributions must preserve tenant isolation and avoid direct infrastructure imports from business modules.

---

## License

This project is licensed under the **MIT License**.
