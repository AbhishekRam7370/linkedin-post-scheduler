from functools import lru_cache
from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    app_secret_key: str = Field(min_length=32)
    database_url: str = "sqlite:///./scheduler.db"
    app_base_url: str = "http://127.0.0.1:8000"
    session_https_only: bool = False
    linkedin_client_id: str = ""
    linkedin_client_secret: str = ""
    linkedin_redirect_uri: str = ""
    linkedin_scopes: str = "openid profile w_member_social"
    linkedin_version: str = ""
    token_encryption_key: str = ""
    scheduler_enabled: bool = True
    scheduler_poll_seconds: int = Field(default=10, ge=2, le=300)
    max_publish_attempts: int = Field(default=5, ge=1, le=10)
    retry_base_seconds: int = Field(default=30, ge=1, le=3600)
    http_timeout_seconds: int = Field(default=20, ge=5, le=120)

    @property
    def oauth_ready(self) -> bool:
        return bool(self.linkedin_client_id and self.linkedin_client_secret and self.linkedin_redirect_uri.startswith("https://"))

    @property
    def publishing_ready(self) -> bool:
        return self.oauth_ready and bool(self.linkedin_version and self.token_encryption_key)


@lru_cache
def get_settings() -> Settings:
    return Settings()
