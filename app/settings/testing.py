import os
import logging
from typing import List, Optional, Dict, Set, ClassVar, Any
from pydantic_settings import BaseSettings


class TestingSettings(BaseSettings):
    """"测试配置"""
    PROJECT_NAME: ClassVar = 'smartform'
    BASEDIR: str = os.path.abspath(os.path.dirname(os.path.dirname(os.path.dirname(__file__))))
    DEBUG: bool = True
    SECRET_KEY: Optional[str] = os.getenv('SECRET_KEY')
    GLOBAL_ENCODING: str = 'utf-8'
    CORS_ORIGINS: List[str] = ['*']
    PER_PAGE_NUMBER: int = 15
    PROFILING_ENABLED: bool=True

    SQLALCHEMY_DATABASE: ClassVar = os.getenv("SQLALCHEMY_DATABASE")

    # MySQL(异步)
    SQLALCHEMY_DATABASE_ASYNC_URL: str = f"mysql+asyncmy://{SQLALCHEMY_DATABASE}?charset=utf8"
    # MySQL(同步)
    SQLALCHEMY_DATABASE_SYNC_URL: str = f"mysql+pymysql://{SQLALCHEMY_DATABASE}?charset=utf8"
    SQLALCHEMY_POOL_RECYCLE: int = 60 * 30
    SQLALCHEMY_POOL_PRE_PING: bool = True
    SQLALCHEMY_POOL_SIZE: int = 20
    SQLALCHEMY_ECHO: bool = True

    MONGO_URL: Optional[str] = os.getenv('MONGO_URL')

    # Redis
    REDIS_URL: Optional[str] = os.getenv('REDIS_URL')



    # JWT
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 60 * 8
    REFRESH_TOKEN_EXPIRE_MINUTES: int = 60 * 24 * 7
    ALGORITHM: str = "HS256"
    JWT_SECRET_KEY: Optional[str] = os.getenv('JWT_SECRET_KEY')
    JWT_REFRESH_SECRET_KEY: Optional[str] = os.getenv('JWT_REFRESH_SECRET_KEY')
    JWT_TOKEN_TYPE: str = os.getenv('JWT_TOKEN_TYPE', 'Bearer')

    LOGGER_LEVEL: int = logging.DEBUG
    LOGGER_SERVER_FILE: str = './logs/server.log'
    LOGGER_ERROR_FILE: str = './logs/error.log'
    WEBSOCKET_LOGGER_FILE: str = './logs/websocket.log'
    PAY_LOGGER_FILE: str = './logs/weblog_pay.log'

    # upload
    UPLOAD_MEDIA_FOLDER: ClassVar = os.path.join(BASEDIR, 'upload')
    MAX_CONTENT_LENGTH: int = 50 * 1024 * 1024
    ALLOWED_IMAGE_EXTENSIONS: Set[str] = {'.jpg', '.jpeg', '.png', '.gif', '.bmp'}
    ALLOWED_AUDIO_EXTENSIONS: Set[str] = {'.wav', 'mp3', 'aac', 'ogg', 'oga', 'flac'}
    ALLOWED_VIDEO_EXTENSIONS: Set[str] = {'.mp4', '.avi'}
    ALLOWED_ZIP_EXTENSIONS: Set[str] = {'.gz', '.bz2', '.zip', '.tar', '.tgz', '.7z'}
    ALLOWED_DOC_EXTENSIONS: Set[str] = {'.doc', '.docx', '.xls', '.xlsx', '.pdf'}
    ALLOWED_TXT_EXTENSIONS: Set[str] = {'.txt', '.csv', '.ini', '.json', '.xml', '.yaml', '.yml'}
    ALLOWED_EXTENSIONS: Set[str] = ALLOWED_IMAGE_EXTENSIONS | ALLOWED_AUDIO_EXTENSIONS | ALLOWED_VIDEO_EXTENSIONS | \
                        ALLOWED_ZIP_EXTENSIONS | ALLOWED_DOC_EXTENSIONS | ALLOWED_TXT_EXTENSIONS

    # swagger
    SERVERS: Optional[List] = [{"url": f"https://tx.smartform.com/{PROJECT_NAME}"}]
    SWAGGER_LOGIN: str = f"/{PROJECT_NAME}/login"
    SWAGGER_DOCS_URL: str = f'/{PROJECT_NAME}/docs'
    SWAGGER_REDOC_URL: str = f'/{PROJECT_NAME}/redocs'
    OPENAPI_URL: str = f"/{PROJECT_NAME}/openapi.json"
    SWAGGER_SUMMARY: str = '云景表单编辑器'
    SWAGGER_DESCRIPTION: str = f'{PROJECT_NAME}-测试环境API'
    # https://github.com/tiangolo/fastapi/issues/2633
    SWAGGER_SCHEMAS: Dict[str, int] = {"defaultModelsExpandDepth": -1}
    SWAGGER_UI_PARAMETERS: str = f'/{PROJECT_NAME}/docs/oauth2-redirect'

    # avatars
    AVATARS_IDENTICON_ROWS: int = 7
    AVATARS_IDENTICON_COLS: int = 7
    AVATARS_IDENTICON_BG: Optional[tuple] = None
    AVATARS_SAVE_PATH: str = os.path.join(UPLOAD_MEDIA_FOLDER, 'avatar')