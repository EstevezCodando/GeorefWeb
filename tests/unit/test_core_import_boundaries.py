from __future__ import annotations

from pathlib import Path


def test_core_domain_application_do_not_import_qgis_or_pyqt() -> None:
    roots = [Path("app/core"), Path("app/domain"), Path("app/application")]
    forbidden = ("import qgis", "from qgis", "import PyQt", "from PyQt")
    offenders: list[str] = []
    for root in roots:
        for file_path in root.rglob("*.py"):
            text = file_path.read_text(encoding="utf-8")
            if any(token in text for token in forbidden):
                offenders.append(str(file_path))

    assert offenders == []
