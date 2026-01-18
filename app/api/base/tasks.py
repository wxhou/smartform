from anyio import Path
from fastapi import UploadFile
from sqlalchemy import insert, select




async def upload_file_task(file: UploadFile, save_file):
    """上传文件
    fastapi background task
    """
    # with open(save_file, 'rb') as f:
    #     f.write(file.file)
    await Path(save_file).write_bytes(await file.read())
