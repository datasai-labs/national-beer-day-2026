from __future__ import annotations

from typing import Any

from fastapi import HTTPException


def http_error(
    *,
    status_code: int,
    code: str,
    message: str,
    details: dict[str, Any] | None = None,
) -> HTTPException:
    return HTTPException(
        status_code=status_code,
        detail={"error": {"code": code, "message": message, "details": details}},
    )


class DatabricksNotConfigured(Exception):
    pass


class DatabricksPermissionError(Exception):
    pass
