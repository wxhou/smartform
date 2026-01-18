import asyncio
import json
import csv
import os
from datetime import datetime, timedelta
from typing import Dict, Any, Optional
from sqlalchemy import select, func, and_
from openpyxl import Workbook
from reportlab.pdfgen import canvas
from reportlab.lib.pagesizes import letter
from reportlab.platypus import SimpleDocTemplate, Table, TableStyle, Paragraph
from reportlab.lib.styles import getSampleStyleSheet
from reportlab.lib.units import inch
from reportlab.lib import colors

from app.extensions import get_db, AsyncSession
from app.utils.logger import logger
from .models import FormData, UserBehavior, DataAnalysis, ExportTask


async def collect_form_data_task(
    tempcode: str,
    data: Dict[str, Any],
    submitter: int,
    submitter_name: str,
    ip_addr: Optional[str] = None,
    user_agent: Optional[str] = None
):
    """后台任务：收集表单数据"""
    try:
        async with AsyncSession() as db:
            form_data = FormData(
                tempcode=tempcode,
                data=data,
                submitter=submitter,
                submitter_name=submitter_name,
                ip_addr=ip_addr,
                user_agent=user_agent,
                submit_time=datetime.now(),
                is_valid=True
            )
            
            db.add(form_data)
            await db.commit()
            
            # 更新统计数据
            await update_analytics_data(db, tempcode, 'submit_count', 1)
            
        logger.info(f"表单数据收集完成: {tempcode}")
        
    except Exception as e:
        logger.error(f"表单数据收集失败: {str(e)}")


async def track_user_behavior_task(
    user_id: int,
    username: str,
    tempcode: str,
    behavior_type: str,
    ip_addr: Optional[str] = None,
    user_agent: Optional[str] = None,
    session_id: Optional[str] = None,
    duration: Optional[int] = None,
    referer: Optional[str] = None
):
    """后台任务：追踪用户行为"""
    try:
        async with AsyncSession() as db:
            behavior = UserBehavior(
                user_id=user_id,
                username=username,
                tempcode=tempcode,
                behavior_type=behavior_type,
                ip_addr=ip_addr,
                user_agent=user_agent,
                session_id=session_id,
                duration=duration,
                referer=referer,
                created_at=datetime.now()
            )
            
            db.add(behavior)
            await db.commit()
            
            # 更新统计数据
            await update_analytics_data(db, tempcode, 'visit_count', 1, 
                                      dimension='behavior_type', dimension_value=behavior_type)
            
        logger.info(f"用户行为追踪完成: {tempcode} - {behavior_type}")
        
    except Exception as e:
        logger.error(f"用户行为追踪失败: {str(e)}")


async def update_analytics_data(
    db: AsyncSession,
    tempcode: str,
    metric_type: str,
    increment: int = 1,
    dimension: Optional[str] = None,
    dimension_value: Optional[str] = None
):
    """更新分析数据"""
    try:
        today = datetime.now().date()
        
        # 查找或创建分析记录
        query = select(DataAnalysis).where(
            and_(
                DataAnalysis.tempcode == tempcode,
                DataAnalysis.date >= datetime.combine(today, datetime.min.time()),
                DataAnalysis.date <= datetime.combine(today, datetime.max.time()),
                DataAnalysis.metric_type == metric_type,
                *([DataAnalysis.dimension == dimension] if dimension else []),
                *([DataAnalysis.dimension_value == dimension_value] if dimension_value else [])
            )
        )
        
        analysis = await db.scalar(query)
        
        if analysis:
            # 更新现有记录
            analysis.metric_value += increment
            analysis.updated_at = datetime.now()
        else:
            # 创建新记录
            analysis = DataAnalysis(
                tempcode=tempcode,
                date=datetime.combine(today, datetime.min.time()),
                metric_type=metric_type,
                metric_value=increment,
                dimension=dimension,
                dimension_value=dimension_value,
                created_at=datetime.now(),
                updated_at=datetime.now()
            )
            db.add(analysis)
        
        await db.commit()
        
    except Exception as e:
        logger.error(f"更新分析数据失败: {str(e)}")


async def generate_export_task(
    task_id: str,
    tempcode: str,
    export_type: str,
    params: Dict[str, Any]
):
    """生成导出任务"""
    try:
        async with AsyncSession() as db:
            # 更新任务状态为处理中
            task_query = select(ExportTask).where(ExportTask.task_id == task_id)
            task = await db.scalar(task_query)
            
            if not task:
                logger.error(f"导出任务不存在: {task_id}")
                return
            
            task.task_status = 'processing'
            await db.commit()
            
            # 生成导出文件
            file_path = None
            file_size = 0
            
            if export_type == 'excel':
                file_path = await generate_excel_export(db, tempcode, params)
            elif export_type == 'csv':
                file_path = await generate_csv_export(db, tempcode, params)
            elif export_type == 'pdf':
                file_path = await generate_pdf_export(db, tempcode, params)
            
            if file_path and os.path.exists(file_path):
                file_size = os.path.getsize(file_path)
                task.task_status = 'completed'
                task.file_path = file_path
                task.file_size = file_size
                task.completed_at = datetime.now()
            else:
                task.status = 'failed'
                task.error_message = "文件生成失败"
            
            await db.commit()
            
        logger.info(f"导出任务完成: {task_id}")
        
    except Exception as e:
        logger.error(f"导出任务失败: {task_id} - {str(e)}")
        
        # 更新任务状态为失败
        try:
            async with AsyncSession() as db:
                task_query = select(ExportTask).where(ExportTask.task_id == task_id)
                task = await db.scalar(task_query)
                if task:
                    task.task_status = 'failed'
                    task.error_message = str(e)
                    await db.commit()
        except:
            pass


async def generate_excel_export(
    db: AsyncSession,
    tempcode: str,
    params: Dict[str, Any]
) -> str:
    """生成Excel导出文件"""
    try:
        # 查询数据
        query = select(FormData).where(FormData.tempcode == tempcode)
        result = await db.execute(query)
        form_data_list = result.scalars().all()
        
        # 创建Excel文件
        wb = Workbook()
        ws = wb.active
        ws.title = "表单数据"
        
        # 写入标题行
        headers = ['ID', '提交时间', '提交人', 'IP地址', '数据']
        for col, header in enumerate(headers, 1):
            ws.cell(row=1, column=col, value=header)
        
        # 写入数据行
        for row, data in enumerate(form_data_list, 2):
            ws.cell(row=row, column=1, value=data.id)
            ws.cell(row=row, column=2, value=data.submit_time)
            ws.cell(row=row, column=3, value=data.submitter_name)
            ws.cell(row=row, column=4, value=data.ip_addr)
            ws.cell(row=row, column=5, value=json.dumps(data.data, ensure_ascii=False))
        
        # 保存文件
        file_path = f"exports/{tempcode}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.xlsx"
        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        wb.save(file_path)
        
        return file_path
        
    except Exception as e:
        logger.error(f"生成Excel导出失败: {str(e)}")
        raise


async def generate_csv_export(
    db: AsyncSession,
    tempcode: str,
    params: Dict[str, Any]
) -> str:
    """生成CSV导出文件"""
    try:
        # 查询数据
        query = select(FormData).where(FormData.tempcode == tempcode)
        result = await db.execute(query)
        form_data_list = result.scalars().all()
        
        # 创建CSV文件
        file_path = f"exports/{tempcode}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.csv"
        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        
        with open(file_path, 'w', newline='', encoding='utf-8') as csvfile:
            fieldnames = ['id', 'submit_time', 'submitter_name', 'ip_addr', 'data']
            writer = csv.DictWriter(csvfile, fieldnames=fieldnames)
            
            writer.writeheader()
            for data in form_data_list:
                writer.writerow({
                    'id': data.id,
                    'submit_time': data.submit_time,
                    'submitter_name': data.submitter_name,
                    'ip_addr': data.ip_addr,
                    'data': json.dumps(data.data, ensure_ascii=False)
                })
        
        return file_path
        
    except Exception as e:
        logger.error(f"生成CSV导出失败: {str(e)}")
        raise


async def generate_pdf_export(
    db: AsyncSession,
    tempcode: str,
    params: Dict[str, Any]
) -> str:
    """生成PDF导出文件"""
    try:
        # 查询数据
        query = select(FormData).where(FormData.tempcode == tempcode)
        result = await db.execute(query)
        form_data_list = result.scalars().all()
        
        # 创建PDF文件
        file_path = f"exports/{tempcode}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
        os.makedirs(os.path.dirname(file_path), exist_ok=True)
        
        doc = SimpleDocTemplate(file_path, pagesize=letter)
        styles = getSampleStyleSheet()
        story = []
        
        # 添加标题
        title = Paragraph(f"表单数据报表 - {tempcode}", styles['Title'])
        story.append(title)
        story.append(Paragraph(f"生成时间: {datetime.now()}", styles['Normal']))
        story.append(Paragraph("", styles['Normal']))  # 空行
        
        # 添加数据表格
        data = [['ID', '提交时间', '提交人', 'IP地址']]
        for data_item in form_data_list:
            data.append([
                str(data_item.id),
                str(data_item.submit_time),
                data_item.submitter_name or '',
                data_item.ip_addr or ''
            ])
        
        table = Table(data)
        table.setStyle(TableStyle([
            ('BACKGROUND', (0, 0), (-1, 0), colors.grey),
            ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
            ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
            ('FONTNAME', (0, 0), (-1, 0), 'Helvetica-Bold'),
            ('FONTSIZE', (0, 0), (-1, 0), 14),
            ('BOTTOMPADDING', (0, 0), (-1, 0), 12),
            ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
            ('GRID', (0, 0), (-1, -1), 1, colors.black)
        ]))
        
        story.append(table)
        doc.build(story)
        
        return file_path
        
    except Exception as e:
        logger.error(f"生成PDF导出失败: {str(e)}")
        raise


def generate_pdf_content(stats: Dict[str, Any]) -> str:
    """生成PDF报告内容"""
    content = f"""
云景表单数据分析报告
===================

报告概要
--------
模板编码: {stats['tempcode']}
统计日期: {stats['date_range']}

数据概览
--------
总访问量: {stats['total_visits']}
总提交量: {stats['total_submissions']}
独立用户数: {stats['unique_users']}
平均停留时长: {stats['avg_duration']} 秒
转化率: {stats['conversion_rate']}%

关键指标分析
-----------
1. 访问转化: {stats['conversion_rate']:.2f}% 的访问者完成了表单提交
2. 用户粘性: 平均停留时间 {stats['avg_duration']} 秒
3. 用户活跃度: 共有 {stats['unique_users']} 位独立用户访问

趋势分析
--------
- 在统计期间内，表单获得了 {stats['total_visits']} 次访问
- 其中 {stats['total_submissions']} 次成功提交，转化率为 {stats['conversion_rate']:.2f}%
- 平均每用户访问 {stats['avg_duration']} 秒

建议
----
1. 如转化率较低，建议优化表单设计
2. 关注用户停留时间较短的页面
3. 分析用户行为路径，优化用户体验
4. 考虑添加引导元素提高提交率

报告生成时间: {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}
---
云景表单编辑器 - 数据分析系统
"""
    return content


async def cleanup_old_data(tempcode: str, days: int = 30):
    """清理旧数据"""
    try:
        cutoff_date = datetime.now() - timedelta(days=days)
        
        async with AsyncSession() as db:
            # 删除旧的表单数据
            query = select(FormData).where(
                and_(
                    FormData.tempcode == tempcode,
                    FormData.submit_time < cutoff_date
                )
            )
            result = await db.execute(query)
            old_data = result.scalars().all()
            
            for data in old_data:
                await db.delete(data)
            
            # 删除旧的行为数据
            query = select(UserBehavior).where(
                and_(
                    UserBehavior.tempcode == tempcode,
                    UserBehavior.created_at < cutoff_date
                )
            )
            result = await db.execute(query)
            old_behaviors = result.scalars().all()
            
            for behavior in old_behaviors:
                await db.delete(behavior)
            
            await db.commit()
            
        logger.info(f"清理旧数据完成: {tempcode}, 删除 {len(old_data)} 条表单数据, {len(old_behaviors)} 条行为数据")
        
    except Exception as e:
        logger.error(f"清理旧数据失败: {str(e)}")