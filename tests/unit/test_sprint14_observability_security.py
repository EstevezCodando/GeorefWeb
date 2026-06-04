from __future__ import annotations

import os
from pathlib import Path

from app.core.ai_matching.install_check import check_ai_matchers
from app.core.maintenance.artifacts import backup_directory, expire_artifacts
from app.core.maintenance.audit import audit_tile_source
from app.core.observability.metrics import MetricsCollector, emit_opentelemetry_metric
from app.core.security.limits import (
    FixedWindowRateLimiter,
    RateLimitExceededError,
    UploadTooLargeError,
    enforce_upload_size,
)
from app.core.security.redaction import REDACTED, sanitize_mapping
from app.core.tiling.types import TileSource, TileSourceKind


def test_redaction_masks_credentials() -> None:
    payload = {
        "api_key": "secret",
        "url": "https://example.test/tile?token=abc&x=1",
        "nested": {"Authorization": "Bearer abcdef"},
    }
    sanitized = sanitize_mapping(payload)
    assert sanitized["api_key"] == REDACTED
    assert "token=***REDACTED***" in str(sanitized["url"])
    assert sanitized["nested"]["Authorization"] == "Bearer ***REDACTED***"


def test_metrics_collector_emits_sanitized_metrics() -> None:
    collector = MetricsCollector()
    collector.record_phase("render", 12.5, metadata={"password": "secret"})
    snapshot = collector.snapshot(())
    assert snapshot.phase_metrics[0].metadata["password"] == REDACTED
    event = emit_opentelemetry_metric("georref.phase.duration", 12.5, {"token": "abc"})
    assert event["attributes"]["token"] == REDACTED


def test_rate_limit_and_upload_limit() -> None:
    limiter = FixedWindowRateLimiter(max_requests=1, window_seconds=60)
    limiter.check("u")
    try:
        limiter.check("u")
    except RateLimitExceededError:
        blocked = True
    else:
        blocked = False
    assert blocked
    try:
        enforce_upload_size(2, 1)
    except UploadTooLargeError:
        too_large = True
    else:
        too_large = False
    assert too_large


def test_expiration_and_backup(tmp_path: Path) -> None:
    source = tmp_path / "artifacts"
    source.mkdir()
    file_path = source / "old.txt"
    file_path.write_text("abc", encoding="utf-8")
    os.utime(file_path, (946684800, 946684800))
    backup = backup_directory(source, tmp_path / "backup")
    expired = expire_artifacts(source, older_than_days=1)
    assert backup.copied_count == 1
    assert expired.expired_count == 1
    assert not file_path.exists()


def test_source_audit_blocks_google_without_key() -> None:
    source = TileSource(
        id="google-satellite",
        kind=TileSourceKind.XYZ,
        url_template="https://example.test/{z}/{x}/{y}.png",
        provider="Google Satellite",
        accepted_terms=True,
    )
    findings = audit_tile_source(source)
    codes = {finding.code for finding in findings}
    assert "commercial_satellite_without_user_key" in codes


def test_ai_install_report_is_serializable() -> None:
    report = check_ai_matchers().to_json()
    assert "matchers" in report
    assert isinstance(report["matchers"], list)


def test_ai_install_report_lists_known_matchers() -> None:
    report = check_ai_matchers()
    payload = report.to_json()
    names = [m["name"] for m in payload.get("matchers", [])]
    assert any(n in names for n in ("lightglue", "efficientloftr", "matchanything"))
