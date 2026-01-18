from fastapi import APIRouter
from .views import router as analytics_router

router = APIRouter()
router.include_router(analytics_router, tags=['Analytics'])