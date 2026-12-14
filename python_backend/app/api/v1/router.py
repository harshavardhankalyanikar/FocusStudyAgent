from fastapi import APIRouter
from app.api.v1.auth import router as auth_router
from app.api.v1.devices import router as devices_router
from app.api.v1.agent import router as agent_router
from app.api.v1.applications import router as apps_router
from app.api.v1.restrictions import router as restrictions_router
from app.api.v1.usage import router as usage_router
from app.api.v1.study import router as study_router
from app.api.v1.dashboard import router as dashboard_router
from app.api.v1.reports import router as reports_router

api_v1_router = APIRouter()

api_v1_router.include_router(auth_router)
api_v1_router.include_router(devices_router)
api_v1_router.include_router(agent_router)
api_v1_router.include_router(apps_router)
api_v1_router.include_router(restrictions_router)
api_v1_router.include_router(usage_router)
api_v1_router.include_router(study_router)
api_v1_router.include_router(dashboard_router)
api_v1_router.include_router(reports_router)
