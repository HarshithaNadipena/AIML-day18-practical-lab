import os
from pydantic_settings import BaseSettings


class Settings(BaseSettings):
    api_key: str = os.getenv("ASSISTANT_API_KEY", "dev-secret-key")
    primary_model: str = os.getenv("PRIMARY_MODEL", "primary-llm-v1")
    fallback_model: str = os.getenv("FALLBACK_MODEL", "fallback-llm-mini")
    request_timeout_s: float = float(os.getenv("REQUEST_TIMEOUT_S", "4.0"))
    rate_limit: str = os.getenv("RATE_LIMIT", "10/minute")
    observability_enabled: bool = os.getenv("OBSERVABILITY_ENABLED", "true").lower() == "true"


settings = Settings()