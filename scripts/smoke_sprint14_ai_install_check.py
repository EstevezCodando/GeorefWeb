"""Smoke test da verificação de instalação dos matchers IA.

Migrado do sistema legado app.core.ai_matchers para app.core.ai_matching.
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.ai_matching.install_check import check_ai_matchers


def main() -> None:
    report = check_ai_matchers()
    report_json = report.to_json()

    matchers = report_json.get("matchers", [])
    missing_count = sum(1 for m in matchers if not m.get("available", False))
    available_count = sum(1 for m in matchers if m.get("available", False))

    output = {
        "status": "ok",
        "total_matchers": len(matchers),
        "available_count": available_count,
        "missing_count": missing_count,
        "matchers": [
            {
                "name": m["name"],
                "available": m.get("available", False),
                "missing_modules": m.get("missing_modules", []),
            }
            for m in matchers
        ],
    }
    print(json.dumps(output, ensure_ascii=False, sort_keys=True))


if __name__ == "__main__":
    main()
