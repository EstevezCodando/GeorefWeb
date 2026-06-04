from __future__ import annotations

import json
import time
from pathlib import Path
from typing import TypeAlias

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


def extract_job_id(created: JsonObject) -> str:
    for key in ("job_id", "id"):
        value = created.get(key)
        if isinstance(value, str) and value:
            return value

    job = created.get("job")
    if isinstance(job, dict):
        for key in ("job_id", "id"):
            value = job.get(key)
            if isinstance(value, str) and value:
                return value

    raise RuntimeError(f"Não consegui extrair job_id de:\n{pretty(created)}")


def create_job(client: httpx.Client) -> str:
    payload = {
        "idempotency_key": f"smoke-sprint5-artifact-{int(time.time())}",
        "images": ["upload://smoke-image-artifact"],
        "reference": {
            "type": "raster",
            "uri": "asset://smoke-reference",
        },
        "config": {
            "mode": "smoke",
        },
    }
    response = client.post(f"{BASE_URL}/api/v1/georeferencing/jobs", json=payload)

    if response.status_code not in {200, 201, 202}:
        fallback_payload = {
            "idempotency_key": payload["idempotency_key"],
            "name": "smoke sprint 5 artifact",
        }
        response = client.post(f"{BASE_URL}/api/v1/georeferencing/jobs", json=fallback_payload)

    if response.status_code not in {200, 201, 202}:
        raise RuntimeError(f"Falha ao criar job: HTTP {response.status_code}\n{response.text}")

    return extract_job_id(response.json())


def normalize_artifacts(data: JsonValue) -> list[JsonObject]:
    if isinstance(data, list):
        return [item for item in data if isinstance(item, dict)]

    if isinstance(data, dict):
        for key in ("artifacts", "items", "files"):
            value = data.get(key)
            if isinstance(value, list):
                return [item for item in value if isinstance(item, dict)]

    return []


def artifact_name(artifact: JsonObject) -> str | None:
    for key in ("name", "filename", "artifact_name", "path"):
        value = artifact.get(key)
        if isinstance(value, str) and value:
            return Path(value).name
    return None


def main() -> None:
    output_dir = Path("workdir/smoke_sprint5_downloads")
    output_dir.mkdir(parents=True, exist_ok=True)

    with httpx.Client(timeout=15.0) as client:
        job_id = create_job(client)
        print(f"job_id: {job_id}")

        for _ in range(10):
            status_response = client.get(f"{BASE_URL}/api/v1/jobs/{job_id}")
            print("status:", status_response.status_code, status_response.text)
            time.sleep(0.5)

        response = client.get(f"{BASE_URL}/api/v1/jobs/{job_id}/artifacts")
        if response.status_code != 200:
            raise RuntimeError(
                f"Falha ao listar artefatos: HTTP {response.status_code}\n"
                f"{response.text}"
            )

        artifacts_response = response.json()
        print("\nartifacts:")
        print(pretty(artifacts_response))

        artifacts = normalize_artifacts(artifacts_response)
        if not artifacts:
            print("\nNenhum artefato disponível para download neste smoke test.")
            return

        name = artifact_name(artifacts[0])
        if name is None:
            print("\nO primeiro artefato não possui nome identificável.")
            return

        download_response = client.get(f"{BASE_URL}/api/v1/jobs/{job_id}/artifacts/{name}")
        if download_response.status_code != 200:
            raise RuntimeError(
                f"Falha ao baixar artefato {name}: "
                f"HTTP {download_response.status_code}\n{download_response.text}"
            )

        output_path = output_dir / name
        output_path.write_bytes(download_response.content)
        print(f"\nartifact downloaded: {output_path}")
        print(f"bytes: {output_path.stat().st_size}")


if __name__ == "__main__":
    main()