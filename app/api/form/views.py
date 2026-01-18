import secrets
from typing import List, Optional
from sqlalchemy import insert, select, update, func, or_
from fastapi import APIRouter, Depends, Query, Body, Security, Request, BackgroundTasks
from bson.objectid import ObjectId

from common.response import ErrCode, response_ok, response_err
from common.pagation import PageNumberPagination
from common.times import current_date
from app.extensions import get_db, AsyncSession
from app.extensions import get_redis, aioredis
from app.extensions import get_mongo, MongoClient
from app.utils.logger import logger
from app.utils.images import make_qr_code
from app.api.helper import get_client_info
from app.api.user.models import User
from app.api.user.auth import get_current_active_user
from app.api.system.tasks import log_operation_task
from .schemas import TemplateInsert, TemplateModify, TemplatePublishSchema, TemplateDeleteSchema
from .models import Template, TemplateVersion, TemplateVisit
from .tasks import template_visit_task


router = APIRouter()


@router.post('/insert', summary='新建模板', description="User权限")
async def template_insert(
    background_tasks: BackgroundTasks,
    args: TemplateInsert,
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
    client_info: dict = Depends(get_client_info),
    current_user: User = Security(get_current_active_user, scopes=['user'])
):
    """新建模板"""
    obj = Template(
        name=args.name,
        description=args.description,
        remark=args.remark,
        creator=current_user.id,
        creator_name=current_user.name
    )
    db.add(obj)
    await db.flush()
    _count = await db.scalar(select(func.count()).where(func.datediff(Template.create_time, func.now())==0))
    obj.tempcode = 'T' + current_date() + "%.4d"%_count
    await db.commit()
    # ADD log op
    background_tasks.add_task(
        log_operation_task,
        uid=current_user.id,
        uname=current_user.name,
        ip_addr=client_info['ip_addr'],
        ip_position=client_info['ip_position'],
        module='template',
        type_op='insert',
        detail=str(args.model_dump())
    )
    return response_ok(data=obj.to_dict(include=['id', 'name', 'tempcode']))


@router.post('/modify', summary='更新模板', description='User权限')
async def template_modify(
    background_tasks: BackgroundTasks,
    args: TemplateModify,
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
    client_info: dict = Depends(get_client_info),
    current_user: User = Security(get_current_active_user, scopes=['user'])
):
    """修改模板信息"""
    query_filter = [Template.status==0, Template.tempcode==args.tempcode]
    if current_user.role != "admin":
        query_filter.append(Template.creator==current_user.id)
    obj: Template = await db.scalar(select(Template).where(*query_filter))
    if obj is None:
        return response_err(ErrCode.TEMPLATE_NOT_FOUND)
    # update
    for k, v in args.model_dump(exclude={'tempcode'}, exclude_none=True).items():
        setattr(obj, k, v)
    await db.commit()
    # ADD log op
    background_tasks.add_task(
        log_operation_task,
        uid=current_user.id,
        uname=current_user.name,
        ip_addr=client_info['ip_addr'],
        ip_position=client_info['ip_position'],
        module='template',
        type_op='modify',
        detail=str(args.model_dump())
    )
    return response_ok(data=obj.to_dict())


@router.get('/list', summary='模板列表', description='User权限')
async def template_list(
    name: int = Query(default=None, description='模板名称'),
    tempcode: str = Query(default=None, description='模板唯一编码', pattern=r'^T[0-9]{12}'),
    paginate: PageNumberPagination = Depends(),
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
    current_user: User = Security(get_current_active_user, scopes=['user'])
):
    """模板列表"""
    query_filter = [Template.status == 0]
    if name:
        query_filter.append(Template.name.icontains(name))
    if tempcode:
        query_filter.append(Template.tempcode.icontains(tempcode))
    if current_user.role != 'admin':
        query_filter.append(Template.creator == current_user.id)
    result = await paginate(Template, query_filter)
    return response_ok(**result)


@router.post('/publish', summary='模板发布', description='User权限')
async def template_publish(
    background_tasks: BackgroundTasks,
    args: TemplatePublishSchema,
    db: AsyncSession = Depends(get_db),
    client_info: dict = Depends(get_client_info),
    current_user: User = Security(get_current_active_user, scopes=['user'])
):
    query_filter = [Template.status==0, Template.tempcode==args.tempcode]
    if current_user.role != "admin":
        query_filter.append(Template.creator==current_user.id)
    obj: Template = await db.scalar(select(Template).where(*query_filter))
    if obj is None:
        return response_err(ErrCode.TEMPLATE_NOT_FOUND)
    if obj.published == True:
        return response_err(ErrCode.TEMPLATE_PUBLISHED)
    ver_obj = await db.scalar(select(TemplateVersion).where(
        TemplateVersion.tempcode==args.tempcode,
        TemplateVersion.actived==True,
        TemplateVersion.status==0))
    if ver_obj is None:
        return response_err(ErrCode.TEMPLATE_NOT_ACTIVE)

    obj.published = True
    await db.commit()
    # ADD log op
    background_tasks.add_task(
        log_operation_task,
        uid=current_user.id,
        uname=current_user.name,
        ip_addr=client_info['ip_addr'],
        ip_position=client_info['ip_position'],
        module='template',
        type_op='publish',
        detail=obj.tempcode
    )
    return response_ok()


@router.post('/fill', summary='模板填报', description='User权限')
async def template_fill(
    background_tasks: BackgroundTasks,
    content: dict = Body(description='填报内容'),
    tempcode: str = Body(description='模板唯一编码', pattern=r'^T[0-9]{12}'),
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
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

    ver_obj = await db.scalar(select(TemplateVersion).where(
        TemplateVersion.tempcode==obj.tempcode,
        TemplateVersion.actived==True,
        TemplateVersion.status==0))
    if ver_obj is None:
        return response_err(ErrCode.TEMPLATE_NOT_CONTENT)
    logger.debug("{0}({1})-{2}".format(current_user.username, current_user.id, ver_obj.object_id))
    mongodb = mongo.smartform
    collection = mongodb[obj.tempcode]
    if '_id' in content:
        fill_doc = await collection.find_one({'_id': ObjectId(content['_id'])})
        if fill_doc is not None:
            return response_err(ErrCode.TEMPLATE_FILL_IS_EXIST)
    content['isDelete'] = 0
    content['fill_uid'] = current_user.id
    content['fill_uids'] = [current_user.id]
    content['fill_uname'] = current_user.name
    content["t_version_id"] = ver_obj.object_id
    content['create_time'] = current_date("%Y-%m-%d %H:%M:%S")
    content['update_time'] = current_date("%Y-%m-%d %H:%M:%S")
    res_doc = await collection.insert_one(content)
    doc_inserted_id = str(res_doc.inserted_id)
    # ADD log op
    background_tasks.add_task(
        log_operation_task,
        uid=current_user.id,
        uname=current_user.name,
        ip_addr=client_info['ip_addr'],
        ip_position=client_info['ip_position'],
        module='template',
        type_op='fill',
        detail="tempcode:{} fillCode:{}".format(tempcode, doc_inserted_id)
    )
    return response_ok(data={'tempcode': obj.tempcode,
                             'fill_id': doc_inserted_id})


@router.get('/info', summary='模板详情', description='User权限')
async def template_info(
    background_tasks: BackgroundTasks,
    tempcode: str = Query(description='模板唯一编码', pattern=r'^T[0-9]{12}'),
    object_id: str = Query(default=None, description='版本编号', pattern=r'^[0-9a-fA-F]{24}$'),
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
    mongo: MongoClient = Depends(get_mongo),
    client_info: dict = Depends(get_client_info),
    current_user: User = Security(get_current_active_user, scopes=['user'])
):
    """模板详情"""
    query_filter = [Template.status==0, Template.tempcode==tempcode]
    if current_user.role != "admin":
        query_filter.append(Template.creator==current_user.id)
    obj: Template = await db.scalar(select(Template).where(*query_filter))
    if obj is None:
        return response_err(ErrCode.TEMPLATE_NOT_FOUND)
    # if obj.published != True:
        # return response_err(ErrCode.TEMPLATE_UNPUBLISHED)
    result = obj.to_dict()
    result['content'] = None
    # 加入content内容
    ver_object_id = await db.scalar(select(TemplateVersion.object_id).where(
        TemplateVersion.tempcode==obj.tempcode,
        TemplateVersion.actived==True,
        TemplateVersion.status==0))
    if ver_object_id is None:
        ver_object_id = (await db.scalars(select(TemplateVersion.object_id).where(
            TemplateVersion.tempcode==obj.tempcode,
            TemplateVersion.status==0).order_by(TemplateVersion.id.desc()))).first()
    logger.debug("{0}({1})-{2}".format(current_user.username, current_user.id, ver_object_id))

    _object_id = object_id if object_id else ver_object_id
    if _object_id:
        mongodb = mongo.smartform
        _document = await mongodb.t_template.find_one({'_id': ObjectId(_object_id)}, {'_id': False})
        result['content'] = _document
    # ADD visit
    background_tasks.add_task(
        template_visit_task,
        tempcode=obj.tempcode,
        visitor=current_user.id,
        visitor_name=current_user.name,
        **client_info,
        remark='内部浏览'
    )
    return response_ok(data=result)


@router.post('/delete', summary='模板删除', description='User权限')
async def template_delete(
    background_tasks: BackgroundTasks,
    args: TemplateDeleteSchema,
    db: AsyncSession = Depends(get_db),
    client_info: dict = Depends(get_client_info),
    current_user: User = Security(get_current_active_user, scopes=['user'])
):
    """模板详情"""
    query_filter = [Template.status==0, Template.tempcode.in_(args.tempcode)]
    if current_user.role != 'admin':
        query_filter.append(Template.creator==current_user.id)
    await db.execute(update(Template).where(*query_filter).values(status=-1))
    await db.commit()
    # ADD log op
    background_tasks.add_task(
        log_operation_task,
        uid=current_user.id,
        uname=current_user.name,
        ip_addr=client_info['ip_addr'],
        ip_position=client_info['ip_position'],
        module='template',
        type_op='delete',
        detail=str(args.tempcode)
    )
    return response_ok()


@router.post('/release', summary='模板新版本', description='User权限')
async def template_release(
    background_tasks: BackgroundTasks,
    content: dict = Body(description='表单编辑内容'),
    tempcode: str = Body(description='模板唯一编码', pattern=r'^T[0-9]{12}'),
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
    mongo: MongoClient = Depends(get_mongo),
    client_info: dict = Depends(get_client_info),
    current_user: User = Security(get_current_active_user, scopes=['user'])
):
    """创建新版本"""
    query_filter = [Template.status==0, Template.tempcode==tempcode]
    if current_user.role != "admin":
        query_filter.append(Template.creator==current_user.id)
    obj: Template = await db.scalar(select(Template).where(*query_filter))
    if obj is None:
        return response_err(ErrCode.TEMPLATE_NOT_FOUND)
    ver_obj = (await db.scalars(select(TemplateVersion).where(TemplateVersion.tempcode==obj.tempcode,
                                                  TemplateVersion.status==0).order_by(TemplateVersion.id.desc()))).first()
    mongodb = mongo.smartform
    if ver_obj is None or ver_obj.actived == True:
        _count = await db.scalar(select(func.count()).where(TemplateVersion.tempcode==obj.tempcode))
        ver_obj = TemplateVersion(
            tempcode=obj.tempcode,
            action_log="V%d" % (int(_count) + 1),
            actived=False,
            operator=current_user.id,
            operator_name=current_user.name
        )
        db.add(ver_obj)
        await db.flush()
    old_document = await mongodb.t_template.find_one({'_id': ObjectId(ver_obj.object_id)})
    if old_document is not None:
        replace_ret = await mongodb.t_template.replace_one({'_id': old_document["_id"]}, content)
        logger.info("{0}({1})-document_modified_count:{2}".format(current_user.username, current_user.id, replace_ret.modified_count))
    else:
        insert_obj = await mongodb.t_template.insert_one(content)
        ver_obj.object_id = str(insert_obj.inserted_id)
    ver_obj.operator=current_user.id
    await db.commit()
    # ADD log op
    background_tasks.add_task(
        log_operation_task,
        uid=current_user.id,
        uname=current_user.name,
        ip_addr=client_info['ip_addr'],
        ip_position=client_info['ip_position'],
        module='template',
        type_op='release',
        detail="tempcode:{} object_id:{}".format(tempcode, ver_obj.object_id)
    )
    return response_ok(data={'tempcdoe': tempcode, 'object_id': ver_obj.object_id})


@router.post('/active', summary='激活|回滚版本', description='User权限')
async def template_active(
    background_tasks: BackgroundTasks,
    tempcode: str = Body(description='模板唯一编码', pattern=r'^T[0-9]{12}'),
    object_id: str = Body(description='版本编号', pattern=r'^[0-9a-fA-F]{24}$'),
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
    mongo: MongoClient = Depends(get_mongo),
    client_info: dict = Depends(get_client_info),
    current_user: User = Security(get_current_active_user, scopes=['user'])
):
    """发布新版本"""
    query_filter = [Template.status==0, Template.tempcode==tempcode]
    if current_user.role != "admin":
        query_filter.append(Template.creator==current_user.id)
    obj: Template = await db.scalar(select(Template).where(*query_filter))
    if obj is None:
        return response_err(ErrCode.TEMPLATE_NOT_FOUND)
    # if obj.published != True:
    #     return response_err(ErrCode.TEMPLATE_UNPUBLISHED)
    ver_objs: List[TemplateVersion] = (await db.scalars(select(TemplateVersion).where(
        TemplateVersion.tempcode==tempcode, TemplateVersion.status==0))).all()
    if not ver_objs:
        return response_err(ErrCode.TEMPLATE_NOT_CONTENT)
    ver_obj = await db.scalar(select(TemplateVersion).where(
        TemplateVersion.tempcode==tempcode,
        TemplateVersion.object_id==object_id,
        TemplateVersion.status==0))
    if ver_obj is None:
        return response_err(ErrCode.TEMPLATE_NOT_CONTENT)

    # UPADTE
    await db.execute(update(TemplateVersion).where(
        TemplateVersion.tempcode==tempcode,
        TemplateVersion.object_id==object_id,
        TemplateVersion.status==0
    ).values(actived=True, operator=current_user.id, operator_name=current_user.name))
    await db.flush()
    # delete
    await db.execute(update(TemplateVersion).where(
        TemplateVersion.tempcode==tempcode,
        TemplateVersion.object_id!=object_id,
        TemplateVersion.status==0).values(actived=False))
    await db.commit()
    # ADD log op
    background_tasks.add_task(
        log_operation_task,
        uid=current_user.id,
        uname=current_user.name,
        ip_addr=client_info['ip_addr'],
        ip_position=client_info['ip_position'],
        module='template',
        type_op='active',
        detail="tempcode:{} object_id:{}".format(tempcode, ver_obj.object_id)
    )
    return response_ok()



@router.get('/history', summary='模板历史版本', description='User权限')
async def template_history(
    tempcode: str = Query(description='模板唯一编码', pattern=r'^T[0-9]{12}'),
    paginate: PageNumberPagination = Depends(),
    current_user: User = Security(get_current_active_user, scopes=['user'])
):
    """模板历史版本"""
    query_filter = [Template.status==0, Template.tempcode==tempcode]
    if current_user.role != "admin":
        query_filter.append(Template.creator==current_user.id)
    obj: Template = await paginate.db.scalar(select(Template).where(*query_filter))
    if obj is None:
        return response_err(ErrCode.TEMPLATE_NOT_FOUND)
    pagination = await paginate(TemplateVersion, query_filter=[TemplateVersion.tempcode==obj.tempcode, TemplateVersion.status==0],
             order_by=TemplateVersion.id.desc())
    return response_ok(**pagination)


@router.get('/visit', summary='模板浏览记录', description='User权限')
async def template_visit(
    tempcode: str = Query(description='模板唯一编码', pattern=r'^T[0-9]{12}'),
    paginate: PageNumberPagination = Depends(),
    current_user: User = Security(get_current_active_user, scopes=['user'])
):
    """分享模板"""
    query_filter = [Template.status==0, Template.tempcode==tempcode]
    if current_user.role != "admin":
        query_filter.append(Template.creator==current_user.id)
    obj: Template = await paginate.db.scalar(select(Template).where(*query_filter))
    if obj is None:
        return response_err(ErrCode.TEMPLATE_NOT_FOUND)
    result = await paginate(TemplateVisit, query_filter=[TemplateVisit.tempcode==obj.tempcode,
                                    TemplateVisit.status==0])
    return response_ok(**result)


@router.get('/share', summary='分享模板', description='User权限')
async def template_share(
    background_tasks: BackgroundTasks,
    request: Request,
    tempcode: str = Query(description='模板唯一编码', pattern=r'^T[0-9]{12}'),
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
    client_info: dict = Depends(get_client_info),
    current_user: User = Security(get_current_active_user, scopes=['user'])
):
    """分享模板"""
    query_filter = [Template.status==0, Template.tempcode==tempcode]
    if current_user.role != "admin":
        query_filter.append(Template.creator==current_user.id)
    obj: Template = await db.scalar(select(Template).where(*query_filter))
    if obj is None:
        return response_err(ErrCode.TEMPLATE_NOT_FOUND)
    if obj.published != True:
        return response_err(ErrCode.TEMPLATE_UNPUBLISHED)
    _key_name = secrets.token_urlsafe()
    await redis.set("share_token_" + _key_name, tempcode, ex=3*24*60*60)
    background_tasks.add_task(
        log_operation_task,
        uid=current_user.id,
        uname=current_user.name,
        ip_addr=client_info['ip_addr'],
        ip_position=client_info['ip_position'],
        module='template',
        type_op='share',
        detail="tempcode:{} share_id:{}".format(tempcode, _key_name)
    )
    share_url = str(request.base_url) + 'smartform_share' + f'?tmpcode={_key_name}'
    return response_ok(data={
        'link': share_url + '&type=pc',
        'qr_code': make_qr_code(share_url + '&type=app')
    })


@router.get('/view', summary='浏览模板', description='此接口用于分享链接的查看')
async def template_view(
    background_tasks: BackgroundTasks,
    tmpcode: str = Query(description='分享代码', max_length=50),
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
    mongo: MongoClient = Depends(get_mongo),
    client_info: dict = Depends(get_client_info),
):
    """分享模板"""
    tempcode = await redis.get("share_token_" + tmpcode)
    if tempcode is None:
        return response_err(ErrCode.SHARE_HAS_EXPIRED)
    query_filter = [Template.status==0, Template.tempcode==tempcode]
    obj: Template = await db.scalar(select(Template).where(*query_filter))
    if obj is None:
        return response_err(ErrCode.TEMPLATE_NOT_FOUND)
    if obj.published != True:
        return response_err(ErrCode.TEMPLATE_UNPUBLISHED)
    result = obj.to_dict()
    # 加入content内容
    _object_id = await db.scalar(select(TemplateVersion.object_id).where(TemplateVersion.tempcode==obj.tempcode,
                                                            TemplateVersion.actived==True,
                                                            TemplateVersion.status==0))
    if _object_id:
        mongodb = mongo.smartform
        _document = await mongodb.t_template.find_one({'_id': ObjectId(_object_id)}, {'_id': False})
        result['content'] = _document
    # ADD visit
    background_tasks.add_task(
        template_visit_task,
        tempcode=obj.tempcode,
        visitor=0,
        visitor_name='guest',
        **client_info,
        remark='分享链接'
    )
    return response_ok(data=result)