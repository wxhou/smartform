from fastapi import APIRouter
from .views import admin_router


user_router = APIRouter()
user_router.include_router(admin_router, tags=['User'])