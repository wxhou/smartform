import os
from sqlalchemy import insert, select
from common.identicon import Identicon
from app.extensions import session
from app.api.system.models import LogLogin
from .models import User


def log_login_task(**kwargs):
    """后台写入操作日志"""
    with session() as db:
        db.execute(insert(LogLogin).values(
        **kwargs
        ))
        db.commit()


def generate_user_avatar_task(uid):
    with session() as db:
        user_obj = db.scalar(select(User).where(User.id==uid, User.status==0))
        _identicon = Identicon()
        _file_path = _identicon.generate(user_obj.appkey, 100)
        user_obj.avatar = "/upload/avatar/" + os.path.basename(_file_path)
        db.commit()
