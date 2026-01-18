import pytest
import asyncio
from typing import AsyncGenerator
from sqlalchemy.ext.asyncio import AsyncSession, create_async_engine, AsyncEngine
from sqlalchemy.orm import sessionmaker
from sqlalchemy import event
from fastapi.testclient import TestClient
import os
from datetime import datetime

from app.api.models import Base
from app.api.workflow.models import (
    WorkflowTemplate, WorkflowInstance, WorkflowTask,
    WorkflowHistory, WorkflowRule, WorkflowTaskAssignment,
    WorkflowNotification, WorkflowAuditLog
)
from app.api.workflow.engine import WorkflowEngine, WorkflowRuleEngine, WorkflowNotificationManager
from app.settings import settings


@pytest.fixture(scope="session")
def event_loop():
    """创建事件循环用于测试"""
    loop = asyncio.new_event_loop()
    yield loop
    loop.close()


@pytest.fixture
async def test_db():
    """创建测试数据库连接"""
    # 使用SQLite进行测试，避免影响生产数据库
    test_database_url = "sqlite+aiosqlite:///:memory:"
    
    engine = create_async_engine(
        test_database_url,
        echo=False,
        future=True
    )
    
    # 创建所有表
    async with engine.begin() as conn:
        await conn.run_sync(Base.metadata.create_all)
    
    async_session = sessionmaker(
        engine, class_=AsyncSession, expire_on_commit=False
    )
    
    async with async_session() as session:
        yield session
    
    await engine.dispose()


@pytest.fixture
async def workflow_engine(test_db: AsyncSession):
    """创建工作流引擎实例"""
    return WorkflowEngine(test_db)


@pytest.fixture
async def rule_engine(test_db: AsyncSession):
    """创建规则引擎实例"""
    return WorkflowRuleEngine(test_db)


@pytest.fixture
async def notification_manager(test_db: AsyncSession):
    """创建通知管理器实例"""
    return WorkflowNotificationManager(test_db)


@pytest.fixture
def mock_user():
    """模拟用户数据"""
    return {
        "id": 1,
        "name": "测试用户",
        "role": "user",
        "username": "test_user"
    }


@pytest.fixture
def mock_admin():
    """模拟管理员用户数据"""
    return {
        "id": 2,
        "name": "测试管理员",
        "role": "admin", 
        "username": "test_admin"
    }


@pytest.fixture
def sample_workflow_template():
    """示例工作流模板数据"""
    return {
        "name": "测试审批流程",
        "description": "用于测试的简单审批流程",
        "definition": {
            "nodes": [
                {
                    "id": "start",
                    "type": "start",
                    "name": "开始节点",
                    "next": "approval1"
                },
                {
                    "id": "approval1",
                    "type": "approval",
                    "name": "一级审批",
                    "assignee_type": "user",
                    "assignee_value": "1",
                    "timeout_hours": 24,
                    "next": "approval2"
                },
                {
                    "id": "approval2", 
                    "type": "approval",
                    "name": "二级审批",
                    "assignee_type": "user",
                    "assignee_value": "2",
                    "timeout_hours": 48,
                    "next": "end"
                },
                {
                    "id": "end",
                    "type": "end", 
                    "name": "结束节点"
                }
            ]
        },
        "approval_mode": "serial",
        "category": "测试",
        "tags": "test,approval",
        "form_config": {}
    }


@pytest.fixture
def sample_form_data():
    """示例表单数据"""
    return {
        "applicant_name": "张三",
        "department": "技术部", 
        "request_type": "设备采购",
        "amount": 5000,
        "description": "购买办公电脑一台",
        "urgency": "普通"
    }


@pytest.fixture
async def test_template(workflow_engine: WorkflowEngine, mock_user, sample_workflow_template):
    """创建测试用工作流模板"""
    template_data = sample_workflow_template.copy()
    template_data.update({
        "creator": mock_user["id"],
        "creator_name": mock_user["name"]
    })
    
    template = await workflow_engine.create_workflow_template(template_data)
    await workflow_engine.activate_workflow_template(template.id)
    return template


@pytest.fixture
async def test_instance(workflow_engine: WorkflowEngine, test_template, mock_user, sample_form_data):
    """创建测试用工作流实例"""
    instance = await workflow_engine.start_workflow_instance(
        template_id=test_template.id,
        initiator_id=mock_user["id"],
        initiator_name=mock_user["name"],
        form_data=sample_form_data,
        priority=1
    )
    return instance