from __future__ import annotations

# ruff: noqa: E402
import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from app.core.ai_matching import check_ai_matchers, parse_ai_matching_config


def main() -> None:
    parser = argparse.ArgumentParser(
        description="Verifica matchers IA opcionais sem carregar modelos."
    )
    parser.add_argument(
        "--json",
        action="store_true",
        help="Mantido por compatibilidade; saída já é JSON.",
    )
    parser.add_argument(
        "--config",
        type=Path,
        help="Arquivo JSON opcional com chaves ai_*/lightglue_*/efficientloftr_*/matchanything_*.",
    )
    args = parser.parse_args()
    payload = _read_config(args.config)
    config = parse_ai_matching_config(
        payload,
        processing_mode=str(payload.get("mode") or "diagnostic"),
    )
    report = check_ai_matchers(config)
    print(json.dumps(report.to_json(), ensure_ascii=False, indent=2, sort_keys=True))


def _read_config(path: Path | None) -> dict[str, object]:
    if path is None:
        return {}
    data = json.loads(path.read_text(encoding="utf-8-sig"))
    if not isinstance(data, dict):
        raise SystemExit("Config deve ser um objeto JSON.")
    return dict(data)


if __name__ == "__main__":
    main()
