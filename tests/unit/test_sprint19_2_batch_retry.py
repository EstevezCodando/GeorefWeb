from __future__ import annotations

from app.core.georeferencing import RealReferenceJobInput
from app.core.tiling.types import TileSourceKind
from app.domain.geometry import Bounds
from app.workers.tasks import (
    _candidate_config_from_payload,
    _retry_config_for_failed_image,
    _should_retry_failed_image,
)


def _reference(area: str = "large") -> RealReferenceJobInput:
    if area == "large":
        bounds = Bounds(
            minx=-5342825.798358778,
            miny=-1517823.9820498126,
            maxx=-5287728.662155807,
            maxy=-1460224.3908780192,
            crs="EPSG:3857",
        )
    else:
        bounds = Bounds(
            minx=-5342134.796798534,
            miny=-1517394.2594593456,
            maxx=-5318469.284372136,
            maxy=-1494847.2473374545,
            crs="EPSG:3857",
        )
    return RealReferenceJobInput(
        source_id="local_mbtiles",
        kind=TileSourceKind.XYZ,
        url_template="mbtiles://local",
        bounds=bounds,
        accepted_terms=True,
        provider="MBTiles local",
        zoom=13,
        max_tiles=10_000,
    )


def _payload(image_count: int, config: dict[str, object] | None = None) -> dict[str, object]:
    return {
        "images": [f"upload://image-{index}" for index in range(image_count)],
        "aoi": {
            "crs": "EPSG:3857",
            "geometry": {
                "type": "Polygon",
                "coordinates": [
                    [
                        [-5342825.798358778, -1517823.9820498126],
                        [-5287728.662155807, -1517823.9820498126],
                        [-5287728.662155807, -1460224.3908780192],
                        [-5342825.798358778, -1460224.3908780192],
                        [-5342825.798358778, -1517823.9820498126],
                    ]
                ],
            },
        },
        "config": {"mode": "balanced", **(config or {})},
    }


def _near_miss_attempt() -> list[dict[str, object]]:
    return [
        {
            "status": "needs_review",
            "raw_matches": 24,
            "inliers": 3,
            "inlier_ratio": 0.04,
            "verifier_status": "needs_review",
        }
    ]


def test_sprint19_2_balanced_keeps_small_default_budget() -> None:
    config = _candidate_config_from_payload(_payload(4), _reference("large"))

    assert config.max_candidates == 4
    assert config.mosaic_retry_radii == (0, 1)
    assert config.preprocess_modes == ("gray",)
    assert config.max_attempts_per_image == 40
    assert config.max_classical_attempts_per_image == 32


def test_sprint19_2_explicit_max_candidates_is_respected() -> None:
    config = _candidate_config_from_payload(
        _payload(4, {"max_candidates": 6}),
        _reference("large"),
    )

    assert config.max_candidates == 6


def test_sprint19_2_retry_config_expands_only_for_near_miss() -> None:
    initial = _candidate_config_from_payload(_payload(2), _reference("small"))
    retry = _retry_config_for_failed_image(initial, _reference("small"), _payload(2))

    assert not _should_retry_failed_image(initial, retry, attempts=[])
    assert _should_retry_failed_image(initial, retry, attempts=_near_miss_attempt())
    assert retry.max_candidates > initial.max_candidates
    assert retry.mosaic_retry_radii == (0, 1)
    assert retry.preprocess_modes == ("gray",)
    assert retry.max_attempts_per_image == 8


def test_sprint19_4a_strict_retry_keeps_controlled_budget() -> None:
    payload = _payload(2)
    payload["config"]["mode"] = "strict"

    initial = _candidate_config_from_payload(payload, _reference("small"))
    retry = _retry_config_for_failed_image(initial, _reference("small"), payload)

    assert _should_retry_failed_image(initial, retry, attempts=_near_miss_attempt())
    assert retry.mosaic_retry_radii == (0, 1, 2)
    assert retry.preprocess_modes == ("gray", "gray_clahe_edges")
    assert retry.max_attempts_per_image == 16


def test_sprint19_4a_balanced_retry_allows_explicit_mosaic_7x7() -> None:
    payload = _payload(2)
    payload["config"]["mode"] = "balanced"
    payload["config"]["retry_mosaic_retry_radii"] = [0, 1, 2, 3]

    initial = _candidate_config_from_payload(payload, _reference("small"))
    retry = _retry_config_for_failed_image(initial, _reference("small"), payload)

    assert 3 in retry.mosaic_retry_radii
