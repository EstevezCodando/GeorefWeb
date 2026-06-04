from pathlib import Path

import pytest
from app.core.config import Settings


def test_settings_env_override(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setenv("GEORREF_ENV", "test")
    monkeypatch.setenv("GEORREF_API_PORT", "9000")

    settings = Settings()

    assert settings.env == "test"
    assert settings.api_port == 9000


def test_create_required_directories(tmp_path: Path) -> None:
    settings = Settings(
        workdir=tmp_path / "workdir",
        upload_dir=tmp_path / "uploads",
        artifact_dir=tmp_path / "artifacts",
    )

    settings.ensure_directories()

    for directory in settings.required_directories:
        assert directory.exists()
        assert directory.is_dir()
