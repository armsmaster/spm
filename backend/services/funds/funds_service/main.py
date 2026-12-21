from spm_common.web import create_app

from . import dashboard_api, documents_api, funds_api, imports_api
from .config import get_settings

settings = get_settings()
app = create_app(
    settings,
    [
        dashboard_api.router,
        funds_api.router,
        imports_api.router,
        documents_api.router,
    ],
    title="Монитор ПИФ – каталог паевых фондов",
)
