from functools import lru_cache

from spm_common.settings import CommonSettings


class FundsSettings(CommonSettings):
    service_name: str = "funds"
    api_prefix: str = "/api/funds"

    # fund documents (KID, rules, presentations …) live on a volume, deduplicated by SHA-256
    documents_dir: str = "/data/documents"
    max_document_mb: int = 50
    # an upload above this many funds is processed only in the background (no inline wait)
    max_wait_seconds: int = 60


@lru_cache
def get_settings() -> FundsSettings:
    return FundsSettings()
