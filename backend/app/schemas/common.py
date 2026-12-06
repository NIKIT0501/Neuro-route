"""Reusable response models."""

from typing import Any

from pydantic import BaseModel


class RootResponse(BaseModel):
    service: str
    version: str
    status: str


class HealthResponse(BaseModel):
    status: str
    service: str
    version: str


class ErrorResponse(BaseModel):
    error: str
    message: str
    detail: str | None = None
    issues: list[dict[str, Any]] | None = None
