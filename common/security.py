from typing import Optional, Union, Any
from datetime import datetime, timedelta

import jwt
from jwt import PyJWTError
from pwdlib import PasswordHash
from app.settings import settings


password_hash = PasswordHash.recommended()


def set_password(password: str):
    """加密明文密码"""
    return password_hash.hash(password)


def verify_password(password: str, password_hash_value: str):
    """解密"""
    return password_hash.verify(password, password_hash_value)


def create_access_token(data: dict, expires_delta: Optional[timedelta] = None):
    """生成token"""
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=settings.ACCESS_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(
        to_encode, settings.JWT_SECRET_KEY, algorithm=settings.ALGORITHM)
    return encoded_jwt


def create_refresh_token(data: dict, expires_delta: Optional[timedelta] = None) -> str:
    to_encode = data.copy()
    if expires_delta:
        expire = datetime.utcnow() + expires_delta
    else:
        expire = datetime.utcnow() + timedelta(minutes=settings.REFRESH_TOKEN_EXPIRE_MINUTES)
    to_encode.update({"exp": expire})
    encoded_jwt = jwt.encode(to_encode, settings.JWT_REFRESH_SECRET_KEY, algorithm=settings.ALGORITHM)
    return encoded_jwt


def decrypt_access_token(token: str)-> Union[str, Any]:
    """ 解密token """
    if not token:
        raise PyJWTError
    payload = jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.ALGORITHM])
    if not payload:
        raise PyJWTError
    username = payload.get("sub")
    uid = payload.get("id")
    if username is None or uid is None:
        raise PyJWTError
    return username, uid

def decrypt_refresh_token(token: str)-> Union[str, Any]:
    """ 解密token """
    if not token:
        raise PyJWTError
    payload = jwt.decode(token, settings.JWT_REFRESH_SECRET_KEY, algorithms=[settings.ALGORITHM])
    if not payload:
        raise PyJWTError
    username = payload.get("sub")
    uid = payload.get("id")
    if username is None or uid is None:
        raise PyJWTError
    return username, uid


if __name__ == '__main__':
    print(verify_password('hoou1993', '$2b$12$tw/fMjiLHEVMROj2y9tjVOeDL3O6alHPznyX13sp79cfXDhWkKEaS'))
