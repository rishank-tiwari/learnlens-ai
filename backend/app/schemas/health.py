"""Health-check response schema."""

from typing import Literal

from pydantic import BaseModel, Field


class HealthResponse(BaseModel):
    """Status payload returned by GET /api/v1/health."""

    status: Literal["ok", "degraded"] = Field(
        description="Overall backend operational status."
    )
    service: str = Field(description="Service display name.")
    version: str = Field(description="API semantic version.")
    environment: str = Field(description="Active runtime environment.")
    database: Literal["connected", "unreachable"] = Field(
        description="Database connectivity status."
    )