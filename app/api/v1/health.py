from fastapi import APIRouter, Response, status
from sqlalchemy import text
from app.db.session import SessionLocal
from app.core.logger import get_logger

router = APIRouter(prefix="/api/v1", tags=["health"])
logger = get_logger("clinic.health")


@router.get("/health")
def liveness_check():
    """Liveness only: is the FastAPI process itself running?"""
    return {"status": "alive"}


@router.get("/ready")
def readiness_check(response: Response):
    """Readiness: is PostgreSQL reachable?"""
    db_status = "ok"
    db = SessionLocal()
    try:
        db.execute(text("SELECT 1"))
    except Exception:
        logger.exception("PostgreSQL readiness check failed")
        db_status = "unreachable"
    finally:
        db.close()

    is_ready = db_status == "ok"
    if not is_ready:
        response.status_code = status.HTTP_503_SERVICE_UNAVAILABLE

    return {
        "status": "ready" if is_ready else "not_ready",
        "dependencies": {"database": db_status},
    }
