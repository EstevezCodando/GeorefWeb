from __future__ import annotations

from typing import Any

from fastapi import APIRouter
from pydantic import BaseModel, Field

from app.core.reference_sources import (
    DISCLAIMER,
    default_reference_sources,
    validate_reference_selection,
)

router = APIRouter(prefix="/api/v1/reference-sources", tags=["reference-sources"])


class ReferenceSourceListResponse(BaseModel):
    sources: list[dict[str, object]]
    disclaimer: str


class ReferenceSourceValidationRequest(BaseModel):
    reference: dict[str, Any] = Field(default_factory=dict)
    accepted_terms: bool = False


class ReferenceSourceValidationResponse(BaseModel):
    valid: bool
    reason: str
    disclaimer: str


@router.get("", response_model=ReferenceSourceListResponse)
def list_reference_sources() -> ReferenceSourceListResponse:
    return ReferenceSourceListResponse(
        sources=[source.to_json() for source in default_reference_sources()],
        disclaimer=DISCLAIMER,
    )


@router.post("/validate", response_model=ReferenceSourceValidationResponse)
def validate_reference_source(
    payload: ReferenceSourceValidationRequest,
) -> ReferenceSourceValidationResponse:
    valid, reason = validate_reference_selection(
        payload.reference,
        accepted_terms=payload.accepted_terms,
    )
    return ReferenceSourceValidationResponse(valid=valid, reason=reason, disclaimer=DISCLAIMER)


__all__ = ["router"]
