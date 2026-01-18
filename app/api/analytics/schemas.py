from pydantic import BaseModel, Field
from typing import Optional, Dict, Any, List
from datetime import datetime
from enum import Enum


class BehaviorType(str, Enum):
    """用户行为类型枚举"""
    VIEW = "view"
    SUBMIT = "submit"
    EDIT = "edit"
    DELETE = "delete"


class ExportType(str, Enum):
    """导出类型枚举"""
    EXCEL = "excel"
    CSV = "csv"
    PDF = "pdf"


class TaskStatus(str, Enum):
    """任务状态枚举"""
    PENDING = "pending"
    PROCESSING = "processing"
    COMPLETED = "completed"
    FAILED = "failed"


class MetricType(str, Enum):
    """指标类型枚举"""
    VISIT_COUNT = "visit_count"
    SUBMIT_COUNT = "submit_count"
    USER_COUNT = "user_count"
    DURATION_AVG = "duration_avg"
    CONVERSION_RATE = "conversion_rate"


class FormDataCreate(BaseModel):
    """创建表单数据Schema"""
    tempcode: str = Field(..., max_length=16, description="模板编码")
    data: Dict[str, Any] = Field(..., description="表单数据JSON")
    submitter: Optional[int] = Field(None, description="提交人ID")
    submitter_name: Optional[str] = Field(None, max_length=64, description="提交人姓名")
    ip_addr: Optional[str] = Field(None, max_length=128, description="提交IP地址")
    user_agent: Optional[str] = Field(None, max_length=512, description="用户代理")
    remark: Optional[str] = Field(None, max_length=512, description="备注")


class FormDataResponse(BaseModel):
    """表单数据响应Schema"""
    id: int
    tempcode: str
    data: Dict[str, Any]
    submitter: Optional[int]
    submitter_name: Optional[str]
    ip_addr: Optional[str]
    user_agent: Optional[str]
    submit_time: Optional[datetime]
    is_valid: bool
    remark: Optional[str]

    class Config:
        from_attributes = True


class UserBehaviorCreate(BaseModel):
    """创建用户行为Schema"""
    user_id: Optional[int] = Field(None, description="用户ID")
    username: Optional[str] = Field(None, max_length=64, description="用户名")
    tempcode: str = Field(..., max_length=16, description="模板编码")
    behavior_type: BehaviorType = Field(..., description="行为类型")
    ip_addr: Optional[str] = Field(None, max_length=128, description="IP地址")
    user_agent: Optional[str] = Field(None, max_length=512, description="用户代理")
    session_id: Optional[str] = Field(None, max_length=128, description="会话ID")
    duration: Optional[int] = Field(None, ge=0, description="停留时长（秒）")
    referer: Optional[str] = Field(None, max_length=512, description="来源页面")


class UserBehaviorResponse(BaseModel):
    """用户行为响应Schema"""
    id: int
    user_id: Optional[int]
    username: Optional[str]
    tempcode: str
    behavior_type: BehaviorType
    ip_addr: Optional[str]
    user_agent: Optional[str]
    session_id: Optional[str]
    duration: Optional[int]
    referer: Optional[str]
    created_at: Optional[datetime]

    class Config:
        from_attributes = True


class DataAnalysisCreate(BaseModel):
    """创建数据分析Schema"""
    tempcode: str = Field(..., max_length=16, description="模板编码")
    date: datetime = Field(..., description="统计日期")
    metric_type: MetricType = Field(..., description="指标类型")
    metric_value: float = Field(..., description="指标值")
    dimension: Optional[str] = Field(None, max_length=64, description="统计维度")
    dimension_value: Optional[str] = Field(None, max_length=128, description="维度值")
    additional_data: Optional[Dict[str, Any]] = Field(None, description="附加数据")


class DataAnalysisResponse(BaseModel):
    """数据分析响应Schema"""
    id: int
    tempcode: str
    date: datetime
    metric_type: MetricType
    metric_value: float
    dimension: Optional[str]
    dimension_value: Optional[str]
    additional_data: Optional[Dict[str, Any]]
    created_at: Optional[datetime]
    updated_at: Optional[datetime]

    class Config:
        from_attributes = True


class ExportTaskCreate(BaseModel):
    """创建导出任务Schema"""
    tempcode: str = Field(..., max_length=16, description="模板编码")
    export_type: ExportType = Field(..., description="导出类型")
    params: Optional[Dict[str, Any]] = Field(None, description="导出参数")


class ExportTaskResponse(BaseModel):
    """导出任务响应Schema"""
    id: int
    task_id: str
    tempcode: str
    export_type: ExportType
    status: TaskStatus
    file_path: Optional[str]
    file_size: Optional[int]
    user_id: int
    params: Optional[Dict[str, Any]]
    error_message: Optional[str]
    created_at: Optional[datetime]
    completed_at: Optional[datetime]

    class Config:
        from_attributes = True


class AnalyticsOverview(BaseModel):
    """数据概览Schema"""
    total_visits: int = Field(..., description="总访问量")
    total_submissions: int = Field(..., description="总提交量")
    unique_users: int = Field(..., description="独立用户数")
    avg_duration: float = Field(..., description="平均停留时长")
    conversion_rate: float = Field(..., description="转化率")
    date: str = Field(..., description="统计日期")


class VisitStats(BaseModel):
    """访问统计Schema"""
    date: str
    visits: int
    unique_users: int
    submissions: int


class BehaviorStats(BaseModel):
    """行为统计Schema"""
    behavior_type: BehaviorType
    count: int
    percentage: float


class ExportRequest(BaseModel):
    """导出请求Schema"""
    tempcode: str = Field(..., max_length=16, description="模板编码")
    export_type: ExportType = Field(..., description="导出类型")
    date_range: Optional[Dict[str, datetime]] = Field(None, description="日期范围")
    fields: Optional[List[str]] = Field(None, description="导出字段")
    filters: Optional[Dict[str, Any]] = Field(None, description="筛选条件")


class AnalyticsQuery(BaseModel):
    """数据分析查询Schema"""
    tempcode: Optional[str] = Field(None, max_length=16, description="模板编码")
    start_date: Optional[datetime] = Field(None, description="开始日期")
    end_date: Optional[datetime] = Field(None, description="结束日期")
    metric_type: Optional[MetricType] = Field(None, description="指标类型")
    dimension: Optional[str] = Field(None, max_length=64, description="统计维度")
    group_by: Optional[str] = Field(None, description="分组字段")