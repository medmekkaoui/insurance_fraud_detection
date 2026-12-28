"""Load generated claims into the PostgreSQL table captured by Debezium."""

from __future__ import annotations

import argparse
import csv
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from spark.storage import load_project_env

FIELDS = (
    "claim_id", "customer_id", "policy_id", "incident_date", "claim_date",
    "incident_type", "claim_amount", "vehicle_age", "vehicle_type", "region",
    "policy_type", "coverage_amount", "previous_claims", "customer_age",
    "policy_tenure_months", "days_between_incident_and_claim",
    "police_report_available", "witness_count", "claim_channel", "claim_hour",
)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--file", type=Path, default=ROOT / "data/raw/claims.csv")
    parser.add_argument("--host", default=os.environ.get("CLAIMS_DB_HOST", "localhost"))
    parser.add_argument("--port", type=int, default=int(os.environ.get("CLAIMS_DB_PORT", "5433")))
    parser.add_argument("--database", default=os.environ.get("CLAIMS_DB_NAME", "insurance"))
    parser.add_argument("--user", default=os.environ.get("CLAIMS_DB_USER", "claims"))
    parser.add_argument("--password", default=os.environ.get("CLAIMS_DB_PASSWORD"))
    return parser.parse_args(argv)


def load_claims(args: argparse.Namespace) -> int:
    try:
        import psycopg
    except ImportError as exc:
        raise RuntimeError("Install requirements-kafka.txt to get psycopg") from exc
    if not args.password:
        raise RuntimeError("Set CLAIMS_DB_PASSWORD in the environment")
    if not args.file.is_file():
        raise FileNotFoundError(f"Claims CSV not found: {args.file}")

    placeholders = ",".join(["%s"] * len(FIELDS))
    columns = ",".join(FIELDS)
    query = (
        f"INSERT INTO insurance.claims ({columns}) VALUES ({placeholders}) "
        "ON CONFLICT (claim_id) DO NOTHING"
    )
    rows: list[tuple[object, ...]] = []
    with args.file.open("r", newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        missing = set(FIELDS) - set(reader.fieldnames or [])
        if missing:
            raise ValueError(f"CSV missing required columns: {', '.join(sorted(missing))}")
        for row in reader:
            values = [row[name] for name in FIELDS]
            values[6] = float(values[6])
            values[7] = int(values[7])
            values[11] = float(values[11])
            for index in (12, 13, 14, 15, 17, 19):
                values[index] = int(values[index])
            values[16] = values[16].strip().lower() in {"1", "true", "t"}
            rows.append(tuple(values))

    with psycopg.connect(
        host=args.host, port=args.port, dbname=args.database,
        user=args.user, password=args.password,
    ) as connection:
        with connection.cursor() as cursor:
            cursor.executemany(query, rows)
    return len(rows)


def main(argv: list[str] | None = None) -> int:
    try:
        load_project_env()
        args = parse_args(argv)
        print(f"Chargement CSV vers PostgreSQL terminé : {load_claims(args)} lignes lues")
        return 0
    except Exception as exc:
        print(f"Échec du chargement PostgreSQL : {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
