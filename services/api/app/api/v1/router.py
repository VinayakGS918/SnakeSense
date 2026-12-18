from fastapi import APIRouter

from app.api.v1 import (
    admin_ops,
    assistant,
    auth,
    community,
    dpdp,
    forecasts,
    guidance,
    hospitals,
    identify,
    incidents,
    risk_map,
    stock,
    webhooks,
)

api_router = APIRouter()
api_router.include_router(auth.router)
api_router.include_router(hospitals.router)
api_router.include_router(stock.router)
api_router.include_router(incidents.router)
api_router.include_router(guidance.router)
api_router.include_router(identify.router)
api_router.include_router(risk_map.router)
api_router.include_router(forecasts.router)
api_router.include_router(assistant.router)
api_router.include_router(webhooks.router)
api_router.include_router(dpdp.router)
api_router.include_router(community.router)
api_router.include_router(admin_ops.router)
