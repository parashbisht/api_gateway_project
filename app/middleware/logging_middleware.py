import time
import logging
from fastapi import Request
from app.core.logger import get_logger

logger = get_logger("clinic.requests")


async def log_requests_middleware(request: Request, call_next):
    start_time = time.time()

    response = await call_next(request)

    duration_ms = round((time.time() - start_time) * 1000, 2)
    request_id = getattr(request.state, "request_id", None)

    log_level = (
        logger.error
        if response.status_code >= 500
        else (logger.warning if response.status_code >= 400 else logger.info)
    )
    log_level(
        "Request completed",
        extra={
            "request_id": request_id,
            "method": request.method,
            "path": request.url.path,
            "status_code": response.status_code,
            "response_time_ms": duration_ms,
        },
    )

    return response
