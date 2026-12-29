from spm_common.organization_colors import color_router
from spm_common.web import create_app

from . import dashboard_api, documents_api, funds_api, imports_api
from .config import get_settings
from .models import funds, organization_colors

settings = get_settings()
app = create_app(
    settings,
    [
        dashboard_api.router,
        color_router(funds.c.management_company, organization_colors),
        funds_api.router,
        imports_api.router,
        documents_api.router,
    ],
    title="Монитор ПИФ – каталог паевых фондов",
)
