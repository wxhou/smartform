from contextlib import asynccontextmanager
from fastapi import FastAPI, applications
from fastapi.openapi.docs import get_swagger_ui_html
from app.settings import settings
from app.utils.logger import logger


@asynccontextmanager
async def lifespan(app: FastAPI):
    # Load
    from app.api.router import register_router
    register_router(app)
    logger.warning("""
██    ██ ██    ██ ███    ██      ██ ██ ███    ██  ██████      ███████  ██████  ██████  ███    ███      █████  ██████  ██ 
 ██  ██  ██    ██ ████   ██      ██ ██ ████   ██ ██           ██      ██    ██ ██   ██ ████  ████     ██   ██ ██   ██ ██ 
  ████   ██    ██ ██ ██  ██      ██ ██ ██ ██  ██ ██   ███     █████   ██    ██ ██████  ██ ████ ██     ███████ ██████  ██ 
   ██    ██    ██ ██  ██ ██ ██   ██ ██ ██  ██ ██ ██    ██     ██      ██    ██ ██   ██ ██  ██  ██     ██   ██ ██      ██ 
   ██     ██████  ██   ████  █████  ██ ██   ████  ██████      ██       ██████  ██   ██ ██      ██     ██   ██ ██      ██ 
                                                                                                                         
    """)
    yield
    # Clean
    logger.warning(
    """
███████ ███    ██ ██████  
██      ████   ██ ██   ██ 
█████   ██ ██  ██ ██   ██ 
██      ██  ██ ██ ██   ██ 
███████ ██   ████ ██████  
                          
    """
    )


def swagger_monkey_patch(*args, **kwargs):
    """
    Wrap the function which is generating the HTML for the /docs endpoint and
    overwrite the default values for the swagger js and css.
    """
    return get_swagger_ui_html(
        *args, **kwargs,
        swagger_js_url="https://cdn.staticfile.org/swagger-ui/5.9.1/swagger-ui-bundle.min.js",
        swagger_css_url="https://cdn.staticfile.org/swagger-ui/5.9.1/swagger-ui.min.css")

applications.get_swagger_ui_html = swagger_monkey_patch


app = FastAPI(
    title=settings.PROJECT_NAME,
    version='1.0.0',
    lifespan=lifespan,
    summary=settings.SWAGGER_SUMMARY,
    description=settings.SWAGGER_DESCRIPTION,
    servers=settings.SERVERS,
    docs_url=settings.SWAGGER_DOCS_URL,
    redoc_url=settings.SWAGGER_REDOC_URL,
    openapi_url=settings.OPENAPI_URL,
    swagger_ui_oauth2_redirect_url=settings.SWAGGER_UI_PARAMETERS,
    swagger_ui_parameters=settings.SWAGGER_SCHEMAS
)

from app.core.exceptions import register_exceptions
from app.core.middleware import register_middleware

register_middleware(app)
register_exceptions(app)

if __name__ == '__main__':
    import uvicorn
    uvicorn.run("main:app", host='0.0.0.0', port=8299, reload=True,
                reload_excludes=['env', 'venv', 'logs', 'upload', '.vscode', 'alembic', 'YJ_FormDev'])