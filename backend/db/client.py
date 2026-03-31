from __future__ import annotations

import logging
import time
from dataclasses import dataclass, field
from decimal import Decimal
from typing import Any

from backend.core.errors import DatabricksNotConfigured, DatabricksPermissionError
from backend.settings import Settings

logger = logging.getLogger(__name__)

_TRANSIENT_MARKERS = (
    "TEMPORARILY_UNAVAILABLE",
    "connection was reset",
    "timed out",
    "throttled",
    "Connection reset",
    "EOF occurred",
    "BadStatusLine",
)

_PERMISSION_MARKERS = (
    "INSUFFICIENT_PRIVILEGES",
    "SQLSTATE 42501",
    "PERMISSION_DENIED",
    "does not have permission",
)

_MAX_RETRIES = 3
_RETRY_BASE_SECONDS = 0.4


@dataclass
class QueryResult:
    rows: list[dict[str, Any]] = field(default_factory=list)


def _clean_row(row: dict[str, Any]) -> dict[str, Any]:
    return {k: float(v) if isinstance(v, Decimal) else v for k, v in row.items()}


class DatabricksSqlClient:
    def __init__(self, settings: Settings) -> None:
        self._settings = settings
        self._sdk_config: Any | None = None

    def _resolve_credentials(self) -> tuple[str, str, str]:
        """Return (server_hostname, http_path, access_token) using auth cascade."""
        http_path = self._settings.http_path
        if not http_path:
            raise DatabricksNotConfigured("SQL warehouse HTTP path is not configured.")

        try:
            from databricks.sdk import WorkspaceClient

            if self._sdk_config is None:
                ws = WorkspaceClient()
                self._sdk_config = ws.config
            cfg = self._sdk_config
            host = (cfg.host or "").replace("https://", "").replace("http://", "").rstrip("/").split("/")[0]
            headers = cfg.authenticate()
            auth_header = headers.get("Authorization", "")
            if host and auth_header.startswith("Bearer "):
                token = auth_header[7:]
                logger.info("Auth: ambient service principal (host=%s, method=%s)", host, cfg.auth_type)
                return host, http_path, token
            logger.debug("SDK authenticate() did not return a Bearer token")
        except Exception as exc:
            logger.debug("WorkspaceClient auth unavailable: %s", exc)

        hostname = self._settings.server_hostname
        token = self._settings.token
        if hostname and token:
            logger.debug("Auth: explicit token fallback")
            return hostname, http_path, token

        raise DatabricksNotConfigured(
            "Databricks credentials not available. Set DATABRICKS_SERVER_HOSTNAME + DATABRICKS_TOKEN "
            "for local dev, or deploy on Databricks Apps for ambient SP auth."
        )

    def _connect(self):
        from databricks.sql import connect

        hostname, http_path, token = self._resolve_credentials()
        return connect(server_hostname=hostname, http_path=http_path, access_token=token)

    def _execute_with_retry(self, sql: str, params: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        last_exc: Exception | None = None
        for attempt in range(1, _MAX_RETRIES + 1):
            try:
                with self._connect() as conn:
                    with conn.cursor() as cursor:
                        cursor.execute(sql, parameters=params)
                        if cursor.description is None:
                            return []
                        columns = [desc[0] for desc in cursor.description]
                        raw_rows = cursor.fetchall()
                        return [_clean_row(dict(zip(columns, row))) for row in raw_rows]
            except Exception as exc:
                err_msg = str(exc)

                for marker in _PERMISSION_MARKERS:
                    if marker in err_msg:
                        raise DatabricksPermissionError(
                            f"Permission denied executing query. Ensure the app service principal has "
                            f"SELECT on {self._settings.databricks_catalog}.{self._settings.databricks_schema}. "
                            f"Detail: {err_msg}"
                        ) from exc

                is_transient = any(m in err_msg for m in _TRANSIENT_MARKERS)
                if is_transient and attempt < _MAX_RETRIES:
                    wait = _RETRY_BASE_SECONDS * (2 ** (attempt - 1))
                    logger.warning("Transient error (attempt %d/%d), retrying in %.1fs: %s", attempt, _MAX_RETRIES, wait, err_msg)
                    time.sleep(wait)
                    last_exc = exc
                    continue

                raise
        raise last_exc  # type: ignore[misc]

    def fetch_all(self, sql: str, params: dict[str, Any] | None = None) -> QueryResult:
        rows = self._execute_with_retry(sql, params)
        logger.debug("fetch_all returned %d rows", len(rows))
        return QueryResult(rows=rows)

    def fetch_scalar(self, sql: str, params: dict[str, Any] | None = None) -> Any:
        rows = self._execute_with_retry(sql, params)
        if not rows:
            return None
        first_row = rows[0]
        return next(iter(first_row.values()), None)

    def fetch_paged(
        self,
        data_sql: str,
        count_sql: str,
        params: dict[str, Any] | None = None,
    ) -> tuple[list[dict[str, Any]], int]:
        rows = self._execute_with_retry(data_sql, params)
        count_rows = self._execute_with_retry(count_sql, params)
        total = 0
        if count_rows:
            total = next(iter(count_rows[0].values()), 0)
        return rows, int(total)
