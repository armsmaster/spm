from spm_common.web import create_app

from . import dashboard_api, documents_api, imports_api, products_api, valuations_api
from .config import get_settings

settings = get_settings()
app = create_app(
    settings,
    [
        dashboard_api.router,
        products_api.router,
        imports_api.router,
        documents_api.router,
        valuations_api.router,
    ],
    title="SPM — каталог структурных продуктов",
)
