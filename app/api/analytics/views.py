import secrets
import uuid
import os
import json
from typing import List, Optional, Dict, Any
from datetime import datetime, timedelta
from sqlalchemy import select, func, and_, or_, desc
from fastapi import APIRouter, Depends, Query, Body, Security, BackgroundTasks, HTTPException
from fastapi.responses import FileResponse, JSONResponse

from common.response import ErrCode, response_ok, response_err
from common.pagation import PageNumberPagination
from app.extensions import get_db, AsyncSession
from app.utils.logger import logger
from app.api.user.models import User
from app.api.user.auth import get_current_active_user
from .schemas import (
    FormDataCreate, FormDataResponse,
    UserBehaviorCreate, UserBehaviorResponse,
    AnalyticsOverview, VisitStats, BehaviorStats,
    ExportRequest, ExportTaskCreate, ExportTaskResponse
)
from .models import FormData, UserBehavior, ExportTask
from .tasks import generate_pdf_content


router = APIRouter()


@router.post('/data/collect', summary='收集表单数据', description='自动收集表单提交数据')
async def collect_form_data(
    background_tasks: BackgroundTasks,
    args: FormDataCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Security(get_current_active_user, scopes=['user'])
):
    """收集表单数据"""
    try:
        form_data = FormData(
            tempcode=args.tempcode,
            data=args.data,
            submitter=args.submitter or current_user.id,
            submitter_name=args.submitter_name or current_user.name,
            ip_addr=args.ip_addr,
            user_agent=args.user_agent,
            submit_time=datetime.now(),
            is_valid=True,
            remark=args.remark
        )
        
        db.add(form_data)
        await db.flush()
        await db.commit()
        
        return response_ok(
            data=str(form_data.id),
            message="数据收集成功"
        )
        
    except Exception as e:
        logger.error(f"数据收集失败: {str(e)}")
        return response_err(ErrCode.COMMON_INTERNAL_ERR, "数据收集失败")


@router.post('/behavior/track', summary='追踪用户行为', description='记录用户行为数据')
async def track_user_behavior(
    args: UserBehaviorCreate,
    db: AsyncSession = Depends(get_db),
    current_user: User = Security(get_current_active_user, scopes=['user'])
):
    """追踪用户行为"""
    try:
        behavior = UserBehavior(
            user_id=args.user_id or current_user.id,
            username=args.username or current_user.name,
            tempcode=args.tempcode,
            behavior_type=args.behavior_type,
            ip_addr=args.ip_addr,
            user_agent=args.user_agent,
            session_id=args.session_id,
            duration=args.duration,
            referer=args.referer,
            created_at=datetime.now()
        )
        
        db.add(behavior)
        await db.flush()
        await db.commit()
        
        return response_ok(
            data=str(behavior.id),
            message="行为追踪成功"
        )
        
    except Exception as e:
        logger.error(f"行为追踪失败: {str(e)}")
        return response_err(ErrCode.COMMON_INTERNAL_ERR, "行为追踪失败")


@router.get('/overview', summary='数据概览', description='获取实时数据概览')
async def get_analytics_overview(
    tempcode: Optional[str] = Query(None, description="模板编码"),
    current_user: User = Security(get_current_active_user, scopes=['user']),
    db: AsyncSession = Depends(get_db)
):
    """获取数据概览"""
    try:
        today = datetime.now().date()
        today_start = datetime.combine(today, datetime.min.time())
        today_end = datetime.combine(today, datetime.max.time())
        
        conditions = []
        if tempcode:
            conditions.append(UserBehavior.tempcode == tempcode)
        
        # 总访问量
        visit_count_query = select(func.count(UserBehavior.id)).where(
            and_(
                UserBehavior.created_at >= today_start,
                UserBehavior.created_at <= today_end,
                *conditions
            )
        )
        total_visits = await db.scalar(visit_count_query) or 0
        
        # 总提交量
        submit_conditions = [FormData.is_valid == True]
        if tempcode:
            submit_conditions.append(FormData.tempcode == tempcode)
            
        submit_count_query = select(func.count(FormData.id)).where(
            and_(
                FormData.submit_time >= today_start,
                FormData.submit_time <= today_end,
                *submit_conditions
            )
        )
        total_submissions = await db.scalar(submit_count_query) or 0
        
        # 独立用户数
        unique_users_query = select(func.count(func.distinct(UserBehavior.user_id))).where(
            and_(
                UserBehavior.created_at >= today_start,
                UserBehavior.created_at <= today_end,
                *conditions
            )
        )
        unique_users = await db.scalar(unique_users_query) or 0
        
        # 平均停留时长
        duration_query = select(func.avg(UserBehavior.duration)).where(
            and_(
                UserBehavior.created_at >= today_start,
                UserBehavior.created_at <= today_end,
                UserBehavior.duration > 0,
                *conditions
            )
        )
        avg_duration = await db.scalar(duration_query) or 0.0
        
        # 转化率
        conversion_rate = (total_submissions / total_visits * 100) if total_visits > 0 else 0.0
        
        overview = {
            "total_visits": total_visits,
            "total_submissions": total_submissions,
            "unique_users": unique_users,
            "avg_duration": round(float(avg_duration), 2),
            "conversion_rate": round(conversion_rate, 2),
            "date": today.strftime('%Y-%m-%d')
        }
        
        return response_ok(data=overview)
        
    except Exception as e:
        logger.error(f"获取数据概览失败: {str(e)}")
        return response_err(ErrCode.COMMON_INTERNAL_ERR, "获取数据概览失败")


@router.get('/stats/visits', summary='访问统计', description='获取访问量统计')
async def get_visit_stats(
    tempcode: Optional[str] = Query(None, description="模板编码"),
    days: int = Query(7, ge=1, le=30, description="统计天数"),
    current_user: User = Security(get_current_active_user, scopes=['user']),
    db: AsyncSession = Depends(get_db)
):
    """获取访问统计"""
    try:
        end_date = datetime.now()
        start_date = end_date - timedelta(days=days)
        
        conditions = []
        if tempcode:
            conditions.append(UserBehavior.tempcode == tempcode)
        
        query = select(
            func.date(UserBehavior.created_at).label('date'),
            func.count(UserBehavior.id).label('visits'),
            func.count(func.distinct(UserBehavior.user_id)).label('unique_users'),
            func.sum(func.if_(UserBehavior.behavior_type == 'submit', 1, 0)).label('submissions')
        ).where(
            and_(
                UserBehavior.created_at >= start_date,
                UserBehavior.created_at <= end_date,
                *conditions
            )
        ).group_by(func.date(UserBehavior.created_at)).order_by(func.date(UserBehavior.created_at))
        
        result = await db.execute(query)
        stats = []
        
        for row in result:
            stats.append({
                "date": row.date.strftime('%Y-%m-%d') if row.date else '',
                "visits": row.visits or 0,
                "unique_users": row.unique_users or 0,
                "submissions": row.submissions or 0
            })
        
        return response_ok(data=stats)
        
    except Exception as e:
        logger.error(f"获取访问统计失败: {str(e)}")
        return response_err(ErrCode.COMMON_INTERNAL_ERR, "获取访问统计失败")


@router.get('/stats/behaviors', summary='行为统计', description='获取用户行为统计')
async def get_behavior_stats(
    tempcode: Optional[str] = Query(None, description="模板编码"),
    days: int = Query(7, ge=1, le=30, description="统计天数"),
    current_user: User = Security(get_current_active_user, scopes=['user']),
    db: AsyncSession = Depends(get_db)
):
    """获取行为统计"""
    try:
        end_date = datetime.now()
        start_date = end_date - timedelta(days=days)
        
        conditions = []
        if tempcode:
            conditions.append(UserBehavior.tempcode == tempcode)
        
        query = select(
            UserBehavior.behavior_type,
            func.count(UserBehavior.id).label('count')
        ).where(
            and_(
                UserBehavior.created_at >= start_date,
                UserBehavior.created_at <= end_date,
                *conditions
            )
        ).group_by(UserBehavior.behavior_type)
        
        result = await db.execute(query)
        rows = result.fetchall()
        
        if not rows:
            return response_ok(data=[])
        
        total_count = sum([getattr(row, 'count') for row in rows])
        stats = []
        
        for row in rows:
            count_value = getattr(row, 'count', 0)
            behavior_type = getattr(row, 'behavior_type', '')
            percentage = (count_value / total_count) * 100 if total_count > 0 else 0
            stats.append({
                "behavior_type": behavior_type,
                "count": count_value,
                "percentage": round(percentage, 2)
            })
        
        return response_ok(data=stats)
        
    except Exception as e:
        logger.error(f"获取行为统计失败: {str(e)}")
        return response_err(ErrCode.COMMON_INTERNAL_ERR, "获取行为统计失败")


@router.get('/data/list', summary='表单数据列表', description='获取表单数据列表')
async def get_form_data_list(
    tempcode: str = Query(..., description="模板编码"),
    paginate: PageNumberPagination = Depends(),
    current_user: User = Security(get_current_active_user, scopes=['user']),
    db: AsyncSession = Depends(get_db)
):
    """获取表单数据列表"""
    try:
        query_filter = [FormData.tempcode == tempcode]
        result_data = await paginate(FormData, query_filter=query_filter, order_by=FormData.submit_time.desc())
        
        return response_ok(**result_data)
        
    except Exception as e:
        logger.error(f"获取表单数据列表失败: {str(e)}")
        return response_err(ErrCode.COMMON_INTERNAL_ERR, "获取表单数据列表失败")


@router.get('/behavior/list', summary='用户行为列表', description='获取用户行为列表')
async def get_behavior_list(
    tempcode: Optional[str] = Query(None, description="模板编码"),
    behavior_type: Optional[str] = Query(None, description="行为类型"),
    paginate: PageNumberPagination = Depends(),
    current_user: User = Security(get_current_active_user, scopes=['user']),
    db: AsyncSession = Depends(get_db)
):
    """获取用户行为列表"""
    try:
        conditions = []
        if tempcode:
            conditions.append(UserBehavior.tempcode == tempcode)
        if behavior_type:
            conditions.append(UserBehavior.behavior_type == behavior_type)
        
        result_data = await paginate(UserBehavior, query_filter=conditions, order_by=UserBehavior.created_at.desc())
        return response_ok(**result_data)
        
    except Exception as e:
        logger.error(f"获取用户行为列表失败: {str(e)}")
        return response_err(ErrCode.COMMON_INTERNAL_ERR, "获取用户行为列表失败")


@router.post('/export/pdf', summary='生成PDF报告', description='生成并下载数据分析PDF报告')
async def generate_pdf_report(
    tempcode: str = Query(..., description="模板编码"),
    days: int = Query(7, ge=1, le=30, description="统计天数"),
    current_user: User = Security(get_current_active_user, scopes=['user']),
    db: AsyncSession = Depends(get_db)
):
    """生成PDF报告"""
    try:
        # 获取统计数据
        end_date = datetime.now()
        start_date = end_date - timedelta(days=days)
        
        # 总访问量
        visit_count_query = select(func.count(UserBehavior.id)).where(
            and_(
                UserBehavior.tempcode == tempcode,
                UserBehavior.created_at >= start_date,
                UserBehavior.created_at <= end_date
            )
        )
        total_visits = await db.scalar(visit_count_query) or 0
        
        # 总提交量
        submit_count_query = select(func.count(FormData.id)).where(
            and_(
                FormData.tempcode == tempcode,
                FormData.submit_time >= start_date,
                FormData.submit_time <= end_date,
                FormData.is_valid == True
            )
        )
        total_submissions = await db.scalar(submit_count_query) or 0
        
        # 独立用户数
        unique_users_query = select(func.count(func.distinct(UserBehavior.user_id))).where(
            and_(
                UserBehavior.tempcode == tempcode,
                UserBehavior.created_at >= start_date,
                UserBehavior.created_at <= end_date
            )
        )
        unique_users = await db.scalar(unique_users_query) or 0
        
        # 平均停留时长
        duration_query = select(func.avg(UserBehavior.duration)).where(
            and_(
                UserBehavior.tempcode == tempcode,
                UserBehavior.created_at >= start_date,
                UserBehavior.created_at <= end_date,
                UserBehavior.duration > 0
            )
        )
        avg_duration = await db.scalar(duration_query) or 0.0
        
        # 转化率
        conversion_rate = (total_submissions / total_visits * 100) if total_visits > 0 else 0.0
        
        # 生成PDF内容
        stats = {
            "total_visits": total_visits,
            "total_submissions": total_submissions,
            "unique_users": unique_users,
            "avg_duration": round(float(avg_duration), 2),
            "conversion_rate": round(conversion_rate, 2),
            "date_range": f"{start_date.strftime('%Y-%m-%d')} 至 {end_date.strftime('%Y-%m-%d')}",
            "tempcode": tempcode
        }
        
        pdf_content = generate_pdf_content(stats)
        
        # 保存临时文件
        upload_dir = "/tmp/analytics_reports"
        os.makedirs(upload_dir, exist_ok=True)
        filename = f"analytics_report_{tempcode}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
        file_path = os.path.join(upload_dir, filename)
        
        with open(file_path, 'w', encoding='utf-8') as f:
            f.write(pdf_content)
        
        # 返回文件
        return FileResponse(
            path=file_path,
            filename=filename,
            media_type='application/pdf'
        )
        
    except Exception as e:
        logger.error(f"生成PDF报告失败: {str(e)}")
        return response_err(ErrCode.COMMON_INTERNAL_ERR, "生成PDF报告失败")



