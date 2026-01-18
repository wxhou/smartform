from sqlalchemy import Column, String, BigInteger, Text, DateTime, Integer, Float, Boolean, SmallInteger
from sqlalchemy.dialects.mysql import JSON
from app.api.models import Base


class FormData(Base):
    """表单数据表"""
    __tablename__ = 't_form_data'
    id = Column(BigInteger, primary_key=True)
    tempcode = Column(String(16), index=True, doc='模板编码')
    data = Column(JSON, doc='表单数据JSON')
    submitter = Column(BigInteger, index=True, doc='提交人ID')
    submitter_name = Column(String(64), doc='提交人姓名')
    ip_addr = Column(String(128), doc='提交IP地址')
    user_agent = Column(String(512), doc='用户代理')
    submit_time = Column(DateTime, index=True, doc='提交时间')
    is_valid = Column(Boolean, default=True, doc='数据是否有效')
    remark = Column(String(512), doc='备注')


class UserBehavior(Base):
    """用户行为表"""
    __tablename__ = 't_user_behavior'
    id = Column(BigInteger, primary_key=True)
    user_id = Column(BigInteger, index=True, doc='用户ID')
    username = Column(String(64), doc='用户名')
    tempcode = Column(String(16), index=True, doc='模板编码')
    behavior_type = Column(String(32), index=True, doc='行为类型：view,submit,edit')
    ip_addr = Column(String(128), doc='IP地址')
    user_agent = Column(String(512), doc='用户代理')
    session_id = Column(String(128), doc='会话ID')
    duration = Column(Integer, doc='停留时长（秒）')
    referer = Column(String(512), doc='来源页面')
    created_at = Column(DateTime, index=True, doc='行为发生时间')


class DataAnalysis(Base):
    """数据分析统计表"""
    __tablename__ = 't_data_analysis'
    id = Column(BigInteger, primary_key=True)
    tempcode = Column(String(16), index=True, doc='模板编码')
    date = Column(DateTime, index=True, doc='统计日期')
    metric_type = Column(String(32), index=True, doc='指标类型')
    metric_value = Column(Float, doc='指标值')
    dimension = Column(String(64), doc='统计维度')
    dimension_value = Column(String(128), doc='维度值')
    additional_data = Column(JSON, doc='附加数据')
    created_at = Column(DateTime, doc='创建时间')
    updated_at = Column(DateTime, doc='更新时间')


class ExportTask(Base):
    """数据导出任务表"""
    __tablename__ = 't_export_task'
    id = Column(BigInteger, primary_key=True)
    task_id = Column(String(64), unique=True, index=True, doc='任务ID')
    tempcode = Column(String(16), index=True, doc='模板编码')
    export_type = Column(String(32), index=True, doc='导出类型：excel,csv,pdf')
    task_status = Column(String(32), index=True, doc='任务状态：pending,processing,completed,failed')
    file_path = Column(String(512), doc='文件路径')
    file_size = Column(BigInteger, doc='文件大小（字节）')
    user_id = Column(BigInteger, index=True, doc='发起用户ID')
    params = Column(JSON, doc='导出参数')
    error_message = Column(String(1024), doc='错误信息')
    created_at = Column(DateTime, doc='创建时间')
    completed_at = Column(DateTime, doc='完成时间')