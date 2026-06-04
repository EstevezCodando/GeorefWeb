from __future__ import annotations

from datetime import datetime
from typing import Any, Self

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.domain.assets import ImageAsset, ReferenceAsset, ReferenceType
from app.domain.context import ReferenceContext
from app.domain.geometry import Bounds, GeoPolygon
from app.domain.georeferencing import GeoreferenceOrigin, GeoreferenceResult
from app.domain.matching import MatchCandidate, MatchSet
from app.domain.status import JobStatus


class BoundsSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    minx: float
    miny: float
    maxx: float
    maxy: float
    crs: str = Field(..., examples=["EPSG:4326"])

    @model_validator(mode="after")
    def validate_bounds(self) -> Self:
        Bounds(minx=self.minx, miny=self.miny, maxx=self.maxx, maxy=self.maxy, crs=self.crs)
        return self

    def to_domain(self) -> Bounds:
        return Bounds(minx=self.minx, miny=self.miny, maxx=self.maxx, maxy=self.maxy, crs=self.crs)

    @classmethod
    def from_domain(cls, bounds: Bounds) -> BoundsSchema:
        return cls(
            minx=bounds.minx,
            miny=bounds.miny,
            maxx=bounds.maxx,
            maxy=bounds.maxy,
            crs=bounds.crs,
        )


class GeoPolygonSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    crs: str = Field(..., examples=["EPSG:4326"])
    geometry: dict[str, Any]

    @field_validator("geometry")
    @classmethod
    def validate_geojson_type(cls, value: dict[str, Any]) -> dict[str, Any]:
        geometry_type = value.get("type")
        if geometry_type not in {"Polygon", "MultiPolygon"}:
            msg = "geometry deve ser GeoJSON Polygon ou MultiPolygon."
            raise ValueError(msg)
        return value

    @model_validator(mode="after")
    def validate_polygon(self) -> Self:
        GeoPolygon.from_geojson(self.geometry, self.crs)
        return self

    def to_domain(self) -> GeoPolygon:
        return GeoPolygon.from_geojson(self.geometry, self.crs)

    @classmethod
    def from_domain(cls, polygon: GeoPolygon) -> GeoPolygonSchema:
        return cls(crs=polygon.crs, geometry=polygon.to_geojson_geometry())


class ImageAssetSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    asset_id: str
    uri: str
    filename: str
    media_type: str
    size_bytes: int = Field(ge=0)
    width: int | None = Field(default=None, gt=0)
    height: int | None = Field(default=None, gt=0)
    checksum_sha256: str | None = None
    created_at: datetime | None = None

    def to_domain(self) -> ImageAsset:
        kwargs: dict[str, Any] = self.model_dump(exclude_none=True)
        return ImageAsset(**kwargs)

    @classmethod
    def from_domain(cls, asset: ImageAsset) -> ImageAssetSchema:
        return cls(
            asset_id=asset.asset_id,
            uri=asset.uri,
            filename=asset.filename,
            media_type=asset.media_type,
            size_bytes=asset.size_bytes,
            width=asset.width,
            height=asset.height,
            checksum_sha256=asset.checksum_sha256,
            created_at=asset.created_at,
        )


class ReferenceAssetSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    asset_id: str
    reference_type: ReferenceType
    uri: str
    crs: str | None = None
    bounds: BoundsSchema | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)

    def to_domain(self) -> ReferenceAsset:
        return ReferenceAsset(
            asset_id=self.asset_id,
            reference_type=self.reference_type,
            uri=self.uri,
            crs=self.crs,
            bounds=None if self.bounds is None else self.bounds.to_domain(),
            metadata=self.metadata,
        )

    @classmethod
    def from_domain(cls, asset: ReferenceAsset) -> ReferenceAssetSchema:
        return cls(
            asset_id=asset.asset_id,
            reference_type=asset.reference_type,
            uri=asset.uri,
            crs=asset.crs,
            bounds=None if asset.bounds is None else BoundsSchema.from_domain(asset.bounds),
            metadata=asset.metadata,
        )


class ReferenceContextSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    context_id: str
    reference: ReferenceAssetSchema
    rendered_image_uri: str
    bounds: BoundsSchema
    crs: str
    pixel_size_x: float = Field(gt=0)
    pixel_size_y: float = Field(gt=0)
    width: int = Field(gt=0)
    height: int = Field(gt=0)
    feature_count: int | None = Field(default=None, ge=0)
    descriptors_uri: str | None = None
    keypoints_uri: str | None = None
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime | None = None

    @field_validator("metadata")
    @classmethod
    def reject_heavy_arrays(cls, value: dict[str, Any]) -> dict[str, Any]:
        forbidden = {"descriptors", "keypoints", "image", "array", "ndarray"}
        present = forbidden.intersection(value)
        if present:
            fields = ", ".join(sorted(present))
            msg = f"metadata não deve serializar arrays pesados: {fields}. Use *_uri."
            raise ValueError(msg)
        return value

    def to_domain(self) -> ReferenceContext:
        kwargs: dict[str, Any] = self.model_dump(exclude={"reference", "bounds"}, exclude_none=True)
        return ReferenceContext(
            **kwargs,
            reference=self.reference.to_domain(),
            bounds=self.bounds.to_domain(),
        )

    @classmethod
    def from_domain(cls, context: ReferenceContext) -> ReferenceContextSchema:
        return cls(
            context_id=context.context_id,
            reference=ReferenceAssetSchema.from_domain(context.reference),
            rendered_image_uri=context.rendered_image_uri,
            bounds=BoundsSchema.from_domain(context.bounds),
            crs=context.crs,
            pixel_size_x=context.pixel_size_x,
            pixel_size_y=context.pixel_size_y,
            width=context.width,
            height=context.height,
            feature_count=context.feature_count,
            descriptors_uri=context.descriptors_uri,
            keypoints_uri=context.keypoints_uri,
            metadata=context.metadata,
            created_at=context.created_at,
        )


class MatchCandidateSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    image_x: float
    image_y: float
    reference_x: float
    reference_y: float
    distance: float | None = Field(default=None, ge=0)
    confidence: float | None = Field(default=None, ge=0, le=1)
    accepted: bool = False
    rejection_reason: str | None = None

    def to_domain(self) -> MatchCandidate:
        return MatchCandidate(**self.model_dump())

    @classmethod
    def from_domain(cls, candidate: MatchCandidate) -> MatchCandidateSchema:
        return cls(
            image_x=candidate.image_x,
            image_y=candidate.image_y,
            reference_x=candidate.reference_x,
            reference_y=candidate.reference_y,
            distance=candidate.distance,
            confidence=candidate.confidence,
            accepted=candidate.accepted,
            rejection_reason=candidate.rejection_reason,
        )


class MatchSetSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    matcher_name: str
    candidates: tuple[MatchCandidateSchema, ...] = Field(default_factory=tuple)
    raw_match_count: int = Field(default=0, ge=0)
    inlier_count: int = Field(default=0, ge=0)
    inlier_ratio: float = Field(default=0.0, ge=0, le=1)
    rmse_px: float | None = Field(default=None, ge=0)
    median_error_px: float | None = Field(default=None, ge=0)
    p95_error_px: float | None = Field(default=None, ge=0)

    @model_validator(mode="after")
    def validate_counts(self) -> Self:
        MatchSet(
            matcher_name=self.matcher_name,
            candidates=tuple(candidate.to_domain() for candidate in self.candidates),
            raw_match_count=self.raw_match_count,
            inlier_count=self.inlier_count,
            inlier_ratio=self.inlier_ratio,
            rmse_px=self.rmse_px,
            median_error_px=self.median_error_px,
            p95_error_px=self.p95_error_px,
        )
        return self

    def to_domain(self) -> MatchSet:
        return MatchSet(
            matcher_name=self.matcher_name,
            candidates=tuple(candidate.to_domain() for candidate in self.candidates),
            raw_match_count=self.raw_match_count,
            inlier_count=self.inlier_count,
            inlier_ratio=self.inlier_ratio,
            rmse_px=self.rmse_px,
            median_error_px=self.median_error_px,
            p95_error_px=self.p95_error_px,
        )

    @classmethod
    def from_domain(cls, match_set: MatchSet) -> MatchSetSchema:
        return cls(
            matcher_name=match_set.matcher_name,
            candidates=tuple(
                MatchCandidateSchema.from_domain(item)
                for item in match_set.candidates
            ),
            raw_match_count=match_set.raw_match_count,
            inlier_count=match_set.inlier_count,
            inlier_ratio=match_set.inlier_ratio,
            rmse_px=match_set.rmse_px,
            median_error_px=match_set.median_error_px,
            p95_error_px=match_set.p95_error_px,
        )


class GeoreferenceResultSchema(BaseModel):
    model_config = ConfigDict(extra="forbid")

    image: ImageAssetSchema
    status: JobStatus
    origin: GeoreferenceOrigin | None = None
    output_uri: str | None = None
    output_bounds: BoundsSchema | None = None
    output_crs: str | None = None
    match_set: MatchSetSchema | None = None
    quality_score: float | None = Field(default=None, ge=0, le=1)
    report_uri: str | None = None
    warnings: tuple[str, ...] = Field(default_factory=tuple)
    metadata: dict[str, Any] = Field(default_factory=dict)
    created_at: datetime | None = None

    def to_domain(self) -> GeoreferenceResult:
        return GeoreferenceResult(
            image=self.image.to_domain(),
            status=self.status,
            origin=self.origin,
            output_uri=self.output_uri,
            output_bounds=None if self.output_bounds is None else self.output_bounds.to_domain(),
            output_crs=self.output_crs,
            match_set=None if self.match_set is None else self.match_set.to_domain(),
            quality_score=self.quality_score,
            report_uri=self.report_uri,
            warnings=self.warnings,
            metadata=self.metadata,
            **({} if self.created_at is None else {"created_at": self.created_at}),
        )
