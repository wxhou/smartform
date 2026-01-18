from math import ceil
from sqlalchemy import insert, select
from bson.objectid import ObjectId
from fastapi import APIRouter, Depends, Security, Query, Body, BackgroundTasks
from common.response import ErrCode, response_err, response_ok
from app.extensions import get_db, AsyncSession
from app.extensions import get_mongo, MongoClient
from app.utils.logger import logger
from app.api.helper import get_client_info
from app.api.user.models import User
from app.api.user.auth import get_current_active_user
from app.api.system.tasks import log_operation_task
from .models import Template, TemplateVersion


router = APIRouter()




@router.get('/list', summary='表单填报记录列表')
async def fill_list(
    search: str = Query(default=None, description='搜索'),
    tempcode: str = Query(description='模板唯一编码', pattern=r'^T[0-9]{12}'),
    object_id: str = Query(default=None, description='模板版本唯一ID\n此项可在template/history中查询', pattern=r'^[0-9a-fA-F]{24}$'),
    page: int = Query(default=1, description='页数'),
    page_size: int = Query(default=15, description='每页数量'),
    db: AsyncSession = Depends(get_db),
    mongo: MongoClient = Depends(get_mongo),
    current_user: User = Security(get_current_active_user, scopes=['user'])
):
    """填报数据列表"""
    query_filter = [Template.status==0, Template.tempcode==tempcode]
    if current_user.role != "admin":
        query_filter.append(Template.creator==current_user.id)
    obj: Template = await db.scalar(select(Template).where(*query_filter))
    if obj is None:
        return response_err(ErrCode.TEMPLATE_NOT_FOUND)
    if obj.published != True:
        return response_err(ErrCode.TEMPLATE_UNPUBLISHED)

    mongodb = mongo.smartform
    collection = mongodb.get_collection(obj.tempcode)
    query_doc = {'isDelete': 0}
    if object_id:
        query_doc['t_version_id'] = object_id
    _total = await collection.count_documents(query_doc)
    documents = collection.find(query_doc).sort({"create_time": -1}).skip(page_size * (page - 1)).limit(page_size)
    result = []
    async for document in documents:
        document['_id'] = str(document['_id'])
        result.append(document)
    return response_ok(
        data=result,
        total=_total,
        pages=int(ceil(_total / float(page_size)))
    )



@router.post('/modify', summary='修改填报记录')
async def fill_modify(
    background_tasks: BackgroundTasks,
    tempcode: str = Body(description='模板唯一编码', pattern=r'^T[0-9]{12}'),
    fill_id: str = Body(description='模板填报唯一ID', pattern=r'^[0-9a-fA-F]{24}$'),
    content: dict = Body(description='填报内容'),
    db: AsyncSession = Depends(get_db),
    mongo: MongoClient = Depends(get_mongo),
    client_info: dict = Depends(get_client_info),
    current_user: User = Security(get_current_active_user, scopes=['user'])
):
    query_filter = [Template.status==0, Template.tempcode==tempcode]
    if current_user.role != "admin":
        query_filter.append(Template.creator==current_user.id)
    if "_id" in content:
        _value = content.pop('_id')
        logger.debug("content _id: {}".format(_value))

    obj: Template = await db.scalar(select(Template).where(*query_filter))
    if obj is None:
        return response_err(ErrCode.TEMPLATE_NOT_FOUND)
    if obj.published != True:
        return response_err(ErrCode.TEMPLATE_UNPUBLISHED)
    mongodb = mongo.smartform
    fill_collection = mongodb.get_collection(obj.tempcode)
    fill_document1 = await fill_collection.find_one({'_id': ObjectId(fill_id), 'isDelete': 0})
    if fill_document1 is None:
        return response_err(ErrCode.TEMPLATE_FILL_NOT_FOUND)
    if current_user.id not in fill_document1['fill_uids']:
        fill_document1['fill_uids'].append(current_user.id)
        content['fill_uids'] = fill_document1['fill_uids']
    res_doc = await fill_collection.update_one({'_id': ObjectId(fill_id)}, {'$set': content})
    # fill_document2 = await fill_collection.find_one({'_id': ObjectId(fill_id), 'isDelete': 0})
    # fill_document2['_id'] = str(fill_document2['_id'])
    # ADD log op
    background_tasks.add_task(
        log_operation_task,
        uid=current_user.id,
        uname=current_user.name,
        ip_addr=client_info['ip_addr'],
        ip_position=client_info['ip_position'],
        module='template/fill',
        type_op='modify',
        detail=str(content)
    )
    return response_ok(data=res_doc.modified_count)


@router.get('/info', summary='查看填报记录')
async def fill_info(
    tempcode: str = Query(description='模板唯一编码', pattern=r'^T[0-9]{12}'),
    fill_id: str = Query(description='模板填报唯一ID', pattern=r'^[0-9a-fA-F]{24}$'),
    db: AsyncSession = Depends(get_db),
    mongo: MongoClient = Depends(get_mongo),
    current_user: User = Security(get_current_active_user, scopes=['user'])
):
    query_filter = [Template.status==0, Template.tempcode==tempcode]
    if current_user.role != "admin":
        query_filter.append(Template.creator==current_user.id)
    obj: Template = await db.scalar(select(Template).where(*query_filter))
    if obj is None:
        return response_err(ErrCode.TEMPLATE_NOT_FOUND)
    if obj.published != True:
        return response_err(ErrCode.TEMPLATE_UNPUBLISHED)
    mongodb = mongo.smartform
    fill_collection = mongodb.get_collection(obj.tempcode)
    fill_document = await fill_collection.find_one({'_id': ObjectId(fill_id), 'isDelete': 0})
    if fill_document is None:
        return response_err(ErrCode.TEMPLATE_FILL_NOT_FOUND)
    form_collection = mongodb.get_collection('t_template')
    form_document = await form_collection.find_one({'_id': ObjectId(fill_document['t_version_id'])})
    if form_document is None:
        return response_err(ErrCode.TEMPLATE_NOT_CONTENT)

    fill_document['_id'] = str(fill_document['_id'])
    form_document['_id'] = str(form_document['_id'])
    result_data = {
        'fill_data': fill_document,
        'form_data': form_document
    }
    return response_ok(data=result_data)


@router.post('/delete', summary='删除填报记录')
async def fill_delete(
    background_tasks: BackgroundTasks,
    tempcode: str = Body(description='模板唯一编码', pattern=r'^T[0-9]{12}'),
    fill_id: str = Body(description='模板填报唯一ID', pattern=r'^[0-9a-fA-F]{24}$'),
    db: AsyncSession = Depends(get_db),
    mongo: MongoClient = Depends(get_mongo),
    client_info: dict = Depends(get_client_info),
    current_user: User = Security(get_current_active_user, scopes=['user'])
):
    query_filter = [Template.status==0, Template.tempcode==tempcode]
    if current_user.role != "admin":
        query_filter.append(Template.creator==current_user.id)
    obj: Template = await db.scalar(select(Template).where(*query_filter))
    if obj is None:
        return response_err(ErrCode.TEMPLATE_NOT_FOUND)
    if obj.published != True:
        return response_err(ErrCode.TEMPLATE_UNPUBLISHED)

    mongodb = mongo.smartform
    collection = mongodb.get_collection(obj.tempcode)
    _doc = await collection.find_one({'_id': ObjectId(fill_id), 'isDelete': 0})
    if _doc is None:
        return response_err(ErrCode.TEMPLATE_FILL_NOT_FOUND)
    result = await collection.update_one({"_id": ObjectId(fill_id)}, {'$set':{'isDelete': 1}})
    background_tasks.add_task(
        log_operation_task,
        uid=current_user.id,
        uname=current_user.name,
        ip_addr=client_info['ip_addr'],
        ip_position=client_info['ip_position'],
        module='template/fill',
        type_op='delete',
        detail="tempcode:{},fillCode:{}".format(tempcode, fill_id)
    )
    return response_ok(data=result.modified_count)
