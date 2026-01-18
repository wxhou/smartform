from fastapi import APIRouter
from .views import router as workflow_router

# 工作流管理模块路由器
workflow_api_router = APIRouter()

# 包含工作流相关路由
workflow_api_router.include_router(
    workflow_router,
    prefix="/workflow",
    tags=["workflow"]
)