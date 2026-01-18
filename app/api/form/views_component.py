import os, json, asyncio
from typing import Literal
from tempfile import SpooledTemporaryFile
from sqlalchemy import insert, select
from fastapi import APIRouter, Depends, Security, Query, UploadFile, File, Form, BackgroundTasks
from common.response import ErrCode, response_err, response_ok
from app.extensions import get_db, AsyncSession
from app.extensions import get_mongo, MongoClient
from app.utils.logger import logger
from app.api.helper import get_client_info
from app.api.user.models import User
from app.api.user.auth import get_current_active_user
from app.api.system.tasks import log_operation_task
from .tasks import service_import_task



router = APIRouter()





@router.post('/service/data/load', summary='导入业务数据json', description='User')
async def service_data_load(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(description='上传文件'),
    ctype: Literal["1","2","3"] = Form(description='1用户2部门3用户部门关系表'),
    db: AsyncSession = Depends(get_db),
    mongo: MongoClient = Depends(get_mongo),
    client_info: dict = Depends(get_client_info),
    current_user: User = Security(get_current_active_user, scopes=['user'])
):
    """服务数据装载"""
    ext = os.path.splitext(file.filename)[1]
    if ext != '.json':
        return response_err(ErrCode.FILE_TYPE_ERROR)
    with SpooledTemporaryFile(max_size=50) as temp:
        temp.write(await file.read())
        temp.seek(0)
        data = json.load(temp)
    if current_user.appkey is None:
        return response_err(ErrCode.COMMON_PERMISSION_ERR)
    background_tasks.add_task(service_import_task, data, ctype, current_user.appkey)
    background_tasks.add_task(
        log_operation_task,
        uid=current_user.id,
        uname=current_user.name,
        ip_addr=client_info['ip_addr'],
        ip_position=client_info['ip_position'],
        module='template/component',
        type_op='service/load/data',
        detail=f"ctype: {ctype}"
    )
    return response_ok()



@router.get('/user/list', summary='用户列表', description='User')
async def user_list(
    dept_id: int = Query(default=0, description='部门ID'),
    mongo: MongoClient = Depends(get_mongo),
    current_user: User = Security(get_current_active_user, scopes=['user'])
):
    """用户组件列表
    """
    if current_user.appkey not in await mongo.list_database_names():
        return response_err(ErrCode.QUERY_NOT_EXISTS)
    mongodb = mongo[current_user.appkey]
    user_coll = mongodb['user']
    user_dept_coll = mongodb['user_department']
    user_dept_docs = user_dept_coll.find({'dept_id': dept_id, 'status': 0}, {'userid': True})
    user_docs = user_coll.find({'userid': {"$in": [doc['userid'] async for doc in user_dept_docs]}, 'status': 0}, {'name': True, 'userid': True})
    result = []
    async for doc in user_docs:
        doc['_id'] = str(doc['_id'])
        result.append(doc)
    return response_ok(data=result)


@router.get('/user/info', summary='用户详情', description='User')
async def user_info(
    userid: str = Query(description='用户ID'),
    mongo: MongoClient = Depends(get_mongo),
    current_user: User = Security(get_current_active_user, scopes=['user'])
):
    """用户组件列表
    """
    if current_user.appkey not in await mongo.list_database_names():
        return response_err(ErrCode.QUERY_NOT_EXISTS)
    mongodb = mongo[current_user.appkey]
    user_coll = mongodb['user']
    document = await user_coll.find_one({'userid': userid, 'status': 0}, {'name': True, 'userid': True})
    if document is None:
        return response_err(ErrCode.QUERY_NOT_EXISTS)
    document['_id'] = str(document['_id'])
    return response_ok(data=document)


@router.get('/department/list', summary='部门列表', description='User')
async def department_list(
    dept_id: int = Query(default=0, description='部门ID'),
    mongo: MongoClient = Depends(get_mongo),
    current_user: User = Security(get_current_active_user, scopes=['user'])
):
    """部门列表"""
    if current_user.appkey not in await mongo.list_database_names():
        return response_err(ErrCode.QUERY_NOT_EXISTS)
    mongodb = mongo[current_user.appkey]
    _coll = mongodb['department']
    documents = _coll.find({'parent_id': dept_id, 'status': 0})
    result = []
    async for document in documents:
        document['_id'] = str(document['_id'])
        result.append(document)
    return response_ok(
        data=result
    )



@router.get('/department/info', summary='部门详情', description='User')
async def department_info(
    dept_id: int = Query(description='部门ID'),
    mongo: MongoClient = Depends(get_mongo),
    current_user: User = Security(get_current_active_user, scopes=['user'])
):
    """部门列表"""
    if current_user.appkey not in await mongo.list_database_names():
        return response_err(ErrCode.QUERY_NOT_EXISTS)
    mongodb = mongo[current_user.appkey]
    _coll = mongodb['department']
    document = await _coll.find_one({'dept_id': dept_id, 'status': 0})
    if document is None:
        return response_err(ErrCode.QUERY_NOT_EXISTS)
    document['_id'] = str(document['_id'])
    return response_ok(
        data=document
    )


@router.get('/sign', summary='签名', description='User')
async def sign(
    userid: str = Query(description='业务用户唯一标识'),
    mongo: MongoClient = Depends(get_mongo),
    current_user: User = Security(get_current_active_user, scopes=['user'])
):
    """签名"""
    if current_user.appkey not in await mongo.list_database_names():
        return response_err(ErrCode.QUERY_NOT_EXISTS)
    mongodb = mongo[current_user.appkey]
    _coll = mongodb['user']
    result = await _coll.find_one({'userid': userid, 'status': 0}, {"name": True})
    result.pop('_id')
    return response_ok(data=result)


@router.get('/sign/qrcode', summary='扫码签名', description='User')
async def sign_qrcode(
    unionid: str = Query(description='二维码数据'),
    mongo: MongoClient = Depends(get_mongo),
    current_user: User = Security(get_current_active_user, scopes=['user'])
):
    """扫码签名"""
    if current_user.appkey not in await mongo.list_database_names():
        return response_err(ErrCode.QUERY_NOT_EXISTS)
    mongodb = mongo[current_user.appkey]
    _coll = mongodb['user']
    result = await _coll.find_one({'unionid': unionid, 'status': 0}, {"name": True})
    result.pop('_id')
    return response_ok(data=result)