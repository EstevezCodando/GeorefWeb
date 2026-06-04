from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, ConfigDict, Field

from app.core.ai_matching.config import parse_ai_matching_config
from app.core.ai_matching.install_check import check_ai_matchers

router = APIRouter(prefix="/api/v1/ai-matching", tags=["ai-matching"])


class AIMatchingStatusRequest(BaseModel):
    model_config = ConfigDict(extra="allow")

    config: dict[str, Any] = Field(default_factory=dict)


@router.get("/status")
def get_ai_matching_status() -> dict[str, object]:
    """Retorna disponibilidade IA com defaults seguros, sem carregar modelos."""

    config = parse_ai_matching_config({})
    return check_ai_matchers(config).to_json()


@router.post("/status")
def post_ai_matching_status(request: AIMatchingStatusRequest) -> dict[str, object]:
    """Retorna disponibilidade IA considerando a configuração atual da UI."""

    config = parse_ai_matching_config(request.config)
    return check_ai_matchers(config).to_json()
