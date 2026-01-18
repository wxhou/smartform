from sqlalchemy import insert
from app.extensions import session
from .models import LogOperation


def log_operation_task(**kwargs):
    """后台写入操作日志"""
    with session() as db:
        db.execute(insert(LogOperation).values(
        **kwargs
        ))
        db.commit()


