from __future__ import annotations

import json

import httpx

BASE_URL = "http://127.0.0.1:8000"

EXPECTED_PATHS = [
    "/api/v1/georeferencing/jobs",
    "/api/v1/jobs/{job_id}",
    "/api/v1/jobs/{job_id}/cancel",
    "/api/v1/jobs/{job_id}/artifacts",
    "/api/v1/jobs/{job_id}/artifacts/{artifact_name}",
    "/api/v1/jobs/{job_id}/logs",
]


def main() -> None:
    response = httpx.get(f"{BASE_URL}/openapi.json", timeout=10.0)
    response.raise_for_status()

    openapi = response.json()
    paths = openapi.get("paths", {})

    print("Sprint 5 OpenAPI paths:")
    for path in EXPECTED_PATHS:
        exists = path in paths
        print(f"{'OK' if exists else 'MISSING'} {path}")
        if exists:
            print(json.dumps(paths[path], ensure_ascii=False, indent=2, sort_keys=True))

    missing = [path for path in EXPECTED_PATHS if path not in paths]
    if missing:
        raise RuntimeError(f"Endpoints ausentes no OpenAPI: {missing}")


if __name__ == "__main__":
    main()