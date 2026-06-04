"""Verifica a instalação dos matchers de IA disponíveis.

Usa o sistema de produção app.core.ai_matching (substitui o script legado
que usava app.core.ai_matchers.loaders.check_ai_installation).
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from app.core.ai_matching.install_check import check_ai_matchers


def main() -> None:
    report = check_ai_matchers()
    print(json.dumps(report.to_json(), ensure_ascii=False, indent=2, sort_keys=True))


if __name__ == "__main__":
    main()
