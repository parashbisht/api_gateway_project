# API Gateway & Rate Limiter

A production-grade API Gateway built with **FastAPI**, **Redis**, and **PostgreSQL (SQLAlchemy)**. It centralizes cross-cutting backend infrastructure concerns—authentication, distributed rate limiting, telemetry, traffic routing, and downstream resilience—allowing downstream microservices to stay focused purely on business logic.

- **Live API Docs:** [https://api-gateway-project-a8it.onrender.com/docs](https://api-gateway-project-a8it.onrender.com/docs)
- **Health Check:** [https://api-gateway-project-a8it.onrender.com/health](https://api-gateway-project-a8it.onrender.com/health)

---

## Architecture Overview

```
                      +-----------------------------+
                      |       Client Request        |
                      +--------------+--------------+
                                     |
                                     v
+--------------------------------------------------------------------------+
|                               API GATEWAY                                |
|                                                                          |
|  1. RequestIDMiddleware       Generate/Propagate X-Request-ID            |
|  2. SecurityHeadersMiddleware Strict-Transport-Security, X-Frame, CORS   |
|  3. LoggingMiddleware         Structured JSON (stdout) + Audit (Postgres)|
|  4. Unified Auth Dependency   JWT Bearer  OR  X-API-Key (Prefix Indexed) |
|  5. Rate Limiter Dependency   Atomic Redis Sliding Window (Lua EVAL)     |
+------------------------------------+-------------------------------------+
                                     |
                                     v
+--------------------------------------------------------------------------+
|                      SIMULATED DOWNSTREAM SERVICES                       |
|                                                                          |
|   /gateway/users              /gateway/products         /gateway/orders  |
|   (User Management)           (Catalog & Sorting)       (Order Pipeline) |
+------------------------------------+-------------------------------------+
                                     |
                  +------------------+------------------+
                  |                                     |
                  v                                     v
        +-------------------+                 +-------------------+
        |    PostgreSQL     |                 |       Redis       |
        |  (Users, Keys,    |                 |   (Atomic Sliding |
        |   Catalog, Logs)  |                 |    Window State)  |
        +-------------------+                 +-------------------+
```

Every incoming request traverses a unified pipeline where security, identification, traffic shaping, and audit logging happen centrally before reaching downstream service endpoints.

---

## Clean Project Structure

```
api_gateway/
├── alembic/                         # Database schema migrations
│   └── versions/
│       └── bf0701f3d35a_add_index_on_api_key_prefix.py
├── app/
│   ├── api/                         # HTTP Presentation Layer
│   │   └── v1/
│   │       ├── router.py            # Centralized API v1 router aggregator
│   │       ├── auth.py              # User registration, login, and sessions
│   │       ├── api_keys.py          # Machine-to-machine API key lifecycle
│   │       ├── plans.py             # Subscription tier management
│   │       ├── analytics.py         # Usage metrics & SQL-aggregated insights
│   │       ├── gateway.py           # Unified gateway & microservice routing
│   │       └── health.py            # /health (liveness) & /ready (readiness)
│   ├── core/                        # Core Engine & Infrastructure
│   │   ├── config.py                # Pydantic v2 Settings (environment-driven)
│   │   ├── exceptions.py            # Normalized error envelopes & exception handlers
│   │   ├── logger.py                # Structured JSON logging formatter
│   │   ├── plans.py                 # Central subscription plan definitions
│   │   ├── rate_limit_script.py     # Atomic Redis Lua sliding window script
│   │   ├── rate_limiter.py          # Sliding-window rate limiter & fail-open logic
│   │   └── security.py              # bcrypt password/API-key hashing & JWT signing
│   ├── db/                          # Persistence & Connection Pools
│   │   ├── base.py                  # Declarative base model
│   │   ├── redis_client.py          # Redis connection pool with socket timeouts
│   │   └── session.py               # SQLAlchemy engine with pre-ping & timeouts
│   ├── middleware/                  # HTTP Middleware Pipeline
│   │   ├── logging_middleware.py    # Request attribution & audit logging
│   │   ├── request_id.py            # Distributed correlation ID (X-Request-ID)
│   │   └── security_headers.py      # Standard HTTP security headers
│   ├── models/                      # SQLAlchemy ORM Data Models
│   │   ├── api_key.py               # Hashed keys with indexed prefixes
│   │   ├── order.py                 # User orders
│   │   ├── product.py               # Product catalog
│   │   ├── request_log.py           # Historical request audit logs
│   │   └── user.py                  # Users with plan tier association
│   ├── schemas/                     # Pydantic v2 Data Contracts
│   │   ├── analytics.py             # Analytics responses
│   │   ├── api_key.py               # Key creation & sanitized responses
│   │   ├── order.py                 # Order requests & responses
│   │   ├── pagination.py            # Reusable limit/offset params
│   │   ├── plan.py                  # Subscription details
│   │   ├── product.py               # Product schemas with field validators
│   │   └── user.py                  # User registration & token schemas
│   ├── services/                    # Business Logic & Downstream Clients
│   │   ├── external_client.py       # Outbound client with strict timeouts
│   │   ├── order_service.py         # Order domain logic & routing
│   │   ├── product_service.py       # Product catalog & query sorting
│   │   └── user_service.py          # User profile operations
│   ├── deps.py                      # FastAPI dependency injection (Auth & Rate Limiting)
│   └── main.py                      # FastAPI application setup & lifespan management
├── benchmarks/
│   └── rate_limit_bench.py          # Concurrency & load benchmark runner
├── tests/                           # 57 Automated Unit & Integration Tests
│   ├── conftest.py                  # Shared fixtures & test client setup
│   ├── test_api_keys.py             # API key lifecycle tests
│   ├── test_auth.py                 # Authentication & registration tests
│   ├── test_auth_security.py        # Token tampering & authorization boundary tests
│   ├── test_gateway.py              # Gateway routing tests
│   ├── test_pagination.py           # Pagination & sort whitelisting tests
│   ├── test_rate_limiter_concurrency.py # Atomic Lua race condition tests
│   ├── test_rate_limiter_unit.py    # Sliding window & header unit tests
│   ├── test_redis_integration.py    # Redis persistence & counter tests
│   └── test_reliability.py          # Health checks, timeouts, and fail-open tests
├── .dockerignore
├── .env.example
├── .gitignore
├── docker-compose.yml
├── Dockerfile
└── requirements.txt
```

---

## Core Capabilities

### 1. Unified Authentication
A single dependency (`get_current_identity`) accepts either:
- **Bearer Tokens (`Authorization: Bearer <JWT>`):** For interactive user sessions. Algorithm-pinned (`HS256`), verified for expiration and signature.
- **Machine-to-Machine Keys (`X-API-Key: sk_live_...`):** For server/script traffic. Keys are generated with an identifiable prefix (`sk_live_...`) and hashed with bcrypt. Lookups are prefix-indexed in PostgreSQL to eliminate full-table bcrypt scans.

### 2. Atomic Sliding-Window Rate Limiting
- **Zero Race Conditions:** The decision logic (remove expired entries, count active requests, check ceiling, append current timestamp, set TTL) runs as a single atomic Redis Lua script (`EVAL`).
- **Plan-Based Quotas:**
  - **Free:** 100 req / hour
  - **Premium:** 5,000 req / hour
  - **Enterprise:** Unlimited (no rate limit headers emitted)
- **Standard Headers:** Emits `X-RateLimit-Limit`, `X-RateLimit-Remaining`, `X-RateLimit-Reset`, and `Retry-After` on `429 Too Many Requests`.
- **Fail-Open Strategy:** If Redis is unreachable, the gateway logs the event with the request correlation ID and permits traffic to proceed rather than creating an artificial total outage.
- **Brute-Force Login Protection:** Dedicated, IP-keyed limiter on the login endpoint (`ratelimit:login:ip:<ip>`).

### 3. Telemetry & Distributed Tracing
- **Request Tracing:** Every request receives a unique `X-Request-ID` (or adopts incoming caller trace IDs), propagated across response headers, exception payloads, and structured logs.
- **Structured JSON Logging:** Emits machine-parseable JSON lines to `stdout` (timestamp, level, `request_id`, method, path, status, latency ms, `user_id`).
- **Durable Audit Trail:** Non-sensitive request metadata is asynchronously recorded in PostgreSQL for analytics and security auditing.

### 4. Downstream Resilience & Error Standardization
- **Configurable Timeouts:** Outbound calls to downstream services utilize an explicit timeout (`DOWNSTREAM_TIMEOUT_SECONDS`). Timeouts return `504 Gateway Timeout`; upstream connectivity drops return `502 Bad Gateway`.
- **Normalized Error Envelopes:** All errors (`HTTPException`, validation errors, unexpected exceptions) return a uniform schema:
  ```json
  {
    "success": false,
    "error": {
      "code": 404,
      "message": "Product not found",
      "request_id": "a82f8c5b-3a42-4f01-9a72-881c905391c0"
    }
  }
  ```
- **Probe Separation:**
  - `GET /health` (Liveness): Validates FastAPI process execution with zero database or cache overhead.
  - `GET /ready` (Readiness): Validates PostgreSQL and Redis connectivity, returning `503 Service Unavailable` if dependencies are down.

---

## API Reference

| Method | Endpoint | Auth | Description |
|---|---|---|---|
| `GET` | `/` | None | Root gateway status |
| `GET` | `/health` | None | Liveness probe (process up) |
| `GET` | `/ready` | None | Readiness probe (DB & Redis healthy) |
| `POST` | `/api/v1/auth/register` | None | Register new user account (`201 Created`) |
| `POST` | `/api/v1/auth/login` | None | Authenticate with credentials, returns JWT |
| `GET` | `/api/v1/auth/me` | JWT | Get authenticated user profile |
| `POST` | `/api/v1/api-keys` | JWT | Generate `sk_live_...` API key (`201 Created`) |
| `GET` | `/api/v1/api-keys` | JWT | List API keys for caller (paginated) |
| `PATCH` | `/api/v1/api-keys/{id}/disable` | JWT | Soft-delete / deactivate API key |
| `DELETE`| `/api/v1/api-keys/{id}` | JWT | Revoke API key (`204 No Content`) |
| `GET` | `/api/v1/plans` | None | List subscription tiers and quota limits |
| `GET` | `/api/v1/me/plan` | JWT | Get caller's current subscription plan |
| `PATCH` | `/api/v1/me/plan` | JWT | Switch caller's plan (`free`, `premium`, `enterprise`) |
| `GET` | `/api/v1/analytics/overview` | JWT | Aggregated request volume, success rates, latency |
| `GET` | `/api/v1/analytics/top-endpoints` | JWT | Top requested endpoints |
| `GET` | `/api/v1/analytics/top-users` | JWT | Top active client user IDs |
| `GET` | `/api/v1/analytics/premium-insights` | JWT | Plan-gated route (`403` if not Premium/Enterprise) |
| `GET` | `/gateway/ping` | JWT or API Key | Authenticated connectivity check with rate limits |
| `GET` | `/gateway/external-check` | None | Downstream timeout and circuit test |
| `GET` | `/gateway/users/me` | JWT or API Key | Simulated user service route |
| `POST` | `/gateway/products` | JWT or API Key | Create product in catalog (`201 Created`) |
| `GET` | `/gateway/products` | JWT or API Key | List products (paginated, `sort_by` whitelisted) |
| `GET` | `/gateway/products/{id}` | JWT or API Key | Lookup single product |
| `POST` | `/gateway/orders` | JWT or API Key | Place order (`201 Created`) |
| `GET` | `/gateway/orders` | JWT or API Key | List authenticated user orders (paginated) |

---

## Performance & Concurrency Verification

To prove atomic sliding-window enforcement under high load, the test suite executes concurrent simulations (`tests/test_rate_limiter_concurrency.py`) and a dedicated load harness (`benchmarks/rate_limit_bench.py`):

```
Condition: 200 total requests | 20 concurrent threads | 100 req/hr quota
-------------------------------------------------------------------------
Allowed (200 OK):                100
Rejected (429 Too Many Requests): 100
Overcounted / Race conditions:     0
Errors:                            0
```

The atomic Lua script ensures that multiple threads reading the count concurrently cannot race each other to bypass the plan limit.

---

## Local Setup & Development

### Using Docker Compose (Recommended)

Spins up the FastAPI gateway, PostgreSQL 16, and Redis 7 in a unified bridge network:

```bash
git clone https://github.com/your-username/api_gateway.git
cd api_gateway
docker-compose up --build
```

Access the gateway at `http://localhost:8000` and interactive OpenAPI docs at `http://localhost:8000/docs`.

### Manual Setup (Without Docker)

Requires Python 3.12+, PostgreSQL, and Redis running locally:

```bash
# 1. Create and activate virtual environment
python3 -m venv venv
source venv/bin/activate  # On Windows: .\venv\Scripts\Activate.ps1

# 2. Install dependencies
pip install -r requirements.txt

# 3. Configure environment
cp .env.example .env
# Edit .env with your local DATABASE_URL, REDIS_URL, and SECRET_KEY

# 4. Run database migrations
alembic upgrade head

# 5. Start the server
uvicorn app.main:app --reload --port 8000
```

---

## Running the Automated Test Suite

The test suite contains **57 automated tests** spanning authentication, security boundaries, rate limiting, concurrency, pagination, and resilience:

```bash
# Run full test suite with verbose output
pytest -v

# Run concurrency and race-condition tests specifically
pytest -v tests/test_rate_limiter_concurrency.py

# Run load benchmark against a live instance
python3 benchmarks/rate_limit_bench.py
```

---

## Engineering Design Decisions

| Decision | Rationale |
|---|---|
| **Redis for Rate Limiting vs. PostgreSQL for Logs** | Rate limiting requires in-memory counters with sub-millisecond evaluation and automatic TTL expiration. Audit logs require durable, relational querying and aggregations. Storing counters in Postgres would saturate connection pools; storing logs in Redis would require expensive persistence configurations. |
| **Atomic Lua Script vs. Multi-command Roundtrips** | Multi-roundtrip sliding windows (`ZREMRANGEBYSCORE` $\to$ `ZCARD` $\to$ `ZADD`) suffer from check-then-act race conditions under concurrent requests. Evaluating the window inside an atomic Lua script guarantees deterministic limit enforcement without distributed locking overhead. |
| **Prefix-Indexed API Keys vs. Full Table Scans** | API keys are hashed with bcrypt. Hashing is intentionally CPU-intensive; running bcrypt across an entire table to find a matching key creates a severe denial-of-service vulnerability. Indexing the plaintext prefix (`sk_live_...`) limits the bcrypt verification to an exact 1-row lookup. |
| **Soft Delete vs. Hard Delete for Keys** | Revoking an API key sets `active=False` and timestamps `revoked_at`. This preserves an immutable audit trail for security incident response while immediately denying authorization. |
| **Separated Liveness and Readiness Probes** | If a downstream database experiences a temporary connection spike, the gateway should signal orchestration (Kubernetes, Render) to halt incoming traffic (`/ready` $\to$ `503`) without triggering a cascade of unnecessary container restarts (`/health` $\to$ `200`). |
