import json
from base64 import b64encode
from sqlalchemy import Column, String, BigInteger, Boolean, Text
from app.api.models import Base



class User(Base):
    """用户表"""
    __tablename__ = 't_user'
    id = Column(BigInteger, primary_key=True)
    name = Column(String(64))
    username = Column(String(32), unique=True, index=True)
    password_hash = Column(String(128))
    mobile = Column(String(16))
    appkey = Column(String(64), unique=True, index=True)
    appsecret = Column(String(128))
    avatar = Column(String(256), doc='头像')
    is_active = Column(Boolean, default=False)
    token = Column(String(128), index=True)
    role = Column(String(64))

    def __str__(self) -> str:
        return "{}({})".format(self.username, self.id)

    def to_dict(self, include=None, exclude=None):
        if self.appkey:
            self.appkey = b64encode(self.appkey.encode("utf-8")).decode()
        if exclude is None:
            exclude = {'status', 'password_hash', 'token', 'appsecret'}
        return super().to_dict(include=include, exclude=exclude)


class UserTemplate(Base):
    """用户模板配置"""
    __tablename__ = 't_user_template'
    id = Column(BigInteger, primary_key=True)
    uid = Column(BigInteger)
    content = Column(Text)
    creator = Column(BigInteger, index=True)
    creator_name = Column(String(32), doc='创建人名称')

    def to_dict(self):
        res = super().to_dict()
        res['content'] = json.loads(self.content)
        return res