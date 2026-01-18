from fastapi import APIRouter
from .views import router as admin_router
from .views_fill import router as fill_router
from .views_component import router as component_router


form_router = APIRouter()
form_router.include_router(admin_router, tags=['Form'])
form_router.include_router(fill_router, prefix='/fill', tags=['Fill'])
form_router.include_router(component_router, prefix='/component', tags=['Component'])