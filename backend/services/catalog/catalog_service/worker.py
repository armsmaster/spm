"""Entry point of the catalog background worker: python -m catalog_service.worker"""
from spm_common.db import Database
from spm_common.logging import setup_logging
from spm_common.tasks import Worker

from .config import get_settings
from .tasks import registry


def main() -> None:
    settings = get_settings()
    setup_logging(f"{settings.service_name}-worker", settings.log_level)
    db = Database(settings.database_url, application_name=f"{settings.service_name}-worker")
    Worker(registry, db.session_factory, schedule_timezone=settings.timezone).run_forever()


if __name__ == "__main__":
    main()
