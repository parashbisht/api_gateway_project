"""
Backward-compatibility alias.
The gateway router and its simulated microservice subrouters are now unified in app.api.v1.gateway.
"""
from app.api.v1.gateway import router

__all__ = ["router"]
