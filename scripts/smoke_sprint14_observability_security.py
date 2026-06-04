from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import os
import tempfile

from app.core.maintenance.artifacts import backup_directory, expire_artifacts
from app.core.observability.metrics import MetricsCollector, emit_opentelemetry_metric
from app.core.security.limits import (
    FixedWindowRateLimiter,
    RateLimitExceededError,
    enforce_upload_size,
)
from app.core.security.redaction import REDACTED, sanitize_mapping


def main() -> None:
    collector = MetricsCollector()
    with collector.measure_phase(
        "smoke_phase",
        metadata={"api_key": "secret-value", "url": "https://x.test/?token=abc"},
    ):
        sum(range(10))
    metric = collector.phase_metrics[0]
    assert metric.metadata["api_key"] == REDACTED
    assert str(metric.metadata["url"]).endswith(f"token={REDACTED}")

    limiter = FixedWindowRateLimiter(max_requests=1, window_seconds=60)
    limiter.check("user-a")
    blocked = False
    try:
        limiter.check("user-a")
    except RateLimitExceededError:
        blocked = True
    assert blocked

    upload_blocked = False
    try:
        enforce_upload_size(11, 10)
    except RuntimeError:
        upload_blocked = True
    assert upload_blocked

    otel = emit_opentelemetry_metric("georref.test", 1.0, {"password": "secret"})
    assert otel["attributes"]["password"] == REDACTED

    with tempfile.TemporaryDirectory(prefix="georref_sprint14_") as tmp:
        root = Path(tmp) / "artifacts"
        root.mkdir()
        old = root / "old.txt"
        old.write_text("old", encoding="utf-8")
        old_time = 946684800  # 2000-01-01
        os.utime(old, (old_time, old_time))
        backup = backup_directory(root, Path(tmp) / "backup")
        expired = expire_artifacts(root, older_than_days=1)
        assert backup.copied_count == 1
        assert expired.expired_count == 1

    snapshot = collector.snapshot(())
    output = {
        "status": "ok",
        "phase_count": len(snapshot.phase_metrics),
        "rate_limit_blocked": blocked,
        "upload_blocked": upload_blocked,
        "redacted": sanitize_mapping({"HF_TOKEN": "abc"})["HF_TOKEN"],
        "backup_copied": backup.copied_count,
        "expired_count": expired.expired_count,
        "otel_emitted": otel["emitted"],
    }
    print(json.dumps(output, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
