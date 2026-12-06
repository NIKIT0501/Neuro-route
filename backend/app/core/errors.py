"""Application errors mapped to the shared ErrorResponse envelope."""

from typing import Any


class AppError(Exception):
    status_code = 500
    error = "app_error"

    def __init__(self, message: str, *, detail: str | None = None,
                 issues: list[dict[str, Any]] | None = None) -> None:
        super().__init__(message)
        self.message = message
        self.detail = detail
        self.issues = issues


class BadRequestError(AppError):
    status_code = 400
    error = "bad_request"


class NotFoundError(AppError):
    status_code = 404
    error = "not_found"


class PayloadTooLargeError(AppError):
    status_code = 413
    error = "payload_too_large"


class ValidationFailedError(AppError):
    status_code = 422
    error = "validation_failed"
