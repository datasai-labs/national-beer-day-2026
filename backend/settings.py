from __future__ import annotations

from functools import lru_cache
from urllib.parse import urlparse

from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", extra="ignore")

    databricks_server_hostname: str = ""
    databricks_host: str = ""
    databricks_workspace_url: str = ""

    databricks_http_path: str = ""
    databricks_sql_warehouse_http_path: str = ""

    databricks_token: str = ""
    databricks_access_token: str = ""

    databricks_catalog: str = "main"
    databricks_schema: str = "beer_demo"

    log_level: str = "INFO"
    cors_allow_origins: str = "*"
    app_env: str = "production"

    kpi_cache_ttl_seconds: int = 60

    @property
    def server_hostname(self) -> str:
        raw = self.databricks_server_hostname or self.databricks_host or self.databricks_workspace_url
        if not raw:
            return ""
        raw = raw.strip()
        if raw.startswith("http"):
            parsed = urlparse(raw)
            return parsed.netloc or parsed.path
        return raw.split("/")[0]

    @property
    def http_path(self) -> str:
        raw = self.databricks_http_path or self.databricks_sql_warehouse_http_path
        if not raw:
            return ""
        raw = raw.strip()
        if not raw.startswith("/"):
            raw = f"/sql/1.0/warehouses/{raw}"
        return raw

    @property
    def token(self) -> str:
        return self.databricks_token or self.databricks_access_token

    @property
    def configured(self) -> bool:
        return bool(self.server_hostname and self.http_path)


@lru_cache
def get_settings() -> Settings:
    return Settings()
