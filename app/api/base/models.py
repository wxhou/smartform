from sqlalchemy import Column, String, BigInteger
from app.api.models import Base



class UploadModel(Base):
    """文件上传"""
    __tablename__ = 't_base_upload'
    id = Column(BigInteger, primary_key=True)
    uid = Column(BigInteger) # 用户ID
    uniqueId = Column(String(128), unique=True)
    filename = Column(String(128)) # 图片名称
    fileUrl = Column(String(256)) # 图片地址
    content_type = Column(String(128))

    def to_dict(self, *args, **kwargs):
        ret = super(UploadModel, self).to_dict(*args, **kwargs)
        ret['fileUrl'] = ret['fileUrl'].replace('\\', '/')
        return ret