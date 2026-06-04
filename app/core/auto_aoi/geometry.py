from __future__ import annotations

from collections.abc import Sequence

from app.domain.geometry import Bounds, bounds_to_epsg3857, transform_bounds


def bounds_area_m2(bounds: Bounds) -> float:
    bounds_3857 = bounds_to_epsg3857(bounds)
    return max(0.0, bounds_3857.width * bounds_3857.height)


def bounds_intersection(left: Bounds, right: Bounds) -> Bounds | None:
    left_3857 = bounds_to_epsg3857(left)
    right_3857 = bounds_to_epsg3857(right)
    minx = max(left_3857.minx, right_3857.minx)
    miny = max(left_3857.miny, right_3857.miny)
    maxx = min(left_3857.maxx, right_3857.maxx)
    maxy = min(left_3857.maxy, right_3857.maxy)
    if minx >= maxx or miny >= maxy:
        return None
    return Bounds(minx=minx, miny=miny, maxx=maxx, maxy=maxy, crs="EPSG:3857")


def bounds_intersects(left: Bounds, right: Bounds) -> bool:
    return bounds_intersection(left, right) is not None


def bounds_union(bounds: Sequence[Bounds]) -> Bounds | None:
    if not bounds:
        return None
    converted = [bounds_to_epsg3857(item) for item in bounds]
    return Bounds(
        minx=min(item.minx for item in converted),
        miny=min(item.miny for item in converted),
        maxx=max(item.maxx for item in converted),
        maxy=max(item.maxy for item in converted),
        crs="EPSG:3857",
    )


def buffer_bounds(
    bounds: Bounds,
    *,
    buffer_percent: float,
    min_buffer_m: float,
    max_buffer_m: float | None,
) -> Bounds:
    bounds_3857 = bounds_to_epsg3857(bounds)
    buffer_x = max(bounds_3857.width * buffer_percent, min_buffer_m)
    buffer_y = max(bounds_3857.height * buffer_percent, min_buffer_m)
    if max_buffer_m is not None:
        buffer_x = min(buffer_x, max_buffer_m)
        buffer_y = min(buffer_y, max_buffer_m)
    return Bounds(
        minx=bounds_3857.minx - buffer_x,
        miny=bounds_3857.miny - buffer_y,
        maxx=bounds_3857.maxx + buffer_x,
        maxy=bounds_3857.maxy + buffer_y,
        crs="EPSG:3857",
    )


def finalize_operational_bounds(
    base_bounds: Bounds,
    *,
    original_aoi: Bounds,
    buffer_percent: float,
    min_buffer_m: float,
    max_buffer_m: float | None,
    clamp_to_original_aoi: bool,
) -> Bounds | None:
    buffered = buffer_bounds(
        base_bounds,
        buffer_percent=buffer_percent,
        min_buffer_m=min_buffer_m,
        max_buffer_m=max_buffer_m,
    )
    if not clamp_to_original_aoi:
        return buffered
    return bounds_intersection(buffered, original_aoi)


def reproject_bounds(bounds: Bounds, target_crs: str) -> Bounds:
    return transform_bounds(bounds, target_crs)
