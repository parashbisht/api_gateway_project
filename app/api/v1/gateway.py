import asyncio

from fastapi import APIRouter, Depends, HTTPException, status

from app.deps import rate_limited_identity
from app.models.user import User
from app.core.config import settings

router = APIRouter(prefix="/gateway")


@router.get("/ping", tags=["gateway"])
def gateway_ping(current_identity: User = Depends(rate_limited_identity)):
    return {
        "message": "Authenticated successfully",
        "user_id": current_identity.id,
        "email": current_identity.email,
        "plan": current_identity.plan,
    }


@router.get("/downstream", tags=["gateway"])
async def downstream_check(
    delay: float = 0,
    current_identity: User = Depends(rate_limited_identity),
):
    if delay > settings.DOWNSTREAM_TIMEOUT_SECONDS:
        await asyncio.sleep(settings.DOWNSTREAM_TIMEOUT_SECONDS)
        raise HTTPException(
            status_code=status.HTTP_504_GATEWAY_TIMEOUT,
            detail=f"Downstream service did not respond within {settings.DOWNSTREAM_TIMEOUT_SECONDS} seconds.",
        )

    await asyncio.sleep(min(max(delay, 0), settings.DOWNSTREAM_TIMEOUT_SECONDS))
    return {
        "message": "Downstream service reached",
        "delay_requested": delay,
        "source": "simulated",
    }
