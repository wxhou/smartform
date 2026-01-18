import asyncio
from functools import wraps


def sync_run_async(func):
    """同步中运行异步函数
    """

    @wraps(func)
    def wrapper(*args, **kwargs):
        if not asyncio.iscoroutinefunction(func):
            return func(*args, **kwargs)

        try:
            loop = asyncio.get_event_loop()
        except RuntimeError:
            loop = asyncio.new_event_loop()
            asyncio.set_event_loop(loop)
        task = loop.create_task(func(*args, **kwargs))
        loop.run_until_complete(task)
        return task.result()

    return wrapper