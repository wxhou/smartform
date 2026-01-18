from fastapi import FastAPI
from .user.views_login import login_router
from .base.router import base_router
from .form.router import form_router
from .user.router import user_router
from .system.router import system_router
from .analytics.router import router as analytics_router
from .workflow.router import workflow_api_router


def register_router(app: FastAPI):
    """ 注册路由 """
    app.include_router(login_router)
    app.include_router(user_router, prefix='/user')
    app.include_router(base_router, prefix='/base')
    app.include_router(form_router, prefix='/template')
    app.include_router(system_router, prefix='/system')
    app.include_router(analytics_router, prefix='/analytics')
    app.include_router(workflow_api_router, prefix='/workflow')