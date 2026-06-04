from __future__ import annotations

# ruff: noqa: E402
import argparse
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.core.ai_matching import AIMatchingInput, parse_ai_matching_config, run_ai_matchers
from app.core.search.index import PatchInput
from app.domain.geometry import Bounds


def main() -> None:
    parser = argparse.ArgumentParser(
        description=(
            "Pré-carrega pesos LightGlue de forma explícita. "
            "Pode acessar a internet/cache do PyTorch conforme instalação local."
        )
    )
    parser.add_argument(
        "--extractor",
        choices=("superpoint", "disk", "aliked"),
        default="superpoint",
    )
    parser.add_argument("--device", choices=("auto", "cpu", "cuda"), default="cpu")
    parser.add_argument("--max-keypoints", type=int, default=128)
    args = parser.parse_args()

    config = parse_ai_matching_config(
        {
            "ai_enabled": True,
            "ai_policy": "diagnostic_only",
            "ai_matchers": ["lightglue"],
            "ai_device": args.device,
            "ai_fallback_device": "cpu",
            "ai_max_image_side": 128,
            "ai_max_matches": 32,
            "ai_max_seconds_per_pair": 300,
            "lightglue_extractor": args.extractor,
            "lightglue_max_keypoints": args.max_keypoints,
            "lightglue_allow_download": True,
        },
        processing_mode="diagnostic",
    )
    source, reference = _images()
    payload = AIMatchingInput(
        source_image=source,
        reference_image=reference,
        patch=_patch(reference),
        image_index=None,
        candidate_rank=1,
        source_asset_uri="precache://lightglue",
        classical_attempt={"status": "rejected", "reason": "precache"},
        max_image_side=config.max_image_side,
        max_matches=config.max_matches,
        device="cpu" if args.device == "auto" else args.device,
    )
    output = run_ai_matchers(payload, config)[0]
    print(json.dumps(output.to_json(), ensure_ascii=False, indent=2, sort_keys=True))
    if output.status == "ai_unavailable":
        raise SystemExit(1)


def _images() -> tuple[np.ndarray, np.ndarray]:
    source = np.zeros((96, 96, 3), dtype=np.uint8)
    gradient = np.linspace(0, 255, 96, dtype=np.uint8)
    source[:, :, 0] = gradient[None, :]
    source[:, :, 1] = gradient[:, None]
    reference = source.copy()
    return source, reference


def _patch(reference: np.ndarray) -> PatchInput:
    return PatchInput(
        patch_id="precache-lightglue-z0-x0-y0",
        image=reference,
        bounds=Bounds(minx=0.0, miny=0.0, maxx=96.0, maxy=96.0, crs="EPSG:3857"),
        source_id="precache-lightglue",
        zoom=0,
        quality_score=1.0,
    )


if __name__ == "__main__":
    main()
