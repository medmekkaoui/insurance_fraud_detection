"""Register the PostgreSQL Debezium connector against the local Kafka Connect API."""

from __future__ import annotations

import json
import os
import sys
import time
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from spark.storage import load_project_env


def request_json(url: str, method: str, body: dict | None = None) -> tuple[int, object]:
    payload = None if body is None else json.dumps(body).encode("utf-8")
    request = Request(
        url,
        data=payload,
        method=method,
        headers={"Content-Type": "application/json"},
    )
    try:
        with urlopen(request, timeout=10) as response:
            raw = response.read()
            return response.status, json.loads(raw) if raw else {}
    except HTTPError as exc:
        raw = exc.read()
        detail = raw.decode("utf-8", "replace")
        raise RuntimeError(f"Kafka Connect returned HTTP {exc.code}: {detail}") from exc


def connector_config() -> dict[str, str]:
    password = os.environ.get("CLAIMS_DB_PASSWORD", "claims_dev_only")
    return {
        "connector.class": "io.debezium.connector.postgresql.PostgresConnector",
        "database.hostname": os.environ.get("CLAIMS_DB_HOST", "localhost"),
        "database.port": os.environ.get("CLAIMS_DB_PORT", "5433"),
        "database.user": os.environ.get("CLAIMS_DB_USER", "claims"),
        "database.password": password,
        "database.dbname": os.environ.get("CLAIMS_DB_NAME", "insurance"),
        "topic.prefix": "claims-cdc",
        "plugin.name": "pgoutput",
        "slot.name": "claims_cdc_slot",
        "publication.name": "claims_publication",
        "publication.autocreate.mode": "filtered",
        "schema.include.list": "insurance",
        "table.include.list": "insurance.claims",
        "snapshot.mode": "initial",
        "decimal.handling.mode": "double",
        "tombstones.on.delete": "false",
        "heartbeat.interval.ms": "10000",
    }


def main() -> int:
    load_project_env()
    base = os.environ.get("DEBEZIUM_CONNECT_URL", "http://localhost:8083").rstrip("/")
    name = "insurance-claims-postgres"
    deadline = time.monotonic() + 180
    while True:
        try:
            status, _ = request_json(
                f"{base}/connectors/{name}/config", "PUT", connector_config()
            )
            print(f"Connecteur Debezium enregistré ou mis à jour (HTTP {status})")
            return 0
        except (URLError, TimeoutError) as exc:
            if time.monotonic() >= deadline:
                print(f"Kafka Connect reste inaccessible : {exc}", file=sys.stderr)
                return 1
            time.sleep(3)
        except Exception as exc:
            print(f"Échec d'enregistrement du connecteur : {exc}", file=sys.stderr)
            return 1


if __name__ == "__main__":
    raise SystemExit(main())
