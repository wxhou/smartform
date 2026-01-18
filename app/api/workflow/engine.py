import json
import uuid
import time
from datetime import datetime, timedelta
from typing import Dict, List, Optional, Any
from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import and_, or_, desc, func, select, update
from app.api.workflow.models import (
    WorkflowTemplate, WorkflowInstance, WorkflowTask,
    WorkflowHistory, WorkflowRule, WorkflowTaskAssignment,
    WorkflowNotification
)


class WorkflowEngine:
    """工作流引擎核心类"""
    
    def __init__(self, db_session: AsyncSession):
        self.db = db_session
        self._cache = {}  # 简单内存缓存
        self._cache_ttl = 300  # 缓存过期时间（5分钟）
    
    def _get_cache_key(self, prefix: str, *args) -> str:
        """生成缓存键"""
        return f"{prefix}:{':'.join(map(str, args))}"
    
    def _is_cache_valid(self, cache_key: str) -> bool:
        """检查缓存是否有效"""
        if cache_key not in self._cache:
            return False
        cache_time, _ = self._cache[cache_key]
        return time.time() - cache_time < self._cache_ttl
    
    def _set_cache(self, cache_key: str, data: Any):
        """设置缓存"""
        self._cache[cache_key] = (time.time(), data)
    
    def _get_cache(self, cache_key: str) -> Optional[Any]:
        """获取缓存"""
        if self._is_cache_valid(cache_key):
            return self._cache[cache_key][1]
        return None
    
    async def get_workflow_status_batch(self, instance_ids: List[int]) -> Dict[int, Dict[str, Any]]:
        """批量获取工作流状态（性能优化）"""
        cache_key = self._get_cache_key("batch_status", tuple(sorted(instance_ids)))
        cached_result = self._get_cache(cache_key)
        if cached_result:
            return cached_result
        
        try:
            # 批量查询实例
            stmt = select(WorkflowInstance).where(
                WorkflowInstance.id.in_(instance_ids)
            )
            result = await self.db.execute(stmt)
            instances = result.scalars().all()
            
            # 批量查询当前任务
            task_stmt = select(WorkflowTask).where(
                and_(
                    WorkflowTask.instance_id.in_(instance_ids),
                    WorkflowTask.status == "assigned"
                )
            ).order_by(WorkflowTask.assigned_time.desc())
            task_result = await self.db.execute(task_stmt)
            tasks = task_result.scalars().all()
            
            # 构建返回结果
            status_dict = {}
            for instance in instances:
                # 找到对应的当前任务
                current_task = next(
                    (task for task in tasks if task.instance_id == instance.id), 
                    None
                )
                
                status_dict[instance.id] = {
                    "instance_code": instance.instance_code,
                    "status": instance.status,
                    "current_node": instance.current_node,
                    "current_task": {
                        "task_code": current_task.task_code,
                        "node_name": current_task.node_name,
                        "assignee": current_task.assignee_name,
                        "due_time": current_task.due_time
                    } if current_task else None,
                    "initiator": instance.initiator_name,
                    "start_time": instance.start_time,
                    "end_time": instance.end_time,
                    "priority": instance.priority
                }
            
            # 缓存结果
            self._set_cache(cache_key, status_dict)
            return status_dict
            
        except Exception as e:
            print(f"批量获取工作流状态失败: {e}")
            return {}
    
    async def get_workflow_statistics_optimized(self, template_id: Optional[int] = None) -> Dict[str, Any]:
        """优化的统计信息查询（使用聚合查询）"""
        cache_key = self._get_cache_key("stats", template_id or "all")
        cached_result = self._get_cache(cache_key)
        if cached_result:
            return cached_result
        
        try:
            # 构建过滤条件
            instance_filter = []
            task_filter = []
            
            if template_id:
                instance_filter.append(WorkflowInstance.template_id == template_id)
                task_filter.append(WorkflowTask.template_id == template_id)
            
            # 实例统计
            instance_stats = await self.db.execute(
                select(
                    func.count(WorkflowInstance.id).label('total_instances'),
                    func.sum(func.if_(WorkflowInstance.status == 'pending', 1, 0)).label('pending_instances'),
                    func.sum(func.if_(WorkflowInstance.status == 'completed', 1, 0)).label('completed_instances'),
                    func.sum(func.if_(WorkflowInstance.status == 'rejected', 1, 0)).label('rejected_instances')
                ).where(and_(*instance_filter))
            )
            
            # 任务统计
            task_stats = await self.db.execute(
                select(
                    func.count(WorkflowTask.id).label('total_tasks'),
                    func.sum(func.if_(WorkflowTask.status == 'assigned', 1, 0)).label('assigned_tasks'),
                    func.sum(func.if_(WorkflowTask.status == 'completed', 1, 0)).label('completed_tasks'),
                    func.sum(func.if_(and_(WorkflowTask.status == 'assigned', WorkflowTask.due_time < datetime.now()), 1, 0)).label('overdue_tasks')
                ).where(and_(*task_filter))
            )
            
            # 模板统计
            template_stats = await self.db.execute(
                select(
                    func.count(WorkflowTemplate.id).label('total_templates'),
                    func.sum(func.if_(WorkflowTemplate.is_active == True, 1, 0)).label('active_templates')
                )
            )
            
            instance_row = instance_stats.fetchone()
            task_row = task_stats.fetchone()
            template_row = template_stats.fetchone()
            
            statistics = {
                "total_templates": template_row.total_templates or 0,
                "active_templates": template_row.active_templates or 0,
                "total_instances": instance_row.total_instances or 0,
                "pending_instances": instance_row.pending_instances or 0,
                "completed_instances": instance_row.completed_instances or 0,
                "rejected_instances": instance_row.rejected_instances or 0,
                "total_tasks": task_row.total_tasks or 0,
                "assigned_tasks": task_row.assigned_tasks or 0,
                "completed_tasks": task_row.completed_tasks or 0,
                "overdue_tasks": task_row.overdue_tasks or 0,
                "average_completion_time": 0.0,  # 需要更复杂的计算
                "efficiency_rate": 0.0  # 需要更复杂的计算
            }
            
            # 缓存结果
            self._set_cache(cache_key, statistics)
            return statistics
            
        except Exception as e:
            print(f"获取统计信息失败: {e}")
            return {}
    
    async def cleanup_cache(self):
        """清理过期缓存"""
        current_time = time.time()
        expired_keys = [
            key for key, (cache_time, _) in self._cache.items()
            if current_time - cache_time >= self._cache_ttl
        ]
        for key in expired_keys:
            del self._cache[key]
        return len(expired_keys)
    
    async def create_workflow_template(self, template_data: Dict[str, Any]) -> WorkflowTemplate:
        """创建工作流模板"""
        template_code = f"WF_{datetime.now().strftime('%Y%m%d')}_{str(uuid.uuid4())[:8]}"
        
        template = WorkflowTemplate(
            template_code=template_code,
            name=template_data.get('name'),
            description=template_data.get('description'),
            definition=template_data.get('definition'),
            approval_mode=template_data.get('approval_mode', 'serial'),
            creator=template_data.get('creator'),
            creator_name=template_data.get('creator_name'),
            category=template_data.get('category'),
            tags=template_data.get('tags'),
            form_config=template_data.get('form_config', {})
        )
        
        self.db.add(template)
        await self.db.commit()
        await self.db.refresh(template)
        
        return template
    
    async def activate_workflow_template(self, template_id: int) -> bool:
        """激活工作流模板"""
        stmt = update(WorkflowTemplate).where(
            WorkflowTemplate.id == template_id
        ).values(is_active=True)
        
        result = await self.db.execute(stmt)
        await self.db.commit()
        return result.rowcount > 0
    
    async def start_workflow_instance(self, template_id: int, initiator_id: int, 
                                    initiator_name: str, form_data: Dict[str, Any],
                                    priority: int = 0) -> WorkflowInstance:
        """启动工作流实例"""
        # 获取模板
        template = await self.db.get(WorkflowTemplate, template_id)
        if not template or not template.is_active:
            raise ValueError("工作流模板不存在或未激活")
        
        instance_code = f"WI_{datetime.now().strftime('%Y%m%d')}_{str(uuid.uuid4())[:8]}"
        
        instance = WorkflowInstance(
            instance_code=instance_code,
            template_id=template_id,
            template_code=template.template_code,
            form_data=form_data,
            current_node="start",
            status="pending",
            initiator=initiator_id,
            initiator_name=initiator_name,
            priority=priority,
            context={"variables": {}, "history": []}
        )
        
        self.db.add(instance)
        await self.db.commit()
        await self.db.refresh(instance)
        
        # 启动第一个任务
        await self._create_initial_tasks(instance, template.definition)
        
        return instance
    
    async def _create_initial_tasks(self, instance: WorkflowInstance, definition: Optional[Dict[str, Any]]):
        """创建初始任务"""
        if not definition or "nodes" not in definition:
            return
        
        # 查找起始节点
        start_node = None
        for node in definition["nodes"]:
            if node.get("type") == "start":
                start_node = node
                break
        
        if not start_node:
            return
        
        # 创建首个审批任务
        await self._create_task_from_node(instance, start_node)
    
    async def _create_task_from_node(self, instance: WorkflowInstance, node: Dict[str, Any]):
        """从节点创建任务"""
        task_code = f"WT_{datetime.now().strftime('%Y%m%d')}_{str(uuid.uuid4())[:8]}"
        
        # 根据分配规则确定执行人
        assignee = await self._determine_assignee(instance.template_id, node.get("id"))
        
        task = WorkflowTask(
            task_code=task_code,
            instance_id=instance.id,
            template_id=instance.template_id,
            node_id=node.get("id"),
            node_name=node.get("name", ""),
            assignee=assignee.get("user_id") if assignee else None,
            assignee_name=assignee.get("user_name") if assignee else "",
            status="assigned",
            priority=instance.priority,
            due_time=datetime.now() + timedelta(hours=node.get("timeout_hours", 24))
        )
        
        self.db.add(task)
        await self.db.commit()
        
        # 更新实例当前节点
        stmt = update(WorkflowInstance).where(
            WorkflowInstance.id == instance.id
        ).values(current_node=node.get("id"))
        
        await self.db.execute(stmt)
        await self.db.commit()
    
    async def _determine_assignee(self, template_id: int, node_id: str) -> Optional[Dict[str, Any]]:
        """确定任务执行人"""
        # 查询分配规则
        stmt = select(WorkflowTaskAssignment).where(
            and_(
                WorkflowTaskAssignment.template_id == template_id,
                WorkflowTaskAssignment.node_id == node_id,
                WorkflowTaskAssignment.is_active == True
            )
        ).order_by(WorkflowTaskAssignment.priority.desc())
        
        result = await self.db.execute(stmt)
        assignments = result.scalars().all()
        
        for assignment in assignments:
            if assignment.assignment_type == "user":
                return {"user_id": int(assignment.assignment_value), "user_name": "指定用户"}
            elif assignment.assignment_type == "rule":
                # 这里应该解析规则表达式，返回匹配的用户
                pass
        
        return None
    
    async def process_task(self, task_id: int, operator_id: int, operator_name: str,
                          action: str, comments: str = "", attachments: List[Dict] = None) -> bool:
        """处理任务"""
        # 获取任务
        stmt = select(WorkflowTask).where(WorkflowTask.id == task_id)
        result = await self.db.execute(stmt)
        task = result.scalar_one_or_none()
        
        if not task or task.status != "assigned":
            return False
        
        # 更新任务状态
        stmt = update(WorkflowTask).where(
            WorkflowTask.id == task_id
        ).values(
            status="completed",
            action=action,
            comments=comments,
            processed_time=datetime.now(),
            assignee=operator_id,
            assignee_name=operator_name,
            attachments=attachments or []
        )
        
        await self.db.execute(stmt)
        await self.db.commit()
        
        # 记录历史
        await self._create_history_record(task, action, comments)
        
        # 更新工作流实例
        await self._update_instance_after_task(task, action)
        
        return True
    
    async def _create_history_record(self, task: WorkflowTask, action: str, comments: str):
        """创建历史记录"""
        history = WorkflowHistory(
            instance_id=task.instance_id,
            task_id=task.id,
            node_id=task.node_id,
            node_name=task.node_name,
            operator=task.assignee,
            operator_name=task.assignee_name,
            action=action,
            from_status="assigned",
            to_status="completed",
            comments=comments
        )
        
        self.db.add(history)
        await self.db.commit()
    
    async def _update_instance_after_task(self, task: WorkflowTask, action: str):
        """任务完成后更新实例"""
        if action == "approve":
            # 批准，继续下一个节点
            await self._move_to_next_node(task.instance_id, task)
        elif action == "reject":
            # 拒绝，结束流程
            stmt = update(WorkflowInstance).where(
                WorkflowInstance.id == task.instance_id
            ).values(
                status="rejected",
                end_time=datetime.now()
            )
            
            await self.db.execute(stmt)
            await self.db.commit()
    
    async def _move_to_next_node(self, instance_id: int, completed_task: WorkflowTask):
        """移动到下一个节点"""
        # 获取实例
        stmt = select(WorkflowInstance).where(WorkflowInstance.id == instance_id)
        result = await self.db.execute(stmt)
        instance = result.scalar_one_or_none()
        
        if not instance:
            return
        
        # 获取模板
        template = await self.db.get(WorkflowTemplate, instance.template_id)
        if not template or not template.definition:
            return
        
        # 查找下一个节点
        next_node = await self._find_next_node(template.definition, completed_task.node_id)
        
        if next_node:
            await self._create_task_from_node(instance, next_node)
            
            # 更新实例状态
            stmt = update(WorkflowInstance).where(
                WorkflowInstance.id == instance_id
            ).values(status="processing")
            
            await self.db.execute(stmt)
            await self.db.commit()
        else:
            # 没有下一个节点，流程完成
            stmt = update(WorkflowInstance).where(
                WorkflowInstance.id == instance_id
            ).values(
                status="completed",
                end_time=datetime.now()
            )
            
            await self.db.execute(stmt)
            await self.db.commit()
    
    async def _find_next_node(self, definition: Dict[str, Any], current_node_id: str) -> Optional[Dict[str, Any]]:
        """查找下一个节点"""
        # 这里应该根据流程定义和当前节点找到下一个节点
        # 简化实现：查找类型为"approval"的下一个节点
        nodes = definition.get("nodes", [])
        for node in nodes:
            if node.get("type") == "approval":
                return node
        return None
    
    async def get_workflow_status(self, instance_id: int) -> Dict[str, Any]:
        """获取工作流状态"""
        # 获取实例
        stmt = select(WorkflowInstance).where(WorkflowInstance.id == instance_id)
        result = await self.db.execute(stmt)
        instance = result.scalar_one_or_none()
        
        if not instance:
            return {}
        
        # 获取当前任务
        stmt = select(WorkflowTask).where(
            and_(
                WorkflowTask.instance_id == instance_id,
                WorkflowTask.status == "assigned"
            )
        ).order_by(WorkflowTask.assigned_time.desc())
        
        result = await self.db.execute(stmt)
        current_task = result.scalar_one_or_none()
        
        return {
            "instance_code": instance.instance_code,
            "status": instance.status,
            "current_node": instance.current_node,
            "current_task": {
                "task_code": current_task.task_code,
                "node_name": current_task.node_name,
                "assignee": current_task.assignee_name,
                "due_time": current_task.due_time
            } if current_task else None,
            "initiator": instance.initiator_name,
            "start_time": instance.start_time,
            "end_time": instance.end_time,
            "priority": instance.priority
        }
    
    async def check_overdue_tasks(self) -> List[int]:
        """检查逾期任务并返回需要提醒的任务ID列表"""
        try:
            # 查找逾期任务
            stmt = select(WorkflowTask.id).where(
                and_(
                    WorkflowTask.status == "assigned",
                    WorkflowTask.due_time < datetime.now()
                )
            )
            result = await self.db.execute(stmt)
            overdue_task_ids = [row[0] for row in result.fetchall()]
            
            # 发送逾期提醒
            notification_manager = WorkflowNotificationManager(self.db)
            for task_id in overdue_task_ids:
                await notification_manager.send_task_reminder(task_id)
            
            return overdue_task_ids
        except Exception as e:
            print(f"检查逾期任务失败: {e}")
            return []
    
    async def reassign_overdue_tasks(self, admin_id: int, auto_reassign: bool = False) -> bool:
        """处理逾期任务（重新分配或自动完成）"""
        try:
            overdue_task_ids = await self.check_overdue_tasks()
            
            for task_id in overdue_task_ids:
                if auto_reassign:
                    # 自动重新分配给管理员或默认处理人
                    await self.reassign_task(
                        task_id=task_id,
                        new_assignee_id=admin_id,
                        new_assignee_name="系统自动分配",
                        operator_id=admin_id
                    )
                else:
                    # 标记为逾期状态（可以添加新的逾期状态）
                    stmt = update(WorkflowTask).where(
                        WorkflowTask.id == task_id
                    ).values(
                        status="overdue",
                        comments="系统检测到任务已逾期"
                    )
                    await self.db.execute(stmt)
                    await self.db.commit()
            
            return True
        except Exception as e:
            print(f"处理逾期任务失败: {e}")
            return False
    
    async def reassign_task(self, task_id: int, new_assignee_id: int, new_assignee_name: str,
                           operator_id: int) -> bool:
        """重新分配任务"""
        try:
            # 获取任务
            stmt = select(WorkflowTask).where(WorkflowTask.id == task_id)
            result = await self.db.execute(stmt)
            task = result.scalar_one_or_none()
            
            if not task:
                return False
            
            # 更新任务
            stmt = update(WorkflowTask).where(
                WorkflowTask.id == task_id
            ).values(
                assignee=new_assignee_id,
                assignee_name=new_assignee_name,
                status="assigned",
                assigned_time=datetime.now()
            )
            
            await self.db.execute(stmt)
            await self.db.commit()
            
            # 记录历史
            await self._create_history_record(task, "reassign", f"重新分配给 {new_assignee_name}")
            
            return True
        except Exception as e:
            print(f"重新分配任务失败: {e}")
            return False


class WorkflowRuleEngine:
    """自动化规则引擎"""
    
    def __init__(self, db_session: AsyncSession):
        self.db = db_session
    
    async def evaluate_conditions(self, template_id: int, form_data: Dict[str, Any]) -> List[Dict[str, Any]]:
        """评估条件并返回匹配的规则"""
        stmt = select(WorkflowRule).where(
            and_(
                WorkflowRule.template_id == template_id,
                WorkflowRule.rule_type == "condition",
                WorkflowRule.is_active == True
            )
        ).order_by(WorkflowRule.priority.desc())
        
        result = await self.db.execute(stmt)
        rules = result.scalars().all()
        
        matched_rules = []
        for rule in rules:
            if await self._evaluate_expression(rule.condition_expression, form_data):
                matched_rules.append({
                    "rule_id": rule.id,
                    "action_expression": rule.action_expression,
                    "priority": rule.priority
                })
        
        return matched_rules
    
    async def _evaluate_expression(self, expression: str, context: Dict[str, Any]) -> bool:
        """安全评估条件表达式"""
        # 使用安全的表达式解析，避免代码注入风险
        allowed_functions = {
            'and': lambda x, y: bool(x and y),
            'or': lambda x, y: bool(x or y),
            'not': lambda x: not bool(x),
            'len': len,
            'str': str,
            'int': int,
            'float': float,
            'bool': bool
        }
        
        # 安全的变量环境
        safe_globals = {'__builtins__': {}}
        safe_locals = context.copy()
        safe_locals.update(allowed_functions)
        
        # 支持简单的比较操作符
        expression = expression.replace('==', ' == ').replace('!=', ' != ')
        expression = expression.replace('>=', ' >= ').replace('<=', ' <= ')
        expression = expression.replace('>', ' > ').replace('<', ' < ')
        
        # 限制表达式长度防止DOS攻击
        if len(expression) > 1000:
            return False
            
        try:
            result = eval(expression, safe_globals, safe_locals)
            return bool(result)
        except (NameError, SyntaxError, TypeError, ZeroDivisionError):
            return False
    
    async def execute_actions(self, action_expressions: List[str], context: Dict[str, Any]) -> List[Any]:
        """执行动作表达式"""
        results = []
        for expression in action_expressions:
            try:
                result = eval(expression, {"__builtins__": {}}, context)
                results.append(result)
            except Exception as e:
                results.append({"error": str(e)})
        return results


class WorkflowNotificationManager:
    """工作流通知管理器"""
    
    def __init__(self, db_session: AsyncSession):
        self.db = db_session
    
    async def send_task_notification(self, task_id: int, notification_type: str = "task_assigned"):
        """发送任务通知"""
        try:
            # 获取任务信息
            stmt = select(WorkflowTask).where(WorkflowTask.id == task_id)
            result = await self.db.execute(stmt)
            task = result.scalar_one_or_none()
            
            if not task:
                return
            
            # 创建通知记录
            notification_code = f"NOT_{datetime.now().strftime('%Y%m%d')}_{task_id}"
            notification = WorkflowNotification(
                instance_id=task.instance_id,
                task_id=task.id,
                recipient=task.assignee,
                recipient_name=task.assignee_name,
                notification_type=notification_type,
                channel="websocket",  # 默认使用WebSocket
                title=self._get_notification_title(notification_type, task),
                content=self._get_notification_content(notification_type, task),
                status="pending"
            )
            
            self.db.add(notification)
            await self.db.commit()
            
            # 实际发送通知（这里可以实现邮件、WebSocket等）
            await self._send_notification(notification)
            
        except Exception as e:
            print(f"发送任务通知失败: {e}")
    
    async def send_workflow_completion_notification(self, instance_id: int):
        """发送工作流完成通知"""
        try:
            stmt = select(WorkflowInstance).where(WorkflowInstance.id == instance_id)
            result = await self.db.execute(stmt)
            instance = result.scalar_one_or_none()
            
            if instance:
                print(f"工作流完成通知: 实例 {instance.instance_code} 已完成")
                # TODO: 实现实际的邮件/WebSocket通知发送
                
        except Exception as e:
            print(f"发送工作流完成通知失败: {e}")
    
    async def send_task_reminder(self, task_id: int):
        """发送任务提醒（超时提醒）"""
        try:
            stmt = select(WorkflowTask).where(WorkflowTask.id == task_id)
            result = await self.db.execute(stmt)
            task = result.scalar_one_or_none()
            
            if task and task.due_time and task.due_time < datetime.now() and task.status == "assigned":
                await self.send_task_notification(task_id, "task_overdue")
                
        except Exception as e:
            print(f"发送任务提醒失败: {e}")
    
    def _get_notification_title(self, notification_type: str, task: WorkflowTask) -> str:
        """获取通知标题"""
        titles = {
            "task_assigned": f"新任务：{task.node_name}",
            "task_overdue": f"任务逾期提醒：{task.node_name}",
            "task_completed": f"任务已完成：{task.node_name}"
        }
        return titles.get(notification_type, "工作流通知")
    
    def _get_notification_content(self, notification_type: str, task: WorkflowTask) -> str:
        """获取通知内容"""
        contents = {
            "task_assigned": f"您有一个新的审批任务需要处理：{task.node_name}。请在{task.due_time.strftime('%Y-%m-%d %H:%M')}前处理。",
            "task_overdue": f"您的任务 {task.node_name} 已逾期，请尽快处理。",
            "task_completed": f"您的任务 {task.node_name} 已处理完成。"
        }
        return contents.get(notification_type, "您有新的工作流通知")
    
    async def _send_notification(self, notification: WorkflowNotification):
        """实际发送通知"""
        # 这里可以实现具体的通知发送逻辑
        # 1. WebSocket推送
        # 2. 邮件发送
        # 3. 短信发送
        print(f"发送通知: {notification.title} -> {notification.recipient_name}")
        
        # 更新通知状态
        notification.status = "sent"
        notification.sent_time = datetime.now()
        await self.db.commit()
