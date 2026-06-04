from __future__ import annotations

import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def _read(path: str) -> str:
    return (ROOT / path).read_text(encoding="utf-8")


def _assert_contains(path: str, token: str) -> None:
    text = _read(path)
    if token not in text:
        raise AssertionError(f"Token ausente em {path}: {token}")


def _assert_not_contains(path: str, token: str) -> None:
    text = _read(path)
    if token in text:
        raise AssertionError(f"Token proibido em {path}: {token}")


def main() -> None:
    _assert_not_contains("app/core/ai_matching/config.py", "ai_disabled_in_fast_mode")
    _assert_contains(
        "app/core/ai_matching/config.py",
        "ai_enabled_in_fast_mode_explicitly_respected",
    )
    _assert_contains("app/core/georeferencing/candidate_pipeline.py", "_GLOBAL_AI_OUTPUT_CACHE")
    _assert_contains("app/core/georeferencing/candidate_pipeline.py", "adaptive_max_rmse_px")
    _assert_contains("app/workers/tasks.py", "default_mosaic_retry_radii = (0, 1, 2)")
    _assert_contains("app/workers/tasks.py", "near_miss_escalation")
    _assert_contains(
        "app/workers/tasks.py",
        "max_levels = _optional_int(fallback.get(\"max_levels\"), 2)",
    )
    _assert_contains("app/application/jobs.py", "recovery_is_real_georeferencing_job")
    _assert_contains("app/application/jobs.py", "recovery_plan.json")
    _assert_contains("app/core/ai_matching/efficientloftr_adapter.py", "_pad_to_multiple")
    _assert_contains("app/core/ai_matching/efficientloftr_adapter.py", "_filter_unpadded_matches")
    _assert_contains("README.md", "Patch 29.3")
    for path in (
        "app/core/ai_matching/config.py",
        "app/core/georeferencing/candidate_pipeline.py",
        "app/workers/tasks.py",
        "app/application/jobs.py",
        "app/core/ai_matching/efficientloftr_adapter.py",
        "scripts/smoke_patch29_3_strategy_recovery.py",
    ):
        ast.parse(_read(path))
    print("Patch 29.3 strategy/recovery smoke OK")


if __name__ == "__main__":
    main()
