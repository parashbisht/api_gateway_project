from fastapi import APIRouter, Depends, Request
from app.deps import rate_limited_identity
from app.models.user import User
from app.services.external_client import call_downstream_service
from app.services import user_service, product_service, order_service

router = APIRouter(prefix="/gateway")


@router.get("/ping", tags=["gateway"])
def gateway_ping(current_identity: User = Depends(rate_limited_identity)):
    return {
        "message": "Authenticated successfully",
        "user_id": current_identity.id,
        "email": current_identity.email,
        "plan": current_identity.plan,
    }


@router.get("/external-check", tags=["gateway"])
async def external_check(request: Request, delay: int = 2):
    """
    Demonstrates downstream timeout handling by calling a public test
    endpoint that can be made to respond slowly on purpose.
    """
    request_id = getattr(request.state, "request_id", None)
    url = f"https://httpbin.org/delay/{delay}"
    result = await call_downstream_service(url, request_id=request_id)
    return {"message": "Downstream call succeeded", "delay_requested": delay}


# Mount simulated downstream microservices under the gateway
router.include_router(user_service.router, tags=["gateway -> user-service"])
router.include_router(product_service.router, tags=["gateway -> product-service"])
router.include_router(order_service.router, tags=["gateway -> order-service"])
