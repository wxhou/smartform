
from sqlalchemy import insert, select
from app.utils.logger import logger
from app.extensions import session, mongo_client
from .models import TemplateVisit


def template_visit_task(**kwargs):
    """后台写入操作日志"""
    with session() as db:
        db.execute(insert(TemplateVisit).values(
        **kwargs
        ))
        db.commit()



def service_import_task(
    data, ctype, appkey
):
    mongodb = mongo_client[appkey]
    def insert_data(data: dict):
        if isinstance(data, list):
            for d in data:
                insert_data(d)
        if isinstance(data, dict):
            if "id" not in data:
                for _, v in data.items():
                    insert_data(v)
            else:
                logger.debug("Insert Data: {}".format(data))
                _coll.update_one({'id': data['id']}, {"$set": data}, upsert=True)

    if ctype == "1":
        _coll = mongodb['user']
        insert_data(data)
    elif ctype == "2":
        _coll = mongodb['department']
        insert_data(data)
    elif ctype == "3":
        _coll = mongodb['user_department']
        insert_data(data)