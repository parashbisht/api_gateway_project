# API Gateway & Rate Limiter

A production-style **API Gateway built with FastAPI**, designed to demonstrate real-world backend infrastructure patterns such as authentication, rate limiting, request tracing, structured logging, API-key management, subscription plans, analytics, and service routing.

**Live API:** https://api-gateway-project-a8it.onrender.com
**Swagger Docs:** https://api-gateway-project-a8it.onrender.com/docs
**Health Check:** https://api-gateway-project-a8it.onrender.com/health

---

## ✨ Highlights

* 🔐 JWT and API-key authentication
* 🚦 Redis-backed sliding-window rate limiting
* ⚡ Atomic Redis Lua script for concurrency-safe rate limiting
* 🧾 Structured request logging and request IDs
* 🔑 Secure API-key generation, hashing, and revocation
* 📊 Request analytics and usage insights
* 🏗️ Gateway routing for users, products, and orders
* 💳 Free, Premium, and Enterprise subscription plans
* 🛡️ Security headers, CORS configuration, input validation, and centralized errors
* 🐘 PostgreSQL with SQLAlchemy and Alembic migrations
* 🧠 AI gateway module: multi-agent research + outreach generation (CrewAI + Gemini + Tavily)
* 🐳 Docker and Docker Compose support
* 🧪 Automated test suite with concurrency and security coverage

---

## 🏛️ Architecture

```text
                        ┌──────────────────┐
                        │      Client      │
                        └────────┬─────────┘
                                 │
                                 ▼
                     ┌───────────────────────┐
                     │      API Gateway      │
                     │                       │
                     │  Request ID           │
                     │  Authentication       │
                     │  Rate Limiting        │
                     │  Error Handling       │
                     │  Structured Logging   │
                     └───────────┬───────────┘
                                 │
               ┌─────────────────┼─────────────────┐
               ▼                 ▼                 ▼
        ┌────────────┐    ┌────────────┐    ┌────────────┐
        │   Users    │    │ Products   │    │   Orders   │
        └────────────┘    └────────────┘    └────────────┘
               │                 │                 │
               └─────────────────┼─────────────────┘
                                 │
                  ┌──────────────┴──────────────┐
                  ▼                             ▼
           ┌─────────────┐               ┌─────────────┐
           │ PostgreSQL  │               │    Redis    │
           │             │               │             │
           │ Data        │               │ Rate Limits │
           │ API Keys    │               │ Counters    │
           │ Logs        │               │             │
           └─────────────┘               └─────────────┘
```

The gateway centralizes cross-cutting concerns so downstream services don't need to implement authentication, rate limiting, logging, and request tracing independently.

---

## 🛠️ Tech Stack

**Backend**
* Python, FastAPI, SQLAlchemy, Pydantic, Alembic

**Data & Infrastructure**
* PostgreSQL, Redis, Docker, Docker Compose

**Security & Authentication**
* JWT, bcrypt, API keys, configurable CORS, security headers

**AI & Integrations**
* Google Gemini (LLM), Tavily (web search), CrewAI (multi-agent orchestration)

**Testing**
* pytest, FastAPI TestClient, concurrent request testing

---

## 🔐 Authentication

**JWT** — for user-facing clients:
```http
Authorization: Bearer <access_token>
```
Validation includes signature verification, expiration checks, and an explicit algorithm allowlist.

**API Key** — for machine-to-machine access:
```http
X-API-Key: sk_live_...
```
Keys are generated securely; only the hashed value is stored. The raw key is shown once, at creation.

---

## 🚦 Rate Limiting

Redis-backed **sliding window**, enforced via an atomic Redis Lua script to prevent race conditions under concurrent load.

| Plan       | Limit               |
| ---------- | -------------------- |
| Free       | 100 requests/hour   |
| Premium    | 5,000 requests/hour |
| Enterprise | Unlimited            |

Rate-limited responses include:
```http
Retry-After
X-RateLimit-Limit
X-RateLimit-Remaining
X-RateLimit-Reset
```

Redis failures are handled with a fail-open strategy, so a Redis outage doesn't take down the whole API.

---

## 📊 Analytics & Observability

Every request gets an `X-Request-ID` for end-to-end tracing. Structured logs capture request ID, method, endpoint, status code, response time, user identity, and timestamp.

```text
/api/v1/analytics/overview
/api/v1/analytics/top-endpoints
/api/v1/analytics/top-users
```

---

## 🏗️ Gateway Routing

```text
/gateway/users
/gateway/products
/gateway/orders
```

These use real database models while staying structured so they could be split into independent services later.

---

## 🗄️ Database

PostgreSQL stores users, API keys, products, orders, and request logs. Schema changes are managed through Alembic migrations. Collection endpoints support pagination and controlled sorting to avoid unbounded queries.

---

## 🛡️ Security & Reliability

* Password hashing with bcrypt
* JWT expiration and algorithm validation
* API-key hashing and revocation
* Input validation with Pydantic
* Configurable CORS and security response headers
* Centralized error responses and request correlation IDs
* Database connection health checks
* Redis/PostgreSQL readiness checks
* Configurable Redis and outbound request timeouts
* Environment-based secrets

```text
GET /health   → liveness
GET /ready    → verifies infra dependencies (DB, Redis)
```

---

## 🧪 Testing

Covers authentication, API keys, rate limiting, concurrency, Redis integration, security boundaries, and pagination.

```bash
pytest
```

---

## 🚀 Running Locally

```bash
git clone <your-repository-url>
cd api_gateway_project-main
cp .env.example .env
# fill in DB, Redis, JWT, and AI-provider (Gemini/Tavily) credentials
docker compose up --build
```

API: `http://localhost:8000`
Docs: `http://localhost:8000/docs`

> **Note:** The AI gateway module (`/ai/generate-pitch`) requires valid `GEMINI_API_KEY` and `TAVILY_API_KEY` values to function — without them, that one endpoint will fail while the rest of the gateway works normally.

---

## 📌 Project Goals

This project demonstrates backend engineering concerns that go beyond basic CRUD:

**Authentication → Rate Limiting → Observability → Reliability → Security → Scalability**

Rather than each service handling these independently, the gateway provides one centralized, consistent layer.

## 🔭 What I'd Add Next

* Refresh tokens / token rotation for JWT auth
* Per-endpoint rate limit overrides (not just per-plan)
* A `/analytics` dashboard UI instead of raw JSON endpoints
* Circuit breaker around the AI gateway's external calls (Gemini/Tavily)

---

## 📄 License

This project is intended for learning, experimentation, and portfolio demonstration.