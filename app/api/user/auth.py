from typing import Optional
from sqlalchemy import select
from fastapi import Depends
from fastapi.security import APIKeyHeader, SecurityScopes
from fastapi.exceptions import HTTPException
from starlette.status import HTTP_401_UNAUTHORIZED
from jwt import PyJWTError

from common.security import verify_password, decrypt_access_token, decrypt_refresh_token
from app.core.oauth2 import CustomOAuth2PasswordBearer
from common.error import UserNotExist, UserNotActive, UserPermissionError, TokenExpiredError
from common.times import timestamp
from app.settings import settings
from app.utils.logger import logger
from app.extensions import get_db, AsyncSession
from app.extensions import get_redis, aioredis

from .models import User


permission_config = {
    'admin': ['admin', 'user', 'guest'],
    'user': ['user', 'guest'],
    'guest': ['guest']
}

oauth2_schema = CustomOAuth2PasswordBearer(tokenUrl=settings.SWAGGER_LOGIN, auto_error=False, scheme_name=settings.JWT_TOKEN_TYPE)
api_token_scheme = APIKeyHeader(name="API-Token", description='Get-token接口获取的值', auto_error=False, scheme_name='API-Token')
timestamp_schema = APIKeyHeader(name="Timestamp", description='13位时间戳', auto_error=False, scheme_name='Timestamp')



async def get_current_user(
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
    token: Optional[str] = Depends(oauth2_schema),
    api_token: Optional[str] = Depends(api_token_scheme),
    timestamp_str: Optional[str] = Depends(timestamp_schema)
):
    """获取当前用户"""
    if api_token and timestamp_str:
        differ_time = timestamp(1000) - int(timestamp_str)
        if differ_time < 0 or differ_time > 15000:
            logger.info(f"timestamp_str is error {differ_time}!")
            raise PyJWTError
        appsecret = await redis.get("smartform_third_api_token_" + api_token)
        if appsecret is None:
            raise TokenExpiredError
        user_obj = await db.scalar(select(User).where(
                        User.appsecret==appsecret, User.status==0))
        if user_obj is None:
            raise UserNotExist
        if user_obj.token == api_token:
            return user_obj
        raise PyJWTError
    if token:
        username, uid = decrypt_access_token(token)
        user_obj = await db.scalar(select(User).where(User.id==uid,
                                    User.username==username,
                                    User.status==0))
        if user_obj is None:
            raise UserNotExist
        return user_obj
    raise HTTPException(
            status_code=HTTP_401_UNAUTHORIZED,
            detail="Not authenticated",
            headers={"WWW-Authenticate": settings.JWT_TOKEN_TYPE.lower()},
        )


async def get_current_active_user(
    security_scope: SecurityScopes,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    if current_user.id == 1:
        return current_user
    if not current_user.is_active:
        raise UserNotActive
    scopes = security_scope.scopes
    if not scopes:
        return current_user
    perm_data = permission_config[current_user.role]
    if not any(scope in perm_data for scope in scopes):
        raise UserPermissionError
    return current_user


async def authenticate(db: AsyncSession, username:str, password: str):
    sql = select(User).where(User.username==username,
                             User.status==0)
    user = (await db.execute(sql)).scalar_one_or_none()
    if user and verify_password(password, user.password_hash):
        return user
    return False