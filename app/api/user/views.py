import json
import secrets
from typing import Optional
from sqlalchemy import select, or_, update
from fastapi import APIRouter, Query, Body, Depends, Security, BackgroundTasks
from common.response import ErrCode, response_ok, response_err
from common.pagation import PageNumberPagination
from common.security import set_password
from app.extensions import get_db, AsyncSession, get_redis, aioredis
from app.utils.logger import logger
from .auth import get_current_active_user
from .models import User, UserTemplate
from .schemas import UserInsertSchema, UserModifySchema, UserDeleteSchema
from .tasks import generate_user_avatar_task


admin_router = APIRouter()


@admin_router.post('/insert', summary='创建用户', description='ADMIN权限')
async def user_insert(
    background_tasks: BackgroundTasks,
    args: UserInsertSchema,
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
    current_user: User = Security(get_current_active_user, scopes=['admin'])
):
    """用户详情"""
    user_obj = await db.scalar(select(User).where(User.username==args.username))
    if user_obj is not None:
        return response_err(ErrCode.UNAME_HAS_OCCUPIED)
    user_obj = User(
        name=args.name or args.username,
        username=args.username,
        mobile=args.mobile,
        appkey=secrets.token_hex(16),
        appsecret=secrets.token_urlsafe(64),
        password_hash=set_password(args.password),
        is_active=True,
        role=args.role
    )
    db.add(user_obj)
    await db.commit()
    background_tasks.add_task(generate_user_avatar_task, user_obj.id)
    return response_ok(data=user_obj.to_dict(include=['id']))


@admin_router.get('/list', summary='用户列表接口', description='ADMIN权限')
async def user_list(
    username: str = Query(default=None, description='搜索用户名'),
    paginate: PageNumberPagination = Depends(),
    redis: aioredis.Redis = Depends(get_redis),
    current_user: User = Security(get_current_active_user, scopes=['admin'])
):
    """用户详情"""
    query_filter = [User.status==0]
    if username:
        query_filter.append(User.username.ilike(f"%{username}%"))
    result_data = await paginate(User, query_filter)
    return response_ok(**result_data)


@admin_router.post('/modify', summary='修改用户信息接口', description="User权限")
async def user_modify(
    args: UserModifySchema,
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
    current_user: User = Security(get_current_active_user, scopes=['admin'])
):
    """修改用户详情"""
    user_obj = await db.scalar(select(User).where(User.id==args.uid, User.status==0))
    if user_obj is None:
        return response_err(ErrCode.USER_NOT_EXISTS)
    if args.is_active is not None:
        user_obj.is_active=args.is_active
    if args.name:
        user_obj.name=args.name
    await db.commit()
    return response_ok(data=user_obj.to_dict())


@admin_router.post('/delete', summary='删除用户接口', description="User权限")
async def user_delete(
    args: UserDeleteSchema,
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
    current_user: User = Security(get_current_active_user, scopes=['admin'])
):
    """用户详情"""
    user_objs = (await db.scalars(select(User).where(User.id.in_(args.uid),
                                                User.role!='admin',
                                                User.status==0))).all()
    if not user_objs:
        return response_err(ErrCode.USER_NOT_EXISTS)
    for user_obj in user_objs:
        user_obj.status = -1
    await db.commit()
    return response_ok()



@admin_router.get('/info', summary='用户详情接口', description="User权限")
async def user_info(
    uid: str = Query(default=None, description='用户ID'),
    username: str = Query(default=None, description='用户名'),
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
    current_user: User = Security(get_current_active_user, scopes=['user'])
):
    """用户详情"""
    if current_user.role != 'admin':
        return response_ok(data=current_user.to_dict())
    if uid or username:
        user_obj = await db.scalar(select(User).where(
        or_(User.id==uid, User.username==username), User.status==0))
        if user_obj is None:
            return response_err(ErrCode.USER_NOT_EXISTS)
        return response_ok(data=user_obj.to_dict())
    return response_ok(data=current_user.to_dict())


@admin_router.post('/reset-password', summary='重置用户密码接口', description="ADMIN权限")
async def user_reset_password(
    uid: Optional[int] = Body(default=None, description='用户ID', ge=1),
    password: str = Body(description='新密码', pattern=r'[a-zA-Z0-9]{8,16}'),
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
    current_user: User = Security(get_current_active_user, scopes=['user'])
):
    """用户详情"""
    if uid is None and current_user.role != 'admin':
        await db.execute(update(User).where(User.id==current_user.id, User.status==0).values(password_hash=set_password(password)))
        await db.commit()
        return response_ok(data=current_user.to_dict())
    if uid and current_user.role != 'admin':
        return response_err(ErrCode.COMMON_PERMISSION_ERR)
    user_obj = await db.scalar(select(User).where(User.id==uid, User.status==0))
    if user_obj is None:
        return response_err(ErrCode.USER_NOT_EXISTS)
    await db.execute(update(User).where(User.id==user_obj.id, User.status==0).values(password_hash=set_password(password)))
    await db.commit()
    return response_ok(data=user_obj.to_dict())



@admin_router.get('/update/template', summary='获取用户模板配置', description="USER权限")
async def get_user_template_conf(
    uid: str = Query(default=None, description='用户ID'),
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
    current_user: User = Security(get_current_active_user, scopes=['user'])
):
    """获取用户模板配置"""
    if uid is None:
        uid = current_user.id
    user_obj = await db.scalar(select(User).where(User.id==uid), User.status==0)
    if user_obj is None:
        return response_err(ErrCode.USER_NOT_EXISTS)
    obj = await db.scalar(select(UserTemplate).where(UserTemplate.uid==uid, UserTemplate.status==0).order_by(UserTemplate.id.desc()))
    if obj is None:
        return response_err(ErrCode.QUERY_NOT_EXISTS)
    return response_ok(data=obj.to_dict())


@admin_router.post('/update/template', summary='更新模板配置', description="admin权限")
async def user_template_conf(
    content: dict = Body(description='模板配置对象'),
    uid: int = Body(description='用户ID', ge=1),
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
    current_user: User = Security(get_current_active_user, scopes=['admin'])
):
    """更新用户模板配置"""
    user_obj = await db.scalar(select(User).where(User.id==uid, User.status==0))
    if user_obj is None:
        return response_err(ErrCode.USER_NOT_EXISTS)
    obj = UserTemplate(
        uid=uid,
        content=json.dumps(content),
        creator=current_user.id,
        creator_name=current_user.name
    )
    db.add(obj)
    await db.commit()
    return response_ok(obj.to_dict())