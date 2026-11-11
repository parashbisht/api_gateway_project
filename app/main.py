from contextlib import asynccontextmanager
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from starlette.exceptions import HTTPException as StarletteHTTPException
from fastapi.exceptions import RequestValidationError

from app.core.config import settings
from app.core.logger import get_logger
from app.core.exceptions import (
    http_exception_handler,
    validation_exception_handler,
    unhandled_exception_handler,
)
from app.db.base import Base
from app.db.session import engine
import app.models  # Registers all SQLAlchemy models on Base.metadata
from app.api.v1.router import api_router
from app.api.v1 import health
from app.middleware import (
    RequestIDMiddleware,
    SecurityHeadersMiddleware,
    log_requests_middleware,
)

logger = get_logger("api_gateway.main")


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Ensure database tables exist on startup if database is available
    try:
        Base.metadata.create_all(bind=engine)
    except Exception as exc:
        logger.warning(
            "Database table initialization skipped during startup",
            extra={"error": str(exc)},
        )
    yield


app = FastAPI(title="API Gateway", lifespan=lifespan)


@app.get("/", tags=["root"])
def root():
    return {
        "message": "API Gateway is running",
        "docs": "/docs",
        "health": "/health",
    }


# Mount API routers
app.include_router(health.router)
app.include_router(api_router)

# Middleware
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

# Centralized exception handlers
app.add_exception_handler(StarletteHTTPException, http_exception_handler)
app.add_exception_handler(RequestValidationError, validation_exception_handler)
app.add_exception_handler(Exception, unhandled_exception_handler)
