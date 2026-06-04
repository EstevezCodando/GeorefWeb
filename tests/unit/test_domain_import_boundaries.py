from pathlib import Path


def test_domain_does_not_import_qgis_or_pyqt() -> None:
    domain_dir = Path("app/domain")
    forbidden = ("qgis", "PyQt", "PyQt5", "PyQt6")

    offenders: list[str] = []
    for path in domain_dir.rglob("*.py"):
        text = path.read_text(encoding="utf-8")
        if any(token in text for token in forbidden):
            offenders.append(str(path))

    assert offenders == []
