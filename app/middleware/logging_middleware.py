import time
from fastapi import Request
from starlette.concurrency import run_in_threadpool
from app.db.session import SessionLocal
from app.models.request_log import RequestLog
from app.core.logger import get_logger

logger = get_logger("api_gateway.requests")


async def log_requests_middleware(request: Request, call_next):
    start_time = time.time()

    response = await call_next(request)

    duration_ms = round((time.time() - start_time) * 1000, 2)
    request_id = getattr(request.state, "request_id", None)
    user_id = getattr(request.state, "user_id", None)

    def write_request_log() -> None:
        db = SessionLocal()
        try:
            log_entry = RequestLog(
            user_id=user_id,
            endpoint=request.url.path,
            method=request.method,
            ip_address=request.client.host if request.client else "unknown",
            status_code=response.status_code,
            response_time_ms=duration_ms,
            )
            db.add(log_entry)
            db.commit()
        except Exception:
            logger.error(
                "Failed to write request log to database",
                extra={"request_id": request_id, "error": "db_write_failed"},
            )
        finally:
            db.close()

    await run_in_threadpool(write_request_log)

    # Structured stdout log — separate from the DB row, this is what
    # production log viewers (Render, etc.) actually show in real time.
    log_level = logger.error if response.status_code >= 500 else (
        logger.warning if response.status_code >= 400 else logger.info
    )
    log_level(
        "Request completed",
        extra={
            "request_id": request_id,
            "method": request.method,
            "path": request.url.path,
            "status_code": response.status_code,
            "response_time_ms": duration_ms,
            "user_id": user_id,
        },
    )

    return response