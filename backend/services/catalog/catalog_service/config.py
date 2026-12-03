from functools import lru_cache

from spm_common.settings import CommonSettings


class CatalogSettings(CommonSettings):
    service_name: str = "catalog"
    api_prefix: str = "/api/catalog"

    # product documents (PDF passports, presentations …) live on a volume, deduplicated by SHA-256
    documents_dir: str = "/data/documents"
    max_document_mb: int = 50
    # an upload above this many products is processed only in the background (no inline wait)
    max_wait_seconds: int = 60


@lru_cache
def get_settings() -> CatalogSettings:
    return CatalogSettings()
