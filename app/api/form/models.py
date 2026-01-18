from sqlalchemy import Column, String, BigInteger, Boolean
from app.api.models import Base



class Template(Base):
    """模板表"""
    __tablename__ = 't_template'
    id = Column(BigInteger, primary_key=True)
    tempcode = Column(String(16), unique=True, index=True)
    name = Column(String(64))
    description = Column(String(512))
    published = Column(Boolean, default=False)
    creator = Column(BigInteger, index=True)
    creator_name = Column(String(32), doc='创建人名称')
    remark = Column(String(512))


class TemplateVersion(Base):
    __tablename__ = 't_template_version'
    id = Column(BigInteger, primary_key=True)
    tempcode = Column(String(16), index=True)
    object_id = Column(String(32), index=True)
    action_log = Column(String(256))
    actived = Column(Boolean, default=False, doc="当前是否激活")
    fillable = Column(Boolean, default=False, doc="是否填报过数据")
    operator = Column(BigInteger)
    operator_name = Column(String(64))
    details = Column(String(512))
    extension = Column(String(512), doc="补充字段")


class TemplateVisit(Base):
    """模板浏览记录"""
    __tablename__ = 't_template_visit'
    id = Column(BigInteger, primary_key=True)
    tempcode = Column(String(16), index=True)
    visitor = Column(BigInteger, index=True)
    visitor_name = Column(String(32))
    ip_addr = Column(String(128), doc='IP地址')
    ip_position = Column(String(128), doc='IP位置')
    client_brower = Column(String(128), doc='浏览器')
    client_type = Column(String(128))
    remark = Column(String(256))