from fastapi import APIRouter

from src.api.v1.analytics import router as analytics_router
from src.api.v1.auth import router as auth_router
from src.api.v1.health import router as health_router
from src.api.v1.routes import router as routes_router
from src.api.v1.shipments import router as shipments_router
from src.api.v1.vehicles import router as vehicles_router


api_router = APIRouter()

api_router.include_router(health_router)
api_router.include_router(auth_router)
api_router.include_router(vehicles_router)
api_router.include_router(shipments_router)
api_router.include_router(routes_router)
api_router.include_router(analytics_router)
