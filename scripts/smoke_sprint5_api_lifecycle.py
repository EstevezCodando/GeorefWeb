from __future__ import annotations

import json
import time
from typing import TypeAlias, cast

import httpx

BASE_URL = "http://127.0.0.1:8000"

JsonValue: TypeAlias = (
    None
    | bool
    | int
    | float
    | str
    | list["JsonValue"]
    | dict[str, "JsonValue"]
)
JsonObject: TypeAlias = dict[str, JsonValue]


def pretty(data: JsonValue) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True)


def request_json(
    client: httpx.Client,
    method: str,
    path: str,
    *,
    expected_status: int | tuple[int, ...] = 200,
    json_body: JsonObject | None = None,
) -> JsonObject:
    response = client.request(method, f"{BASE_URL}{path}", json=json_body)
    expected = expected_status if isinstance(expected_status, tuple) else (expected_status,)
    if response.status_code not in expected:
        raise RuntimeError(
            f"{method} {path} retornou HTTP {response.status_code}.\n"
            f"Resposta:\n{response.text}"
        )
    if not response.content:
        return {}
    return cast(JsonObject, response.json())

def create_job(client: httpx.Client) -> JsonObject:
    payloads: list[JsonObject] = [
        {
            "idempotency_key": "smoke-sprint5-lifecycle",
            "images": ["upload://smoke-image-001"],
            "reference": {
                "type": "raster",
                "uri": "asset://smoke-reference",
            },
            "config": {
                "mode": "smoke",
            },
        },
        {
            "idempotency_key": "smoke-sprint5-lifecycle",
            "image_ids": ["smoke-image-001"],
            "reference_id": "smoke-reference",
        },
        {
            "idempotency_key": "smoke-sprint5-lifecycle",
            "name": "smoke sprint 5 lifecycle",
        },
    ]

    last_error = ""
    for payload in payloads:
        response = client.post(f"{BASE_URL}/api/v1/georeferencing/jobs", json=payload)
        if response.status_code in {200, 201, 202}:
            return cast(JsonObject, response.json())
        last_error = f"HTTP {response.status_code}: {response.text}"

    raise RuntimeError(f"Nenhum payload de criação de job foi aceito. Último erro: {last_error}")


def extract_job_id(created: JsonObject) -> str:
    candidates = [
        created.get("job_id"),
        created.get("id"),
        created.get("job", {}).get("id") if isinstance(created.get("job"), dict) else None,
        created.get("job", {}).get("job_id") if isinstance(created.get("job"), dict) else None,
    ]
    for candidate in candidates:
        if isinstance(candidate, str) and candidate:
            return candidate
    raise RuntimeError(f"Não consegui extrair job_id da resposta:\n{pretty(created)}")


def main() -> None:
    with httpx.Client(timeout=10.0) as client:
        health = request_json(client, "GET", "/health")
        print("health:")
        print(pretty(health))

        created = create_job(client)
        print("\ncreated job:")
        print(pretty(created))

        job_id = extract_job_id(created)
        print(f"\njob_id: {job_id}")

        duplicated = create_job(client)
        duplicated_job_id = extract_job_id(duplicated)
        print(f"idempotent job_id: {duplicated_job_id}")

        if duplicated_job_id != job_id:
            print("AVISO: idempotência não retornou o mesmo job_id.")

        for attempt in range(10):
            status = request_json(client, "GET", f"/api/v1/jobs/{job_id}")
            print(f"\nstatus attempt {attempt + 1}:")
            print(pretty(status))

            job_status = str(status.get("status") or status.get("state") or "").lower()
            if job_status in {"succeeded", "failed", "canceled", "error"}:
                break
            time.sleep(0.5)

        logs = request_json(client, "GET", f"/api/v1/jobs/{job_id}/logs")
        print("\nlogs:")
        print(pretty(logs))

        artifacts = request_json(client, "GET", f"/api/v1/jobs/{job_id}/artifacts")
        print("\nartifacts:")
        print(pretty(artifacts))

        cancel = request_json(
            client,
            "POST",
            f"/api/v1/jobs/{job_id}/cancel",
            expected_status=(200, 202, 409),
        )
        print("\ncancel response:")
        print(pretty(cancel))


if __name__ == "__main__":
    main()