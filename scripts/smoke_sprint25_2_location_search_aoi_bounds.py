from __future__ import annotations

# ruff: noqa: E402
import json
import sys
import tempfile
from pathlib import Path

import cv2
import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.application.location_search import LocationSearchRegistry
from app.domain.geometry import Bounds, bounds_to_epsg3857


def main() -> None:
    with tempfile.TemporaryDirectory() as tmp:
        root = Path(tmp) / "reference_indexes"
        upload_dir = Path(tmp) / "uploads"
        registry = LocationSearchRegistry(root=root, upload_dir=upload_dir)

        index = registry.build_fixture_index(index_id="smoke-25-2-aoi-bounds")

        rio_asset = _write_upload(
            upload_dir,
            upload_id="rio-query",
            filename="rio_query.png",
            image=_solid_patch(80),
        )
        brasilia_like_asset = _write_upload(
            upload_dir,
            upload_id="brasilia-like-query",
            filename="brasilia_like_query.png",
            image=_solid_patch(180),
        )

        brasilia_bounds = Bounds(
            minx=-48.2,
            miny=-16.2,
            maxx=-47.6,
            maxy=-15.5,
            crs="EPSG:4326",
        )

        unrestricted = registry.search_uploaded_batch(
            index_id=index.index_id,
            query_asset_uris=(rio_asset,),
            max_candidates_per_image=10,
            cluster_distance_meters=5000.0,
            min_images_supporting_cluster=1,
        )
        unrestricted_ids = _candidate_patch_ids(unrestricted)
        if "rio-001" not in unrestricted_ids:
            raise AssertionError(
                "Controle do smoke inválido: sem search_bounds, a query Rio deveria "
                f"encontrar rio-001. Resultado: {json.dumps(sorted(unrestricted_ids))}"
            )

        bounded_step3 = registry.search_uploaded_batch(
            index_id=index.index_id,
            query_asset_uris=(rio_asset,),
            max_candidates_per_image=10,
            cluster_distance_meters=5000.0,
            min_images_supporting_cluster=1,
            search_bounds=brasilia_bounds,
        )
        _assert_candidates_inside_bounds(
            bounded_step3,
            brasilia_bounds,
            forbidden_patch_ids={"rio-001", "manaus-001"},
            context="Etapa 3 simulada com 1 imagem",
        )

        bounded_step4 = registry.search_uploaded_batch(
            index_id=index.index_id,
            query_asset_uris=(rio_asset, brasilia_like_asset),
            max_candidates_per_image=10,
            cluster_distance_meters=5000.0,
            min_images_supporting_cluster=1,
            search_bounds=brasilia_bounds,
        )
        _assert_candidates_inside_bounds(
            bounded_step4,
            brasilia_bounds,
            forbidden_patch_ids={"rio-001", "manaus-001"},
            context="Etapa 4 simulada com múltiplas imagens",
        )

    print("Sprint 25.2 location search AOI bounds smoke OK")


def _write_upload(
    upload_dir: Path,
    *,
    upload_id: str,
    filename: str,
    image: np.ndarray,
) -> str:
    directory = upload_dir / "images" / upload_id
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / filename
    bgr = cv2.cvtColor(image, cv2.COLOR_RGB2BGR)
    if not cv2.imwrite(str(path), bgr):
        raise RuntimeError(f"Falha ao gravar imagem de smoke: {path}")
    return f"upload://{upload_id}"


def _solid_patch(value: int) -> np.ndarray:
    image = np.full((32, 32, 3), value, dtype=np.uint8)
    image[8:24, 14:18, :] = min(255, value + 40)
    image[14:18, 8:24, :] = max(0, value - 40)
    return image


def _candidate_patch_ids(result: object) -> set[str]:
    patch_ids: set[str] = set()
    images = result.images
    for image in images:
        for candidate in image.candidates:
            patch_ids.add(str(candidate.patch_id))
    return patch_ids


def _assert_candidates_inside_bounds(
    result: object,
    expected_bounds: Bounds,
    *,
    forbidden_patch_ids: set[str],
    context: str,
) -> None:
    expected_3857 = bounds_to_epsg3857(expected_bounds)
    images = result.images

    candidate_count = 0
    for image in images:
        for candidate in image.candidates:
            candidate_count += 1
            if candidate.patch_id in forbidden_patch_ids:
                raise AssertionError(
                    f"{context}: candidato fora da AOI retornado indevidamente: "
                    f"{candidate.patch_id}"
                )
            candidate_3857 = bounds_to_epsg3857(candidate.bounds)
            if not _intersects(candidate_3857, expected_3857):
                raise AssertionError(
                    f"{context}: candidato não intersecta AOI. "
                    f"patch={candidate.patch_id}, "
                    f"candidate={candidate_3857}, expected={expected_3857}"
                )

    if candidate_count == 0:
        raise AssertionError(
            f"{context}: search_bounds filtrou tudo; esperado ao menos 1 candidato."
        )


def _intersects(left: Bounds, right: Bounds) -> bool:
    return not (
        left.maxx < right.minx
        or left.minx > right.maxx
        or left.maxy < right.miny
        or left.miny > right.maxy
    )


if __name__ == "__main__":
    main()