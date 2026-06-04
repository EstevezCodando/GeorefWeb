from __future__ import annotations

import re
from collections.abc import Mapping

JsonScalar = None | bool | int | float | str
JsonValue = JsonScalar | list["JsonValue"] | dict[str, "JsonValue"]

_SECRET_KEY_RE = re.compile(r"(token|secret|password|passwd|apikey|api_key|key|credential)", re.I)
_BEARER_RE = re.compile(r"Bearer\s+[A-Za-z0-9._\-+/=]+", re.I)
_URL_SECRET_RE = re.compile(r"([?&](?:key|api_key|token|signature|access_token)=)[^&\s]+", re.I)

REDACTED = "***REDACTED***"


def mask_secret(value: str) -> str:
    masked = _BEARER_RE.sub(f"Bearer {REDACTED}", value)
    return _URL_SECRET_RE.sub(lambda match: f"{match.group(1)}{REDACTED}", masked)


def sanitize_mapping(payload: Mapping[str, object]) -> dict[str, JsonValue]:
    return {str(key): sanitize_value(str(key), value) for key, value in payload.items()}


def sanitize_value(key: str, value: object) -> JsonValue:
    if _SECRET_KEY_RE.search(key):
        return REDACTED
    if isinstance(value, str):
        return mask_secret(value)
    if isinstance(value, Mapping):
        return sanitize_mapping(value)
    if isinstance(value, list):
        return [sanitize_value(key, item) for item in value]
    if isinstance(value, tuple):
        return [sanitize_value(key, item) for item in value]
    if value is None or isinstance(value, bool | int | float):
        return value
    return str(value)


__all__ = ["REDACTED", "mask_secret", "sanitize_mapping", "sanitize_value"]
