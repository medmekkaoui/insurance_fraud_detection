"""Update one claim in PostgreSQL to create a Debezium CDC event."""

from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from spark.storage import load_project_env


def main() -> int:
    load_project_env()
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("claim_id")
    parser.add_argument("--claim-amount", type=float, required=True)
    args = parser.parse_args()
    try:
        import psycopg
        password = os.environ.get("CLAIMS_DB_PASSWORD")
        if not password:
            raise RuntimeError("Set CLAIMS_DB_PASSWORD in the environment")
        with psycopg.connect(
            host=os.environ.get("CLAIMS_DB_HOST", "localhost"),
            port=int(os.environ.get("CLAIMS_DB_PORT", "5433")),
            dbname=os.environ.get("CLAIMS_DB_NAME", "insurance"),
            user=os.environ.get("CLAIMS_DB_USER", "claims"),
            password=password,
        ) as connection:
            with connection.cursor() as cursor:
                cursor.execute(
                    "UPDATE insurance.claims SET claim_amount = %s WHERE claim_id = %s",
                    (args.claim_amount, args.claim_id),
                )
                if cursor.rowcount != 1:
                    raise ValueError(f"Claim not found: {args.claim_id}")
        print(f"Mise à jour envoyée au flux CDC pour {args.claim_id}")
        return 0
    except Exception as exc:
        print(f"Échec de mise à jour de la déclaration : {exc}", file=sys.stderr)
        return 1


if __name__ == "__main__":
    raise SystemExit(main())
