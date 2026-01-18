
from typing import Optional, Literal, List
from pydantic import BaseModel, Field, Base64Str


class Token(BaseModel):
    """ token """
    access_token: str
    refresh_token: str
    token_type: str
    data: dict
    errcode: int

class RefreshToken(BaseModel):
    refresh_token: str = Field(description='刷新token')

class AppKey(BaseModel):
    appkey: Base64Str = Field(description='APPKEY')


class TokenData(BaseModel):
    """token data"""
    username: Optional[str] = None


class UserInsertSchema(BaseModel):
    """user"""
    name: str = Field(description='姓名或昵称')
    username: str = Field(description='用户名', min_length=6, max_length=12, pattern=r'[a-zA-Z0-9]{6,12}')
    password: str = Field(description='密码', min_length=6, max_length=12, pattern=r'[a-zA-Z0-9]{8,16}')
    mobile: Optional[str] = Field(default=None, description='手机号', pattern=r'^1[35678]\d{9}$')
    role: str = Field(default='user', description='用户角色', pattern=r'user')


class UserModifySchema(BaseModel):
    """user"""
    uid: int = Field(description='用户ID', ge=1)
    name: Optional[str] = Field(default=None, description='姓名或昵称')
    is_active: Optional[bool] = Field(default=None, description='是否激活')


class UserDeleteSchema(BaseModel):
    """删除用户"""
    uid: List[int] = Field(description='用户ID')
