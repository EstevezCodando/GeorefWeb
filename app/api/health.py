from typing import TypedDict

from fastapi import APIRouter

from app.core.config import get_settings
from app.domain.status import ServiceStatus

router = APIRouter(tags=["health"])


class HealthResponse(TypedDict):
    status: str
    service: str
    environment: str


@router.get("/health", response_model=None)
def health() -> HealthResponse:
    settings = get_settings()
    return {
        "status": ServiceStatus.OK.value,
        "service": "georref-saas",
        "environment": settings.env,
    }
