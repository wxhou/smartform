from typing import Optional
from uuid import uuid4
from datetime import timedelta
from sqlalchemy import  or_, select
from fastapi import APIRouter, Depends, Form, BackgroundTasks
from fastapi.security import OAuth2PasswordRequestForm
from common.security import create_access_token, create_refresh_token, decrypt_refresh_token
from common.response import ErrCode, response_ok, response_err
from common.resolve import dump_object, load_object
from app.extensions import get_db, AsyncSession, get_redis, aioredis
from app.settings import settings
from app.utils.logger import logger
from app.api.helper import get_client_info
from .auth import authenticate, oauth2_schema
from .models import User
from .schemas import RefreshToken, AppKey
from .tasks import log_login_task


login_router = APIRouter(tags=['Login'])

@login_router.post('/get-token')
async def get_token(
    background_tasks: BackgroundTasks,
    data: AppKey,
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
    client_info:dict = Depends(get_client_info)
):
    """获取api-token"""
    user_obj = await db.scalar(select(User).where(
        User.appkey==data.appkey, or_(User.is_active==True, User.role=='admin'), User.status==0))
    if user_obj is None:
        return response_err(ErrCode.COMMON_PERMISSION_ERR)
    api_token = uuid4().hex
    await redis.set('smartform_third_api_token_' + api_token, user_obj.appsecret, ex=6*60*60)
    user_obj.token = api_token
    await db.commit()
    # ADD LOG LOGIN
    background_tasks.add_task(
        log_login_task,
        uid=user_obj.id,
        uname=user_obj.name,
        **client_info,
        client_app='三方验证'
    )
    return response_ok(data={'api_token': api_token})


@login_router.post('/login', summary='登录接口')
async def login_access_token(
    background_tasks: BackgroundTasks,
    captcha: Optional[str] = Form(default=None, description='验证码', pattern=r'\d{4}'),
    form_data: OAuth2PasswordRequestForm = Depends(),
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
    client_info:dict = Depends(get_client_info)
):
    """登录"""
    if captcha:
        if not await redis.exists(f"smartform_login_captcha_{captcha}"):
            return response_err(ErrCode.CAPTCHA_EXPIRED_ERROR)
    user: User = await authenticate(db, form_data.username, form_data.password)
    if not user:
        logger.error(ErrCode.UNAME_OR_PWD_ERROR)
        return response_err(ErrCode.UNAME_OR_PWD_ERROR)
    if not user.is_active:
        return response_err(ErrCode.USER_NOT_ACTIVE)
    access_token = create_access_token(data={"sub": user.username, "id": user.id})
    refresh_token = create_refresh_token(data={"sub": user.username, "id": user.id})
    await redis.set("smartform_access_token_{}".format(access_token), refresh_token,
                    ex=timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES))
    await redis.set("smartform_refresh_token_{}".format(refresh_token), access_token,
                    ex=timedelta(minutes=settings.REFRESH_TOKEN_EXPIRE_MINUTES))
    # add login log
    background_tasks.add_task(
        log_login_task,
        uid=user.id,
        uname=user.name,
        **client_info,
        client_app='自主登录'
    )
    result = user.to_dict()
    logger.info(result)
    return response_ok(
        data=result,
        access_token=access_token,
        refresh_token=refresh_token,
        token_type=settings.JWT_TOKEN_TYPE
    )




@login_router.post('/login/refresh', summary='刷新token接口')
async def login_refresh_token(
    data: RefreshToken,
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
):
    """刷新token接口"""
    username, uid = decrypt_refresh_token(data.refresh_token)
    _key_name = f'weblog_login_temporary_{uid}'
    res = await redis.get(_key_name)
    if res:
        return response_ok(load_object(res))
    user_obj = await db.scalar(select(User).where(User.id==uid,
                                                  User.status==0))
    if user_obj is None:
        return response_err(ErrCode.USER_NOT_EXISTS)
    if not await redis.exists("smartform_refresh_token_{}".format(data.refresh_token)):
        return response_err(ErrCode.TOKEN_INVALID_ERROR)
    access_token = create_access_token(data={"sub": username, "id": uid})
    refresh_token = create_refresh_token(data={"sub": username, "id": uid})
    await redis.set("smartform_access_token_{}".format(access_token), refresh_token,
                    ex=timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES))
    await redis.set("smartform_refresh_token_{}".format(refresh_token), access_token,
                    ex=timedelta(minutes=settings.REFRESH_TOKEN_EXPIRE_MINUTES))
    result_data = dict(
        access_token=access_token,
        refresh_token=refresh_token,
        token_type=settings.JWT_TOKEN_TYPE
    )
    await redis.set(_key_name, dump_object(result_data), ex=10)
    return response_ok(data=result_data)



@login_router.post('/logout', summary='退出登录')
async def logout(
    redis: aioredis.Redis = Depends(get_redis),
    token: str = Depends(oauth2_schema)
):
    """登出"""
    refresh_token = await redis.get("smartform_access_token_{}".format(token))
    await redis.delete("smartform_access_token_{}".format(token))
    if refresh_token:
        await redis.delete("smartform_refresh_token_{}".format(refresh_token))
    return response_ok()