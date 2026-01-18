import unittest
from unittest.mock import Mock, AsyncMock
from datetime import datetime, timedelta
import json
import asyncio

from app.api.workflow.engine import WorkflowEngine, WorkflowRuleEngine, WorkflowNotificationManager
from app.api.workflow.models import WorkflowTemplate, WorkflowInstance, WorkflowTask


class TestWorkflowEngine(unittest.TestCase):
    """工作流引擎核心功能测试"""
    
    def setUp(self):
        """测试初始化"""
        self.mock_db = Mock()
        self.engine = WorkflowEngine(self.mock_db)
    
    def test_cache_key_generation(self):
        """测试缓存键生成"""
        cache_key = self.engine._get_cache_key("test", 1, "value")
        self.assertEqual(cache_key, "test:1:value")
    
    def test_cache_validation(self):
        """测试缓存有效性验证"""
        # 测试空缓存
        self.assertFalse(self.engine._is_cache_valid("nonexistent"))
        
        # 测试有效缓存
        self.engine._set_cache("test", {"data": "value"})
        self.assertTrue(self.engine._is_cache_valid("test"))
        
        # 测试过期缓存（需要等待）
        import time
        old_cache_ttl = self.engine._cache_ttl
        self.engine._cache_ttl = 0.1  # 100ms过期
        self.engine._set_cache("expire_test", {"data": "value"})
        time.sleep(0.2)  # 等待过期
        self.assertFalse(self.engine._is_cache_valid("expire_test"))
        self.engine._cache_ttl = old_cache_ttl
    
    def test_get_cache(self):
        """测试获取缓存"""
        test_data = {"result": "test_value"}
        self.engine._set_cache("test", test_data)
        result = self.engine._get_cache("test")
        self.assertEqual(result, test_data)


class TestWorkflowRuleEngine(unittest.TestCase):
    """工作流规则引擎测试"""
    
    def setUp(self):
        """测试初始化"""
        self.mock_db = Mock()
        self.rule_engine = WorkflowRuleEngine(self.mock_db)
    
    def test_evaluate_simple_expression(self):
        """测试简单表达式评估"""
        context = {"amount": 1000, "department": "技术部"}
        
        # 测试等于条件
        result = asyncio.run(self.rule_engine._evaluate_expression("amount == 1000", context))
        self.assertTrue(result)
        
        # 测试大于条件
        result = asyncio.run(self.rule_engine._evaluate_expression("amount > 500", context))
        self.assertTrue(result)
        
        # 测试字符串条件
        result = asyncio.run(self.rule_engine._evaluate_expression('department == "技术部"', context))
        self.assertTrue(result)
        
        # 测试复合条件
        result = asyncio.run(self.rule_engine._evaluate_expression("amount > 500 and department == '技术部'", context))
        self.assertTrue(result)
    
    def test_evaluate_invalid_expression(self):
        """测试无效表达式处理"""
        context = {"amount": 100}
        
        # 测试语法错误
        result = asyncio.run(self.rule_engine._evaluate_expression("amount ==", context))
        self.assertFalse(result)
        
        # 测试未定义的变量
        result = asyncio.run(self.rule_engine._evaluate_expression("unknown_var == 1", context))
        self.assertFalse(result)
        
        # 测试除零错误
        result = asyncio.run(self.rule_engine._evaluate_expression("1 / 0 == 1", context))
        self.assertFalse(result)
    
    def test_expression_security(self):
        """测试表达式安全性"""
        context = {"amount": 100}
        
        # 测试危险函数调用
        dangerous_expressions = [
            "__import__('os').system('rm -rf /')",
            "eval('print(\"hack\")')",
            "exec('import os')",
            "len([1,2,3]) > 10 and __import__('sys')"
        ]
        
        for expr in dangerous_expressions:
            result = asyncio.run(self.rule_engine._evaluate_expression(expr, context))
            self.assertFalse(result, f"表达式 {expr} 应该被阻止")


class TestWorkflowNotificationManager(unittest.TestCase):
    """工作流通知管理器测试"""
    
    def setUp(self):
        """测试初始化"""
        self.mock_db = Mock()
        self.notification_manager = WorkflowNotificationManager(self.mock_db)
    
    def test_notification_title_generation(self):
        """测试通知标题生成"""
        # 创建模拟任务
        mock_task = Mock()
        mock_task.node_name = "测试审批节点"
        
        # 测试不同通知类型的标题
        titles = {
            "task_assigned": self.notification_manager._get_notification_title("task_assigned", mock_task),
            "task_overdue": self.notification_manager._get_notification_title("task_overdue", mock_task),
            "task_completed": self.notification_manager._get_notification_title("task_completed", mock_task)
        }
        
        self.assertEqual(titles["task_assigned"], "新任务：测试审批节点")
        self.assertEqual(titles["task_overdue"], "任务逾期提醒：测试审批节点")
        self.assertEqual(titles["task_completed"], "任务已完成：测试审批节点")
    
    def test_notification_content_generation(self):
        """测试通知内容生成"""
        # 创建模拟任务
        mock_task = Mock()
        mock_task.node_name = "测试审批节点"
        mock_task.due_time = datetime.now() + timedelta(hours=24)
        
        # 测试不同通知类型的内容
        content = self.notification_manager._get_notification_content("task_assigned", mock_task)
        
        self.assertIn("测试审批节点", content)
        self.assertIn("请在", content)
        self.assertIn("前处理", content)


class TestWorkflowIntegration(unittest.TestCase):
    """工作流集成测试"""
    
    def setUp(self):
        """测试初始化"""
        self.mock_db = Mock()
        self.workflow_engine = WorkflowEngine(self.mock_db)
        self.rule_engine = WorkflowRuleEngine(self.mock_db)
        self.notification_manager = WorkflowNotificationManager(self.mock_db)
    
    def test_workflow_status_batch_processing(self):
        """测试批量工作流状态处理"""
        # 模拟批量查询结果
        mock_instances = [
            Mock(id=1, instance_code="WI001", status="pending", current_node="approval1"),
            Mock(id=2, instance_code="WI002", status="processing", current_node="approval2")
        ]
        
        mock_tasks = [
            Mock(id=1, instance_id=1, task_code="T001", node_name="一级审批", assignee_name="用户A"),
            Mock(id=2, instance_id=2, task_code="T002", node_name="二级审批", assignee_name="用户B")
        ]
        
        # 测试批量状态获取
        status_dict = {}
        for instance in mock_instances:
            current_task = next((t for t in mock_tasks if t.instance_id == instance.id), None)
            status_dict[instance.id] = {
                "instance_code": instance.instance_code,
                "status": instance.status,
                "current_node": instance.current_node,
                "current_task": {
                    "task_code": current_task.task_code if current_task else None,
                    "node_name": current_task.node_name if current_task else None,
                    "assignee": current_task.assignee_name if current_task else None
                }
            }
        
        # 验证结果
        self.assertEqual(len(status_dict), 2)
        self.assertEqual(status_dict[1]["status"], "pending")
        self.assertEqual(status_dict[2]["status"], "processing")
        self.assertIsNotNone(status_dict[1]["current_task"]["task_code"])
        self.assertIsNotNone(status_dict[2]["current_task"]["task_code"])
    
    def test_overdue_task_detection(self):
        """测试逾期任务检测"""
        # 创建已过期的任务
        overdue_task = Mock()
        overdue_task.id = 1
        overdue_task.due_time = datetime.now() - timedelta(hours=1)  # 1小时前到期
        overdue_task.status = "assigned"
        
        # 创建未过期的任务
        valid_task = Mock()
        valid_task.id = 2
        valid_task.due_time = datetime.now() + timedelta(hours=1)  # 1小时后到期
        valid_task.status = "assigned"
        
        # 模拟数据库查询结果
        overdue_tasks = [1]  # 模拟查询到的逾期任务ID
        
        # 测试逾期检查逻辑
        def check_overdue(task):
            return task.due_time < datetime.now() and task.status == "assigned"
        
        self.assertTrue(check_overdue(overdue_task))
        self.assertFalse(check_overdue(valid_task))


if __name__ == "__main__":
    unittest.main()