import os, uuid
from sqlalchemy import select
from fastapi import APIRouter, Depends, BackgroundTasks, UploadFile, File, Form, Request, Query
from common.response import response_ok, response_err, ErrCode
from common.times import current_date
from app.extensions import get_db, AsyncSession
from app.extensions import get_redis, aioredis, redis_client
from app.settings import settings
from app.utils.logger import logger
from app.utils.images import get_captcha_str, get_captcha_image
from app.api.helper import get_client_info
from app.api.user.auth import get_current_active_user
from app.api.user.models import User
from .models import UploadModel
from .tasks import upload_file_task


router = APIRouter()



@router.post('/upload/file', summary='上传文件', description='GUEST')
async def upload_file(
    background_tasks: BackgroundTasks,
    file: UploadFile = File(description='文件'),
    md5: str = Form(description='文件MD5值'),
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
    current_user: User = Depends(get_current_active_user)
):
    """上传文件"""
    obj = await db.scalar(select(UploadModel).where(UploadModel.uniqueId==md5, UploadModel.status==0))
    if obj is not None:
        return response_ok(data=obj.to_dict(exclude={'status', 'uid', 'uniqueId'}))
    ext = os.path.splitext(file.filename)[1]
    if ext not in settings.ALLOWED_EXTENSIONS:
        return response_err(ErrCode.FILE_TYPE_ERROR)
    root_path = os.path.join(settings.UPLOAD_MEDIA_FOLDER, current_date(fmt="%Y/%m"))
    new_fname = "{}{}".format(uuid.uuid4(), ext)
    if not os.path.exists(root_path):
        os.makedirs(root_path)
    save_file = os.path.join(root_path, new_fname)
    background_tasks.add_task(upload_file_task, file, save_file)
    obj = UploadModel(fileUrl='/upload' + save_file.split(settings.UPLOAD_MEDIA_FOLDER)[1],
                      uniqueId=md5,
                      filename=file.filename,
                      content_type=file.content_type,
                      uid=current_user.id)
    db.add(obj)
    await db.commit()
    return response_ok(data=obj.to_dict(exclude={'status', 'uid', 'uniqueId'}))



@router.get('/captcha', summary='获取验证码')
def get_captcha(
    length: int = Query(default=4, description='验证码长度', ge=2, le=10)
):
    """获取验证码"""
    rand_str = get_captcha_str(length)
    redis_client.set(f"smartform_login_captcha_{rand_str}", 1, ex=2*60)
    img_str = get_captcha_image(rand_str)
    return response_ok(data=img_str)