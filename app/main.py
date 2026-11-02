from pathlib import Path

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.v1 import auth as auth_router
from app.api.v1 import doctors as doctors_router
from app.api.v1 import availability as availability_router
from app.api.v1 import appointments as appointments_router
from app.api.v1 import health as health_router
# Import all models so Base.metadata includes every table.
from app.models import user, doctor_profile, availability, blocked_period, appointment  # noqa: F401
from app.middleware.logging_middleware import log_requests_middleware
from app.middleware.security_headers import SecurityHeadersMiddleware
from app.middleware.request_id import RequestIDMiddleware
from starlette.exceptions import HTTPException as StarletteHTTPException
from fastapi.exceptions import RequestValidationError
from app.core.exceptions import (
    http_exception_handler,
    validation_exception_handler,
    unhandled_exception_handler,
)
from app.core.config import settings

app = FastAPI(title="Clinic Appointment Booking API")

WEB_DIR = Path(__file__).resolve().parent / "web"


@app.get("/")
def root():
    return FileResponse(WEB_DIR / "index.html")


app.include_router(auth_router.router)
app.include_router(doctors_router.router)
app.include_router(availability_router.router)
app.include_router(appointments_router.router)
app.include_router(health_router.router)

app.middleware("http")(log_requests_middleware)
app.add_middleware(SecurityHeadersMiddleware)
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.cors_origins_list,
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)
app.add_middleware(RequestIDMiddleware)

app.add_exception_handler(StarletteHTTPException, http_exception_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)
app.add_exception_handler(Exception, unhandled_exception_handler)

app.mount("/static", StaticFiles(directory=WEB_DIR), name="static")
