from spm_common.organization_colors import color_router
from spm_common.web import create_app

from . import dashboard_api, documents_api, imports_api, products_api, valuations_api
from .config import get_settings
from .models import organization_colors, products

settings = get_settings()
app = create_app(
    settings,
    [
        dashboard_api.router,
        color_router(products.c.issuer_group, organization_colors),
        products_api.router,
        imports_api.router,
        documents_api.router,
        valuations_api.router,
    ],
    title="SPM — каталог структурных продуктов",
)
