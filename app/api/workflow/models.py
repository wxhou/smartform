from sqlalchemy import Column, String, BigInteger, Boolean, Text, DateTime, Integer, JSON
from sqlalchemy.sql import func
from app.api.models import Base


class WorkflowTemplate(Base):
    """工作流模板表"""
    __tablename__ = 't_workflow_template'
    
    id = Column(BigInteger, primary_key=True)
    template_code = Column(String(32), unique=True, index=True, comment='模板编码')
    name = Column(String(128), comment='模板名称')
    description = Column(Text, comment='模板描述')
    definition = Column(JSON, comment='工作流定义结构')
    version = Column(Integer, default=1, comment='版本号')
    is_active = Column(Boolean, default=True, comment='是否启用')
    approval_mode = Column(String(16), comment='审批模式：serial(串行)、parallel(并行)、conditional(条件)')
    creator = Column(BigInteger, index=True, comment='创建人')
    creator_name = Column(String(64), comment='创建人名称')
    category = Column(String(64), comment='分类')
    tags = Column(String(256), comment='标签')
    form_config = Column(JSON, comment='关联表单配置')


class WorkflowInstance(Base):
    """工作流实例表"""
    __tablename__ = 't_workflow_instance'
    
    id = Column(BigInteger, primary_key=True)
    instance_code = Column(String(32), unique=True, index=True, comment='实例编码')
    template_id = Column(BigInteger, index=True, comment='模板ID')
    template_code = Column(String(32), index=True, comment='模板编码')
    form_data = Column(JSON, comment='表单数据')
    current_node = Column(String(64), comment='当前节点')
    status = Column(String(16), comment='状态：pending(待处理)、processing(处理中)、approved(已批准)、rejected(已拒绝)、completed(已完成)')
    initiator = Column(BigInteger, index=True, comment='发起人')
    initiator_name = Column(String(64), comment='发起人名称')
    start_time = Column(DateTime(timezone=True), server_default=func.now(), comment='开始时间')
    end_time = Column(DateTime(timezone=True), comment='结束时间')
    priority = Column(Integer, default=0, comment='优先级')
    due_time = Column(DateTime(timezone=True), comment='截止时间')
    context = Column(JSON, comment='上下文数据')
    remark = Column(String(512), comment='备注')


class WorkflowTask(Base):
    """工作流任务表"""
    __tablename__ = 't_workflow_task'
    
    id = Column(BigInteger, primary_key=True)
    task_code = Column(String(32), unique=True, index=True, comment='任务编码')
    instance_id = Column(BigInteger, index=True, comment='工作流实例ID')
    template_id = Column(BigInteger, index=True, comment='模板ID')
    node_id = Column(String(64), index=True, comment='节点ID')
    node_name = Column(String(128), comment='节点名称')
    assignee = Column(BigInteger, index=True, comment='执行人')
    assignee_name = Column(String(64), comment='执行人名称')
    assigned_time = Column(DateTime(timezone=True), server_default=func.now(), comment='分配时间')
    status = Column(String(16), comment='状态：assigned(已分配)、in_progress(进行中)、completed(已完成)、overdue(已逾期)、reassigned(已重新分配)')
    action = Column(String(16), comment='操作：approve(批准)、reject(拒绝)、delegate(委托)、complete(完成)')
    result = Column(String(16), comment='结果：success(成功)、failure(失败)、timeout(超时)')
    comments = Column(Text, comment='处理意见')
    processed_time = Column(DateTime(timezone=True), comment='处理时间')
    due_time = Column(DateTime(timezone=True), comment='截止时间')
    priority = Column(Integer, default=0, comment='优先级')
    is_auto = Column(Boolean, default=False, comment='是否自动处理')
    auto_reason = Column(String(256), comment='自动处理原因')
    attachments = Column(JSON, comment='附件')


class WorkflowTaskAssignment(Base):
    """任务分配规则表"""
    __tablename__ = 't_workflow_task_assignment'
    
    id = Column(BigInteger, primary_key=True)
    template_id = Column(BigInteger, index=True, comment='模板ID')
    node_id = Column(String(64), index=True, comment='节点ID')
    assignment_type = Column(String(16), comment='分配类型：user(指定用户)、role(角色)、department(部门)、rule(规则)')
    assignment_value = Column(String(256), comment='分配值：用户ID、角色ID、部门ID或规则表达式')
    assignment_rule = Column(Text, comment='分配规则表达式')
    priority = Column(Integer, default=0, comment='优先级')
    is_active = Column(Boolean, default=True, comment='是否启用')
    created_time = Column(DateTime(timezone=True), server_default=func.now(), comment='创建时间')


class WorkflowHistory(Base):
    """工作流历史表"""
    __tablename__ = 't_workflow_history'
    
    id = Column(BigInteger, primary_key=True)
    instance_id = Column(BigInteger, index=True, comment='工作流实例ID')
    task_id = Column(BigInteger, index=True, comment='任务ID')
    node_id = Column(String(64), comment='节点ID')
    node_name = Column(String(128), comment='节点名称')
    operator = Column(BigInteger, index=True, comment='操作人')
    operator_name = Column(String(64), comment='操作人名称')
    action = Column(String(32), comment='操作类型')
    action_time = Column(DateTime(timezone=True), server_default=func.now(), comment='操作时间')
    from_status = Column(String(16), comment='原状态')
    to_status = Column(String(16), comment='目标状态')
    comments = Column(Text, comment='操作意见')
    form_data = Column(JSON, comment='表单数据快照')
    ip_address = Column(String(64), comment='IP地址')
    user_agent = Column(String(256), comment='用户代理')


class WorkflowAuditLog(Base):
    """工作流审计日志表"""
    __tablename__ = 't_workflow_audit_log'
    
    id = Column(BigInteger, primary_key=True)
    operation_type = Column(String(32), index=True, comment='操作类型')
    resource_type = Column(String(32), comment='资源类型')
    resource_id = Column(String(64), comment='资源ID')
    operator = Column(BigInteger, index=True, comment='操作人')
    operator_name = Column(String(64), comment='操作人名称')
    operation_time = Column(DateTime(timezone=True), server_default=func.now(), comment='操作时间')
    ip_address = Column(String(64), comment='IP地址')
    user_agent = Column(String(256), comment='用户代理')
    operation_details = Column(JSON, comment='操作详情')
    result = Column(String(16), comment='操作结果：success、failure')
    error_message = Column(String(512), comment='错误信息')


class WorkflowRule(Base):
    """自动化规则表"""
    __tablename__ = 't_workflow_rule'
    
    id = Column(BigInteger, primary_key=True)
    template_id = Column(BigInteger, index=True, comment='模板ID')
    node_id = Column(String(64), comment='节点ID')
    rule_name = Column(String(128), comment='规则名称')
    rule_type = Column(String(16), comment='规则类型：condition(条件)、action(动作)')
    condition_expression = Column(Text, comment='条件表达式')
    action_expression = Column(Text, comment='动作表达式')
    priority = Column(Integer, default=0, comment='优先级')
    is_active = Column(Boolean, default=True, comment='是否启用')
    created_time = Column(DateTime(timezone=True), server_default=func.now(), comment='创建时间')
    last_modified = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), comment='最后修改时间')


class WorkflowRole(Base):
    """工作流角色权限表"""
    __tablename__ = 't_workflow_role'
    
    id = Column(BigInteger, primary_key=True)
    role_name = Column(String(64), unique=True, comment='角色名称')
    role_code = Column(String(32), unique=True, comment='角色编码')
    description = Column(String(256), comment='角色描述')
    permissions = Column(JSON, comment='权限列表')
    is_active = Column(Boolean, default=True, comment='是否启用')
    created_time = Column(DateTime(timezone=True), server_default=func.now(), comment='创建时间')
    last_modified = Column(DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), comment='最后修改时间')


class WorkflowNotification(Base):
    """工作流通知记录表"""
    __tablename__ = 't_workflow_notification'
    
    id = Column(BigInteger, primary_key=True)
    instance_id = Column(BigInteger, index=True, comment='工作流实例ID')
    task_id = Column(BigInteger, index=True, comment='任务ID')
    recipient = Column(BigInteger, index=True, comment='接收人')
    recipient_name = Column(String(64), comment='接收人名称')
    notification_type = Column(String(32), comment='通知类型：task_assigned(任务分配)、task_reminder(任务提醒)、workflow_completed(流程完成)、workflow_rejected(流程拒绝)')
    channel = Column(String(16), comment='通知渠道：email(邮件)、websocket(WebSocket)、sms(短信)')
    title = Column(String(256), comment='通知标题')
    content = Column(Text, comment='通知内容')
    sent_time = Column(DateTime(timezone=True), comment='发送时间')
    read_time = Column(DateTime(timezone=True), comment='阅读时间')
    status = Column(String(16), comment='状态：pending(待发送)、sent(已发送)、read(已读)、failed(发送失败)')
    retry_count = Column(Integer, default=0, comment='重试次数')
    error_message = Column(String(512), comment='错误信息')