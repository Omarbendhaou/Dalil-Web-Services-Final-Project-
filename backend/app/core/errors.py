"""Standardized application error type for consistent JSON error responses."""

from typing import Any


class AppError(Exception):
    """Domain or HTTP error rendered into Dalil's standard JSON error envelope."""

    def __init__(
        self,
        status_code: int,
        code: str,
        message: str,
        details: dict[str, Any] | list[Any] | None = None,
        headers: dict[str, str] | None = None,
    ) -> None:
        super().__init__(message)
        self.status_code = status_code
        self.code = code
        self.message = message
        self.details = details if details is not None else {}
        self.headers = headers or {}
