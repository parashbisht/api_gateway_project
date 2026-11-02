# Clinic Appointment Booking API

A REST API for a fictional clinic, built by converting the existing FastAPI API Gateway project. It uses FastAPI, SQLAlchemy 2.x, PostgreSQL, Pydantic, Alembic, JWT, bcrypt, pytest, and Docker Compose.

## What it does

- Patient registration and OAuth2-password login with signed JWTs.
- Doctor and patient roles, with doctor profiles managed by doctors or administrators.
- Weekly working hours, blocked periods, and generated appointment slots.
- Patient booking, cancellation, and rescheduling; doctors see their own schedules.
- PostgreSQL constraints prevent concurrent double-booking.
- Mock email notifications by default; optional SMTP delivery.
- Request IDs, structured request logs, security headers, centralized errors, and health endpoints.

There are no gateway API-key, rate-plan, upstream-routing, analytics, Redis, or AI endpoints in the clinic application. The original source and migration remain available in Git history. The clinic migration does not drop existing gateway tables or user records.

## Architecture

```text
app/
  api/v1/       HTTP routers and endpoint authorization
  core/         settings, JWT/password security, errors, logging
  db/           SQLAlchemy base and sessions
  middleware/   request ID, request logging, security headers
  models/       users, doctor profiles, availability, blocked periods, appointments
  schemas/      Pydantic request/response validation
  services/     email notification service
alembic/        PostgreSQL schema migrations
tests/          isolated PostgreSQL-backed API and concurrency tests
```

```mermaid
erDiagram
    USERS ||--o| DOCTOR_PROFILES : has
    USERS ||--o{ DOCTOR_AVAILABILITIES : defines
    USERS ||--o{ BLOCKED_PERIODS : blocks
    USERS ||--o{ APPOINTMENTS : "patient_id"
    USERS ||--o{ APPOINTMENTS : "doctor_id"

    USERS {
        int id PK
        string email UK
        string hashed_password
        string role
        boolean is_active
        datetime created_at
    }
    DOCTOR_PROFILES {
        int id PK
        int user_id FK,UK
        string specialization
        string license_number
        string bio
        decimal consultation_fee
        boolean is_active
    }
    DOCTOR_AVAILABILITIES {
        int id PK
        int doctor_id FK
        int day_of_week
        time start_time
        time end_time
    }
    BLOCKED_PERIODS {
        int id PK
        int doctor_id FK
        datetime starts_at
        datetime ends_at
        string reason
    }
    APPOINTMENTS {
        int id PK
        int doctor_id FK
        int patient_id FK
        datetime starts_at
        datetime ends_at
        string status
    }
```

## Run locally with Docker

Prerequisites: Docker Desktop / Docker Engine with Compose.

```bash
cp .env.example .env
# Replace SECRET_KEY with a random value for any non-local deployment.
docker compose up --build
```

The app waits for PostgreSQL, applies `alembic upgrade head`, then starts Uvicorn. API docs are at `http://localhost:8001/docs` by default; change `APP_PORT` in `.env` if needed. Liveness and readiness are `/api/v1/health` and `/api/v1/ready`.

The Compose defaults are for local learning only. Do not use the example database password or secret key in a deployed environment.

### Browser demo

Open `http://localhost:8001/` for the responsive browser demo. It uses the same FastAPI server and API, so no separate frontend build or CORS setup is required. Patients can register/sign in, browse doctors and available times, book, cancel, and reschedule appointments. Doctors can manage their profile, weekly hours, and blocked periods. The browser demo is for learning only and is not intended for real patient data.

The first admin and doctor roles still need to be created by an operator through the database, as described below. Once those accounts are promoted, sign out and back in so the browser receives a token with the updated role.

## Run without Docker

Use Python 3.12+ and a PostgreSQL database:

```bash
python -m venv .venv
# Linux/macOS:
source .venv/bin/activate
# Windows PowerShell:
# .venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env
# Set DATABASE_URL to your local PostgreSQL database.
alembic upgrade head
uvicorn app.main:app --reload
```

Schema changes are migration-managed. Do not use `Base.metadata.create_all()` in the application; apply migrations before starting a fresh database.

## Authentication and doctor setup

Registration always creates a patient account; clients cannot choose privileged roles. `POST /doctors` requires an administrator or a doctor. To create the first administrator, an operator with trusted database access can promote a registered account:

```sql
UPDATE users SET role = 'admin' WHERE email = 'admin@example.com';
```

After logging in as that administrator, register the intended doctor's account as a patient and create the profile with `POST /api/v1/doctors`, including its `user_id`. The endpoint promotes that account to the doctor role. Doctors may create and update only their own profile; administrators may create profiles for patient accounts and update all doctor profiles.

## API endpoints

| Method | Path | Access | Purpose |
|---|---|---|---|
| POST | `/api/v1/auth/register` | Public | Register a patient |
| POST | `/api/v1/auth/login` | Public | OAuth2 form login (`username` is email) |
| GET | `/api/v1/auth/me` | Authenticated | Current account |
| GET | `/api/v1/doctors` | Public | List active doctor profiles |
| GET | `/api/v1/doctors/{doctor_id}` | Public | View a doctor profile |
| POST | `/api/v1/doctors` | Doctor/admin | Create a profile; admins provide `user_id` |
| PATCH | `/api/v1/doctors/{doctor_id}` | Owner/admin | Update a profile |
| POST | `/api/v1/doctors/{doctor_id}/availability` | Owner/admin | Set weekly working hours |
| POST | `/api/v1/doctors/{doctor_id}/blocked-periods` | Owner/admin | Block an unavailable date/time range |
| GET | `/api/v1/doctors/{doctor_id}/slots?date=YYYY-MM-DD` | Public | List available slots |
| POST | `/api/v1/appointments` | Patient | Book an appointment |
| GET | `/api/v1/appointments/me` | Authenticated | List own appointments (doctor schedules for doctors) |
| GET | `/api/v1/appointments/{appointment_id}` | Owner/doctor/admin | View an appointment |
| PATCH | `/api/v1/appointments/{appointment_id}/cancel` | Owner/admin | Cancel and release the slot |
| PATCH | `/api/v1/appointments/{appointment_id}/reschedule` | Owner/admin | Move an appointment |

`starts_at` and blocked-period timestamps must include an ISO 8601 timezone offset. They are normalized to UTC for storage and responses. Working hours and requested slot dates use `CLINIC_TIMEZONE`. Slot duration is configured by `APPOINTMENT_DURATION_MINUTES`.

### Example requests

Register, then log in:

```bash
curl -X POST http://localhost:8001/api/v1/auth/register \
  -H "Content-Type: application/json" \
  -d '{"email":"patient@example.com","password":"correct-horse-battery"}'

curl -X POST http://localhost:8001/api/v1/auth/login \
  -H "Content-Type: application/x-www-form-urlencoded" \
  -d "username=patient@example.com&password=correct-horse-battery"
```

Use the returned bearer token to book a listed slot:

```bash
curl "http://localhost:8001/api/v1/doctors/1/slots?date=2026-11-02"

curl -X POST http://localhost:8001/api/v1/appointments \
  -H "Authorization: Bearer <access-token>" \
  -H "Content-Type: application/json" \
  -d '{"doctor_id":1,"starts_at":"2026-11-02T09:00:00Z"}'
```

Use `PATCH /api/v1/appointments/{id}/cancel` to cancel or `PATCH /api/v1/appointments/{id}/reschedule` with `{"starts_at":"2026-11-02T10:00:00Z"}` to reschedule.

## Double-booking protection

The Python availability check provides an early, user-friendly conflict response, but it is not the concurrency guarantee. The PostgreSQL migration enables `btree_gist` and installs partial GiST exclusion constraints on `(doctor_id, tstzrange(starts_at, ends_at))` and `(patient_id, tstzrange(starts_at, ends_at))` for scheduled appointments. PostgreSQL atomically rejects overlapping inserts/updates, including simultaneous requests, and the API rolls back the losing transaction and returns HTTP 409.

Appointments use half-open time ranges (`[start, end)`), so adjacent appointments do not conflict. Cancellation changes the status, removing the row from the partial constraints and releasing the slot. Rescheduling is one database update; a conflict rolls the update back and leaves the original appointment unchanged.

## Email behavior

`EMAIL_BACKEND=mock` is the default and safe for tests/local development. Messages are recorded in the process-local `sent_messages` list and logged. Set `EMAIL_BACKEND=smtp` and configure the `SMTP_*` environment variables to use SMTP. SMTP calls have a configurable timeout. Email delivery occurs after the database commit; notification exceptions are logged but do not undo a successful booking/cancellation.

## Migrations and existing databases

```bash
alembic upgrade head
alembic current
```

The clinic migration follows the prior API Gateway Alembic revision, adds clinic schema and any missing user role/activity columns, and deliberately leaves legacy tables and account data untouched. Back up an existing database before any schema change. Remove unused gateway tables separately only after reviewing and backing up the data.

## Tests

Tests drop and recreate tables between cases, so configure an isolated test database only. The default is `api_gateway_test`; overrides must use a database name ending in `_test`:

```bash
TEST_DATABASE_URL=postgresql+psycopg2://postgres:postgres@localhost:5432/api_gateway_test pytest
```

The suite uses PostgreSQL because the exclusion constraints and concurrent-booking guarantee are PostgreSQL-specific. Never point `TEST_DATABASE_URL` at a production or development database.
