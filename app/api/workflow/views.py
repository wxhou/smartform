deimport json
from typing import List, Optional
from sqlalchemy import select, update, and_, or_, func, desc
from fastapi import APIRouter, Depends, Query, Body, Security, BackgroundTasks
from fastapi.responses import StreamingResponse
from common.response import ErrCode, response_ok, response_err
from common.pagation import PageNumberPagination
from app.extensions import get_db, AsyncSession
from app.extensions import get_redis, aioredis
from app.utils.logger import logger
from app.api.user.models import User
from app.api.user.auth import get_current_active_user
from app.api.system.tasks import log_operation_task
from .engine import WorkflowEngine, WorkflowRuleEngine, WorkflowNotificationManager
from .schemas import (
    WorkflowTemplateCreate, WorkflowInstanceStart,
    WorkflowTaskProcess, WorkflowTaskReassign, WorkflowStatistics,
    WorkflowBatchOperation
)
from .models import (
    WorkflowTemplate, WorkflowInstance, WorkflowTask, WorkflowHistory,
    WorkflowAuditLog
)

router = APIRouter()


@router.post('/template', summary='创建工作流模板', description='User权限')
async def create_workflow_template(
    background_tasks: BackgroundTasks,
    args: WorkflowTemplateCreate,
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
    current_user: User = Security(get_current_active_user, scopes=['user'])
):
    """创建工作流模板"""
    engine = WorkflowEngine(db)
    
    template_data = {
        'name': args.name,
        'description': args.description,
        'definition': args.definition,
        'approval_mode': args.approval_mode,
        'creator': current_user.id,
        'creator_name': current_user.name,
        'category': args.category,
        'tags': args.tags,
        'form_config': args.form_config
    }
    
    template = await engine.create_workflow_template(template_data)
    
    # 记录审计日志
    background_tasks.add_task(
        log_operation_task,
        uid=current_user.id,
        uname=current_user.name,
        ip_addr="",
        ip_position="",
        module='workflow',
        type_op='create_template',
        detail=f"创建工作流模板: {args.name}"
    )
    
    return response_ok(data=template.to_dict())


@router.get('/template', summary='工作流模板列表', description='User权限')
async def list_workflow_templates(
    name: Optional[str] = Query(default=None, description='模板名称'),
    category: Optional[str] = Query(default=None, description='分类'),
    is_active: Optional[bool] = Query(default=None, description='是否启用'),
    paginate: PageNumberPagination = Depends(),
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
    current_user: User = Security(get_current_active_user, scopes=['user'])
):
    """工作流模板列表"""
    query_filter = [WorkflowTemplate.status == 0]
    
    if name:
        query_filter.append(WorkflowTemplate.name.ilike(f"%{name}%"))
    if category:
        query_filter.append(WorkflowTemplate.category == category)
    if is_active is not None:
        query_filter.append(WorkflowTemplate.is_active == is_active)
    
    if current_user.role != 'admin':
        query_filter.append(WorkflowTemplate.creator == current_user.id)
    
    result = await paginate(WorkflowTemplate, query_filter, 
                          order_by=WorkflowTemplate.create_time.desc())
    return response_ok(**result)


@router.get('/template/{template_id}', summary='工作流模板详情', description='User权限')
async def get_workflow_template(
    template_id: int,
    db: AsyncSession = Depends(get_db),
    redis: aioredis.Redis = Depends(get_redis),
    current_user: User = Security(get_current_active_user, scopes=['user'])
):
    """工作流模板详情"""
    query_filter = [WorkflowTemplate.id == template_id, WorkflowTemplate.status == 0]
    if current_user.role != 'admin':
        query_filter.append(WorkflowTemplate.creator == current_user.id)
    
    template = await db.scalar(select(WorkflowTemplate).where(*query_filter))
    if not template:
        return response_err(ErrCode.QUERY_NOT_EXISTS)
    
    return response_ok(data=template.to_dict())


@router.post('/template/{template_id}/activate', summary='激活工作流模板', description='User权限')
async def activate_workflow_template(
    background_tasks: BackgroundTasks,
    template_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Security(get_current_active_user, scopes=['user'])
):
    """激活工作流模板"""
    query_filter = [WorkflowTemplate.id == template_id, WorkflowTemplate.status == 0]
    if current_user.role != 'admin':
        query_filter.append(WorkflowTemplate.creator == current_user.id)
    
    template = await db.scalar(select(WorkflowTemplate).where(*query_filter))
    if not template:
        return response_err(ErrCode.QUERY_NOT_EXISTS)
    
    engine = WorkflowEngine(db)
    success = await engine.activate_workflow_template(template_id)
    
    if success:
        # 记录审计日志
        background_tasks.add_task(
            log_operation_task,
            uid=current_user.id,
            uname=current_user.name,
            ip_addr="",
            ip_position="",
            module='workflow',
            type_op='activate_template',
            detail=f"激活工作流模板: {template_id}"
        )
        return response_ok()
    else:
        return response_err(ErrCode.COMMON_INTERNAL_ERR)


@router.post('/instance', summary='启动工作流实例', description='User权限')
async def start_workflow_instance(
    background_tasks: BackgroundTasks,
    args: WorkflowInstanceStart,
    db: AsyncSession = Depends(get_db),
    current_user: User = Security(get_current_active_user, scopes=['user'])
):
    """启动工作流实例"""
    engine = WorkflowEngine(db)
    
    try:
        instance = await engine.start_workflow_instance(
            template_id=args.template_id,
            initiator_id=int(current_user.id),
            initiator_name=str(current_user.name),
            form_data=args.form_data,
            priority=args.priority
        )
        
        # 记录审计日志
        background_tasks.add_task(
            log_operation_task,
            uid=current_user.id,
            uname=current_user.name,
            ip_addr="",
            ip_position="",
            module='workflow',
            type_op='start_instance',
            detail=f"启动工作流实例: {instance.instance_code}"
        )
        
        return response_ok(data=instance.to_dict())
    except ValueError as e:
        return response_err(ErrCode.COMMON_INTERNAL_ERR, str(e))


@router.get('/instance/{instance_id}', summary='工作流实例详情', description='User权限')
async def get_workflow_instance(
    instance_id: int,
    db: AsyncSession = Depends(get_db),
    current_user: User = Security(get_current_active_user, scopes=['user'])
):
    """工作流实例详情"""
    query_filter = [WorkflowInstance.id == instance_id, WorkflowInstance.status == 0]
    if current_user.role != 'admin':
        query_filter.append(or_(
            WorkflowInstance.initiator == current_user.id,
            WorkflowInstance.id.in_(
                select(WorkflowTask.assignee).where(WorkflowTask.assignee == current_user.id)
            )
        ))
    
    instance = await db.scalar(select(WorkflowInstance).where(*query_filter))
    if not instance:
        return response_err(ErrCode.QUERY_NOT_EXISTS)
    
    engine = WorkflowEngine(db)
    status_info = await engine.get_workflow_status(instance_id)
    
    return response_ok(data=status_info)


@router.get('/instance', summary='工作流实例列表', description='User权限')
async def list_workflow_instances(
    template_id: Optional[int] = Query(default=None, description='模板ID'),
    status: Optional[str] = Query(default=None, description='状态'),
    initiator: Optional[int] = Query(default=None, description='发起人ID'),
    assignee: Optional[int] = Query(default=None, description='执行人ID'),
    priority: Optional[int] = Query(default=None, description='优先级'),
    start_date: Optional[str] = Query(default=None, description='开始日期'),
    end_date: Optional[str] = Query(default=None, description='结束日期'),
    paginate: PageNumberPagination = Depends(),
    db: AsyncSession = Depends(get_db),
    current_user: User = Security(get_current_active_user, scopes=['user'])
):
    """工作流实例列表"""
    query_filter = [WorkflowInstance.status == 0]
    
    if template_id:
        query_filter.append(WorkflowInstance.template_id == template_id)
    if status:
        query_filter.append(WorkflowInstance.status == status)
    if initiator:
        query_filter.append(WorkflowInstance.initiator == initiator)
    if priority is not None:
        query_filter.append(WorkflowInstance.priority == priority)
    if start_date:
        query_filter.append(WorkflowInstance.start_time >= start_date)
    if end_date:
        query_filter.append(WorkflowInstance.start_time <= end_date)
    
    if current_user.role != 'admin':
        query_filter.append(or_(
            WorkflowInstance.initiator == current_user.id,
            WorkflowInstance.id.in_(
                select(WorkflowTask.assignee).where(WorkflowTask.assignee == current_user.id)
            )
        ))
    
    result = await paginate(WorkflowInstance, query_filter,
                          order_by=WorkflowInstance.start_time.desc())
    return response_ok(**result)


@router.post('/task/{task_id}/process', summary='处理工作流任务', description='User权限')
async def process_workflow_task(
    background_tasks: BackgroundTasks,
    task_id: int,
    args: WorkflowTaskProcess,
    db: AsyncSession = Depends(get_db),
    current_user: User = Security(get_current_active_user, scopes=['user'])
):
    """处理工作流任务"""
    engine = WorkflowEngine(db)
    
    success = await engine.process_task(
        task_id=task_id,
        operator_id=int(current_user.id),
        operator_name=str(current_user.name),
        action=args.action,
        comments=args.comments or "",
        attachments=args.attachments
    )
    
    if success:
        # 记录审计日志
        background_tasks.add_task(
            log_operation_task,
            uid=current_user.id,
            uname=current_user.name,
            ip_addr="",
            ip_position="",
            module='workflow',
            type_op='process_task',
            detail=f"处理任务: {task_id}, 操作: {args.action}"
        )
        return response_ok()
    else:
        return response_err(ErrCode.COMMON_INTERNAL_ERR)


@router.get('/task', summary='工作流任务列表', description='User权限')
async def list_workflow_tasks(
    instance_id: Optional[int] = Query(default=None, description='实例ID'),
    assignee: Optional[int] = Query(default=None, description='执行人ID'),
    status: Optional[str] = Query(default=None, description='状态'),
    node_name: Optional[str] = Query(default=None, description='节点名称'),
    paginate: PageNumberPagination = Depends(),
    db: AsyncSession = Depends(get_db),
    current_user: User = Security(get_current_active_user, scopes=['user'])
):
    """工作流任务列表"""
    query_filter = [WorkflowTask.status == 0]
    
    if instance_id:
        query_filter.append(WorkflowTask.instance_id == instance_id)
    if assignee:
        query_filter.append(WorkflowTask.assignee == assignee)
    if status:
        query_filter.append(WorkflowTask.status == status)
    if node_name:
        query_filter.append(WorkflowTask.node_name.ilike(f"%{node_name}%"))
    
    if current_user.role != 'admin':
        query_filter.append(WorkflowTask.assignee == current_user.id)
    
    result = await paginate(WorkflowTask, query_filter,
                          order_by=WorkflowTask.assigned_time.desc())
    return response_ok(**result)


@router.post('/task/reassign', summary='重新分配任务', description='Admin权限')
async def reassign_workflow_task(
    background_tasks: BackgroundTasks,
    args: WorkflowTaskReassign,
    db: AsyncSession = Depends(get_db),
    current_user: User = Security(get_current_active_user, scopes=['admin'])
):
    """重新分配任务"""
    engine = WorkflowEngine(db)
    
    success = await engine.reassign_task(
        task_id=args.task_id,
        new_assignee_id=args.new_assignee_id,
        new_assignee_name=args.new_assignee_name,
        operator_id=int(current_user.id)
    )
    
    if success:
        # 记录审计日志
        background_tasks.add_task(
            log_operation_task,
            uid=current_user.id,
            uname=current_user.name,
            ip_addr="",
            ip_position="",
            module='workflow',
            type_op='reassign_task',
            detail=f"重新分配任务: {args.task_id} -> {args.new_assignee_name}"
        )
        return response_ok()
    else:
        return response_err(ErrCode.COMMON_INTERNAL_ERR)


@router.get('/history/{instance_id}', summary='工作流历史记录', description='User权限')
async def get_workflow_history(
    instance_id: int,
    paginate: PageNumberPagination = Depends(),
    db: AsyncSession = Depends(get_db),
    current_user: User = Security(get_current_active_user, scopes=['user'])
):
    """工作流历史记录"""
    query_filter = [WorkflowHistory.instance_id == instance_id, WorkflowHistory.status == 0]
    
    result = await paginate(WorkflowHistory, query_filter,
                          order_by=WorkflowHistory.action_time.desc())
    return response_ok(**result)


@router.get('/audit', summary='工作流审计日志', description='Admin权限')
async def get_workflow_audit_log(
    operation_type: Optional[str] = Query(default=None, description='操作类型'),
    operator: Optional[int] = Query(default=None, description='操作人ID'),
    start_date: Optional[str] = Query(default=None, description='开始日期'),
    end_date: Optional[str] = Query(default=None, description='结束日期'),
    paginate: PageNumberPagination = Depends(),
    db: AsyncSession = Depends(get_db),
    current_user: User = Security(get_current_active_user, scopes=['admin'])
):
    """工作流审计日志"""
    query_filter = [WorkflowAuditLog.status == 0]
    
    if operation_type:
        query_filter.append(WorkflowAuditLog.operation_type == operation_type)
    if operator:
        query_filter.append(WorkflowAuditLog.operator == operator)
    if start_date:
        query_filter.append(WorkflowAuditLog.operation_time >= start_date)
    if end_date:
        query_filter.append(WorkflowAuditLog.operation_time <= end_date)
    
    result = await paginate(WorkflowAuditLog, query_filter,
                          order_by=WorkflowAuditLog.operation_time.desc())
    return response_ok(**result)


@router.get('/statistics', summary='工作流统计信息', description='Admin权限')
async def get_workflow_statistics(
    db: AsyncSession = Depends(get_db),
    current_user: User = Security(get_current_active_user, scopes=['admin'])
):
    """工作流统计信息"""
    # 模板统计
    total_templates = await db.scalar(
        select(func.count()).where(WorkflowTemplate.status == 0)
    )
    active_templates = await db.scalar(
        select(func.count()).where(
            WorkflowTemplate.status == 0,
            WorkflowTemplate.is_active == True
        )
    )
    
    # 实例统计
    total_instances = await db.scalar(
        select(func.count()).where(WorkflowInstance.status == 0)
    )
    pending_instances = await db.scalar(
        select(func.count()).where(
            WorkflowInstance.status == 0,
            WorkflowInstance.status == "pending"
        )
    )
    completed_instances = await db.scalar(
        select(func.count()).where(
            WorkflowInstance.status == 0,
            WorkflowInstance.status == "completed"
        )
    )
    rejected_instances = await db.scalar(
        select(func.count()).where(
            WorkflowInstance.status == 0,
            WorkflowInstance.status == "rejected"
        )
    )
    
    # 任务统计
    total_tasks = await db.scalar(
        select(func.count()).where(WorkflowTask.status == 0)
    )
    assigned_tasks = await db.scalar(
        select(func.count()).where(
            WorkflowTask.status == 0,
            WorkflowTask.status == "assigned"
        )
    )
    completed_tasks = await db.scalar(
        select(func.count()).where(
            WorkflowTask.status == 0,
            WorkflowTask.status == "completed"
        )
    )
    
    # 逾期任务
    overdue_tasks = await db.scalar(
        select(func.count()).where(
            WorkflowTask.status == 0,
            WorkflowTask.status == "assigned",
            WorkflowTask.due_time < func.now()
        )
    )
    
    statistics = WorkflowStatistics(
        total_templates=total_templates or 0,
        active_templates=active_templates or 0,
        total_instances=total_instances or 0,
        pending_instances=pending_instances or 0,
        completed_instances=completed_instances or 0,
        rejected_instances=rejected_instances or 0,
        total_tasks=total_tasks or 0,
        assigned_tasks=assigned_tasks or 0,
        completed_tasks=completed_tasks or 0,
        overdue_tasks=overdue_tasks or 0,
        average_completion_time=0.0,  # 需要更复杂的查询计算
        efficiency_rate=0.0  # 需要更复杂的计算
    )
    
    return response_ok(data=statistics.dict())


@router.post('/batch/operation', summary='批量操作工作流', description='Admin权限')
async def batch_operation_workflow(
    background_tasks: BackgroundTasks,
    args: WorkflowBatchOperation,
    db: AsyncSession = Depends(get_db),
    current_user: User = Security(get_current_active_user, scopes=['admin'])
):
    """批量操作工作流（激活、停用、删除等）"""
    try:
        operation_results = []
        
        if args.operation == "activate_templates":
            # 批量激活模板
            for template_id in args.item_ids:
                engine = WorkflowEngine(db)
                success = await engine.activate_workflow_template(template_id)
                operation_results.append({"id": template_id, "success": success})
        
        elif args.operation == "deactivate_templates":
            # 批量停用模板
            stmt = update(WorkflowTemplate).where(
                WorkflowTemplate.id.in_(args.item_ids)
            ).values(is_active=False)
            await db.execute(stmt)
            await db.commit()
            operation_results = [{"id": tid, "success": True} for tid in args.item_ids]
        
        elif args.operation == "reassign_tasks":
            # 批量重新分配任务
            new_assignee_id = args.parameters.get("new_assignee_id")
            new_assignee_name = args.parameters.get("new_assignee_name")
            
            engine = WorkflowEngine(db)
            for task_id in args.item_ids:
                success = await engine.reassign_task(
                    task_id=task_id,
                    new_assignee_id=new_assignee_id,
                    new_assignee_name=new_assignee_name,
                    operator_id=int(current_user.id)
                )
                operation_results.append({"id": task_id, "success": success})
        
        elif args.operation == "batch_complete_tasks":
            # 批量完成任务
            engine = WorkflowEngine(db)
            for task_id in args.item_ids:
                success = await engine.process_task(
                    task_id=task_id,
                    operator_id=int(current_user.id),
                    operator_name=str(current_user.name),
                    action="approve",
                    comments="批量审批通过"
                )
                operation_results.append({"id": task_id, "success": success})
        
        # 记录审计日志
        background_tasks.add_task(
            log_operation_task,
            uid=current_user.id,
            uname=current_user.name,
            ip_addr="",
            ip_position="",
            module='workflow',
            type_op='batch_operation',
            detail=f"批量操作: {args.operation}, 影响项目数: {len(args.item_ids)}"
        )
        
        return response_ok(data={"results": operation_results})
        
    except Exception as e:
        logger.error(f"批量操作失败: {e}")
        return response_err(ErrCode.COMMON_INTERNAL_ERR, str(e))


@router.get('/export/instances', summary='导出工作流实例', description='Admin权限')
async def export_workflow_instances(
    template_id: Optional[int] = Query(default=None, description='模板ID'),
    status: Optional[str] = Query(default=None, description='状态'),
    start_date: Optional[str] = Query(default=None, description='开始日期'),
    end_date: Optional[str] = Query(default=None, description='结束日期'),
    format: str = Query(default="json", description='导出格式：json, csv'),
    db: AsyncSession = Depends(get_db),
    current_user: User = Security(get_current_active_user, scopes=['admin'])
):
    """导出工作流实例数据"""
    try:
        # 构建查询条件
        query_filter = [WorkflowInstance.status == 0]
        
        if template_id:
            query_filter.append(WorkflowInstance.template_id == template_id)
        if status:
            query_filter.append(WorkflowInstance.status == status)
        if start_date:
            query_filter.append(WorkflowInstance.start_time >= start_date)
        if end_date:
            query_filter.append(WorkflowInstance.start_time <= end_date)
        
        # 查询数据
        stmt = select(WorkflowInstance).where(and_(*query_filter)).order_by(
            WorkflowInstance.start_time.desc()
        )
        result = await db.execute(stmt)
        instances = result.scalars().all()
        
        # 准备导出数据
        export_data = []
        for instance in instances:
            export_data.append({
                "instance_code": instance.instance_code,
                "template_id": instance.template_id,
                "status": instance.status,
                "initiator": instance.initiator_name,
                "start_time": instance.start_time.isoformat() if instance.start_time else None,
                "end_time": instance.end_time.isoformat() if instance.end_time else None,
                "current_node": instance.current_node,
                "priority": instance.priority
            })
        
        if format.lower() == "csv":
            # 生成CSV格式
            import csv
            from io import StringIO
            
            output = StringIO()
            writer = csv.DictWriter(output, fieldnames=export_data[0].keys())
            writer.writeheader()
            writer.writerows(export_data)
            
            return StreamingResponse(
                iter([output.getvalue()]),
                media_type="text/csv",
                headers={"Content-Disposition": "attachment; filename=workflow_instances.csv"}
            )
        else:
            # 默认JSON格式
            return response_ok(data=export_data)
            
    except Exception as e:
        logger.error(f"导出数据失败: {e}")
        return response_err(ErrCode.COMMON_INTERNAL_ERR, str(e))


@router.get('/export/tasks', summary='导出工作流任务', description='Admin权限')
async def export_workflow_tasks(
    instance_id: Optional[int] = Query(default=None, description='实例ID'),
    status: Optional[str] = Query(default=None, description='状态'),
    assignee: Optional[int] = Query(default=None, description='执行人ID'),
    format: str = Query(default="json", description='导出格式：json, csv'),
    db: AsyncSession = Depends(get_db),
    current_user: User = Security(get_current_active_user, scopes=['admin'])
):
    """导出工作流任务数据"""
    try:
        # 构建查询条件
        query_filter = [WorkflowTask.status == 0]
        
        if instance_id:
            query_filter.append(WorkflowTask.instance_id == instance_id)
        if status:
            query_filter.append(WorkflowTask.status == status)
        if assignee:
            query_filter.append(WorkflowTask.assignee == assignee)
        
        # 查询数据
        stmt = select(WorkflowTask).where(and_(*query_filter)).order_by(
            WorkflowTask.assigned_time.desc()
        )
        result = await db.execute(stmt)
        tasks = result.scalars().all()
        
        # 准备导出数据
        export_data = []
        for task in tasks:
            export_data.append({
                "task_code": task.task_code,
                "instance_id": task.instance_id,
                "node_name": task.node_name,
                "assignee": task.assignee_name,
                "status": task.status,
                "assigned_time": task.assigned_time.isoformat() if task.assigned_time else None,
                "due_time": task.due_time.isoformat() if task.due_time else None,
                "processed_time": task.processed_time.isoformat() if task.processed_time else None,
                "priority": task.priority
            })
        
        if format.lower() == "csv":
            # 生成CSV格式
            import csv
            from io import StringIO
            
            output = StringIO()
            writer = csv.DictWriter(output, fieldnames=export_data[0].keys())
            writer.writeheader()
            writer.writerows(export_data)
            
            return StreamingResponse(
                iter([output.getvalue()]),
                media_type="text/csv",
                headers={"Content-Disposition": "attachment; filename=workflow_tasks.csv"}
            )
        else:
            # 默认JSON格式
            return response_ok(data=export_data)
            
    except Exception as e:
        logger.error(f"导出任务数据失败: {e}")
        return response_err(ErrCode.COMMON_INTERNAL_ERR, str(e))