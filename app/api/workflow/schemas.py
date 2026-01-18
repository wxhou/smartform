from typing import List, Optional, Dict, Any
from pydantic import BaseModel, Field
from datetime import datetime


class WorkflowTemplateCreate(BaseModel):
    """创建工作流模板"""
    name: str = Field(description="模板名称", min_length=1, max_length=128)
    description: Optional[str] = Field(default=None, description="模板描述", max_length=512)
    definition: Dict[str, Any] = Field(description="工作流定义结构")
    approval_mode: str = Field(default="serial", description="审批模式：serial(串行)、parallel(并行)、conditional(条件)")
    category: Optional[str] = Field(default=None, description="分类", max_length=64)
    tags: Optional[str] = Field(default=None, description="标签", max_length=256)
    form_config: Optional[Dict[str, Any]] = Field(default_factory=dict, description="关联表单配置")


class WorkflowTemplateModify(BaseModel):
    """修改工作流模板"""
    name: Optional[str] = Field(default=None, description="模板名称", min_length=1, max_length=128)
    description: Optional[str] = Field(default=None, description="模板描述", max_length=512)
    definition: Optional[Dict[str, Any]] = Field(default=None, description="工作流定义结构")
    approval_mode: Optional[str] = Field(default=None, description="审批模式")
    category: Optional[str] = Field(default=None, description="分类", max_length=64)
    tags: Optional[str] = Field(default=None, description="标签", max_length=256)
    form_config: Optional[Dict[str, Any]] = Field(default=None, description="关联表单配置")


class WorkflowInstanceStart(BaseModel):
    """启动工作流实例"""
    template_id: int = Field(description="模板ID", ge=1)
    form_data: Dict[str, Any] = Field(description="表单数据")
    priority: int = Field(default=0, description="优先级", ge=0, le=10)


class WorkflowTaskProcess(BaseModel):
    """处理任务"""
    action: str = Field(description="操作：approve(批准)、reject(拒绝)、delegate(委托)、complete(完成)")
    comments: Optional[str] = Field(default="", description="处理意见", max_length=1000)
    attachments: Optional[List[Dict[str, Any]]] = Field(default=None, description="附件")


class WorkflowTaskReassign(BaseModel):
    """重新分配任务"""
    task_id: int = Field(description="任务ID", ge=1)
    new_assignee_id: int = Field(description="新执行人ID", ge=1)
    new_assignee_name: str = Field(description="新执行人名称", max_length=64)


class WorkflowRuleCreate(BaseModel):
    """创建自动化规则"""
    template_id: int = Field(description="模板ID", ge=1)
    node_id: Optional[str] = Field(default=None, description="节点ID")
    rule_name: str = Field(description="规则名称", max_length=128)
    rule_type: str = Field(description="规则类型：condition(条件)、action(动作)")
    condition_expression: Optional[str] = Field(default=None, description="条件表达式")
    action_expression: str = Field(description="动作表达式")
    priority: int = Field(default=0, description="优先级")


class WorkflowTaskAssignmentCreate(BaseModel):
    """创建任务分配规则"""
    template_id: int = Field(description="模板ID", ge=1)
    node_id: str = Field(description="节点ID", max_length=64)
    assignment_type: str = Field(description="分配类型：user(指定用户)、role(角色)、department(部门)、rule(规则)")
    assignment_value: str = Field(description="分配值：用户ID、角色ID、部门ID或规则表达式", max_length=256)
    assignment_rule: Optional[str] = Field(default=None, description="分配规则表达式")
    priority: int = Field(default=0, description="优先级")


class WorkflowRoleCreate(BaseModel):
    """创建工作流角色"""
    role_name: str = Field(description="角色名称", max_length=64)
    role_code: str = Field(description="角色编码", max_length=32)
    description: Optional[str] = Field(default=None, description="角色描述", max_length=256)
    permissions: List[str] = Field(description="权限列表")


class WorkflowNotificationSend(BaseModel):
    """发送工作流通知"""
    instance_id: int = Field(description="工作流实例ID", ge=1)
    task_id: Optional[int] = Field(default=None, description="任务ID", ge=1)
    notification_type: str = Field(description="通知类型")
    channel: str = Field(description="通知渠道：email(邮件)、websocket(WebSocket)、sms(短信)")
    title: str = Field(description="通知标题", max_length=256)
    content: str = Field(description="通知内容")


class WorkflowQuery(BaseModel):
    """工作流查询参数"""
    template_id: Optional[int] = Field(default=None, description="模板ID", ge=1)
    status: Optional[str] = Field(default=None, description="状态")
    initiator: Optional[int] = Field(default=None, description="发起人ID", ge=1)
    assignee: Optional[int] = Field(default=None, description="执行人ID", ge=1)
    priority: Optional[int] = Field(default=None, description="优先级", ge=0, le=10)
    start_date: Optional[datetime] = Field(default=None, description="开始时间")
    end_date: Optional[datetime] = Field(default=None, description="结束时间")


class WorkflowBatchOperation(BaseModel):
    """批量操作"""
    operation: str = Field(description="操作类型")
    item_ids: List[int] = Field(description="项目ID列表")
    parameters: Optional[Dict[str, Any]] = Field(default=None, description="操作参数")


class WorkflowTemplateResponse(BaseModel):
    """工作流模板响应"""
    id: int
    template_code: str
    name: str
    description: Optional[str]
    definition: Optional[Dict[str, Any]]
    version: int
    is_active: bool
    approval_mode: str
    creator: int
    creator_name: str
    category: Optional[str]
    tags: Optional[str]
    form_config: Optional[Dict[str, Any]]
    create_time: datetime
    update_time: datetime


class WorkflowInstanceResponse(BaseModel):
    """工作流实例响应"""
    id: int
    instance_code: str
    template_id: int
    template_code: str
    form_data: Dict[str, Any]
    current_node: str
    status: str
    initiator: int
    initiator_name: str
    start_time: datetime
    end_time: Optional[datetime]
    priority: int
    context: Dict[str, Any]
    remark: Optional[str]


class WorkflowTaskResponse(BaseModel):
    """工作流任务响应"""
    id: int
    task_code: str
    instance_id: int
    template_id: int
    node_id: str
    node_name: str
    assignee: int
    assignee_name: str
    assigned_time: datetime
    status: str
    action: Optional[str]
    result: Optional[str]
    comments: Optional[str]
    processed_time: Optional[datetime]
    due_time: Optional[datetime]
    priority: int
    is_auto: bool
    auto_reason: Optional[str]
    attachments: Optional[List[Dict[str, Any]]]


class WorkflowHistoryResponse(BaseModel):
    """工作流历史响应"""
    id: int
    instance_id: int
    task_id: int
    node_id: str
    node_name: str
    operator: int
    operator_name: str
    action: str
    action_time: datetime
    from_status: str
    to_status: str
    comments: Optional[str]
    form_data: Optional[Dict[str, Any]]
    ip_address: Optional[str]
    user_agent: Optional[str]


class WorkflowAuditLogResponse(BaseModel):
    """工作流审计日志响应"""
    id: int
    operation_type: str
    resource_type: str
    resource_id: str
    operator: int
    operator_name: str
    operation_time: datetime
    ip_address: Optional[str]
    user_agent: Optional[str]
    operation_details: Dict[str, Any]
    result: str
    error_message: Optional[str]


class WorkflowStatistics(BaseModel):
    """工作流统计信息"""
    total_templates: int
    active_templates: int
    total_instances: int
    pending_instances: int
    completed_instances: int
    rejected_instances: int
    total_tasks: int
    assigned_tasks: int
    completed_tasks: int
    overdue_tasks: int
    average_completion_time: float
    efficiency_rate: float