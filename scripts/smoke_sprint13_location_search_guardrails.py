from __future__ import annotations

import json
import tempfile
from dataclasses import dataclass
from pathlib import Path

import numpy as np
from app.core.search import (
    LocationSearchService,
    PatchInput,
    ReferenceIndexBuilder,
)
from app.domain.geometry import Bounds


@dataclass(slots=True)
class CancelNow:
    is_canceled: bool = True


def image(value: int) -> np.ndarray:
    return np.full((16, 16, 3), value, dtype=np.uint8)


def main() -> None:
    with tempfile.TemporaryDirectory(prefix="georref_sprint13_guard_") as directory:
        root = Path(directory)
        patches = (PatchInput("p1", image(180), Bounds(-48.1, -16.1, -47.7, -15.6, "EPSG:4326")),)
        canceled = ReferenceIndexBuilder().build(
            index_id="cancelado",
            patches=patches,
            storage_dir=root / "cancelado",
            cancellation_token=CancelNow(),
        )
        result = LocationSearchService().search(
            index=canceled,
            query_id="q",
            query_image=image(180),
            search_bounds=Bounds(-74.0, -34.0, -34.0, 6.0, "EPSG:4326"),
        )
        print(
            json.dumps(
                {
                    "status": "ok",
                    "canceled_index_status": canceled.status.value,
                    "brazil_without_ready_index_reason": result.reason,
                    "rendered_whole_brazil": result.rendered_whole_brazil,
                    "prepared_index_required": result.reason
                    == "brazil_search_requires_precomputed_index",
                },
                ensure_ascii=False,
                sort_keys=True,
            )
        )


if __name__ == "__main__":
    main()
