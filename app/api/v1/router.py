from fastapi import APIRouter
from app.api.v1 import auth, api_keys, gateway, analytics, plans

api_router = APIRouter()

api_router.include_router(auth.router)
api_router.include_router(api_keys.router)
api_router.include_router(plans.router)
api_router.include_router(analytics.router)
api_router.include_router(gateway.router)

__all__ = ["api_router"]
