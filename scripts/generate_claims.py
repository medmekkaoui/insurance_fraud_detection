#!/usr/bin/env python3
"""Generate a deterministic synthetic motor insurance claims dataset."""

from __future__ import annotations

import argparse
import csv
import random
from datetime import date, timedelta
from pathlib import Path
from typing import Any

ROOT = Path(__file__).resolve().parents[1]
OUTPUT = ROOT / "data" / "raw" / "claims.csv"

FIELDS = [
    "claim_id", "customer_id", "policy_id", "incident_date", "claim_date",
    "incident_type", "claim_amount", "approved_amount", "vehicle_age",
    "vehicle_type", "region", "policy_type", "coverage_amount",
    "previous_claims", "customer_age", "policy_tenure_months",
    "days_between_incident_and_claim", "police_report_available",
    "witness_count", "claim_channel", "claim_hour", "fraud_label",
]

INCIDENTS = ("collision", "theft", "vandalism", "weather", "glass", "fire")
REGIONS = ("north", "south", "east", "west", "central")
VEHICLES = ("sedan", "SUV", "truck", "hatchback", "van", "coupe")
POLICIES = ("basic", "standard", "premium", "comprehensive")
CHANNELS = ("web", "mobile_app", "phone", "agent", "branch")
COVERAGE = {"basic": 15000, "standard": 30000, "premium": 60000, "comprehensive": 100000}


def generate_claims(rows: int = 20_000, seed: int = 2026) -> list[dict[str, Any]]:
    """Return claims with realistic, correlated features and probabilistic labels."""
    if rows < 1:
        raise ValueError("rows must be at least 1")
    rng = random.Random(seed)
    claims: list[dict[str, Any]] = []
    start = date(2022, 1, 1)
    span = (date(2025, 12, 31) - start).days

    for index in range(1, rows + 1):
        customer_num = rng.randint(1, max(100, rows // 2))
        policy_type = rng.choices(POLICIES, weights=(20, 40, 25, 15))[0]
        coverage = COVERAGE[policy_type]
        incident = start + timedelta(days=rng.randint(0, span))
        # A small latent suspicious-behaviour tendency influences several features,
        # while independent noise prevents any single feature from determining label.
        latent = rng.random() < 0.13
        tenure = rng.randint(1, 17) if latent and rng.random() < .48 else rng.randint(18, 240)
        prior = min(rng.choices(range(8), weights=(38, 27, 16, 9, 5, 3, 1, .5))[0] + (1 if latent and rng.random() < .3 else 0), 12)
        delay = min(int(rng.lognormvariate(1.15 if latent else .75, .85)), 60)
        incident_type = rng.choices(INCIDENTS, weights=(43, 13, 14, 12, 15, 3))[0]
        vehicle_type = rng.choice(VEHICLES)
        base = {"collision": 4200, "theft": 9000, "vandalism": 1800, "weather": 3500, "glass": 900, "fire": 11000}[incident_type]
        claim_amount = base * rng.lognormvariate(0, .62 if latent else .48)
        if latent and rng.random() < .35:
            claim_amount *= rng.uniform(1.35, 2.0)
        claim_amount = round(min(max(claim_amount, 120), coverage * rng.uniform(.55, 1.0)), 2)
        police = rng.random() < (.43 if latent else .78)
        witnesses = min(rng.choices(range(7), weights=(35, 34, 16, 8, 4, 2, 1))[0], 6)
        # Risk is probabilistic and depends on a combination of noisy signals.
        score = (int(claim_amount > coverage * .55) + int(delay > 5) + int(prior >= 3)
                 + int(tenure < 18) + int(not police) + int(witnesses == 0))
        probability = min(.56, .048 + .038 * score + (.07 if latent else 0))
        label = int(rng.random() < probability)
        claim_day = incident + timedelta(days=delay)
        approved = round(claim_amount * rng.uniform(.55, .96), 2) if rng.random() < .88 else 0.0
        claims.append({
            "claim_id": f"CLM{index:07d}", "customer_id": f"CUS{customer_num:06d}",
            "policy_id": f"POL{customer_num:06d}", "incident_date": incident.isoformat(),
            "claim_date": claim_day.isoformat(), "incident_type": incident_type,
            "claim_amount": claim_amount, "approved_amount": approved,
            "vehicle_age": rng.randint(0, 25), "vehicle_type": vehicle_type,
            "region": rng.choice(REGIONS), "policy_type": policy_type,
            "coverage_amount": coverage, "previous_claims": prior,
            "customer_age": rng.randint(18, 90), "policy_tenure_months": tenure,
            "days_between_incident_and_claim": delay, "police_report_available": int(police),
            "witness_count": witnesses, "claim_channel": rng.choice(CHANNELS),
            "claim_hour": rng.randint(0, 23), "fraud_label": label,
        })
    return claims


def write_claims(claims: list[dict[str, Any]], destination: Path = OUTPUT) -> None:
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("w", newline="", encoding="utf-8") as stream:
        writer = csv.DictWriter(stream, fieldnames=FIELDS)
        writer.writeheader()
        writer.writerows(claims)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--rows", type=int, default=20_000, help="number of claims (default: 20000)")
    parser.add_argument("--seed", type=int, default=2026, help="random seed (default: 2026)")
    args = parser.parse_args()
    claims = generate_claims(args.rows, args.seed)
    write_claims(claims)
    fraud = sum(row["fraud_label"] for row in claims)
    amounts = [row["claim_amount"] for row in claims]
    print(f"Fichier : {OUTPUT}")
    print(f"Sinistres : {len(claims)} | Fraude potentielle : {fraud} ({fraud / len(claims):.2%}) | Normaux : {len(claims)-fraud} ({1-fraud/len(claims):.2%})")
    print(f"Montant moyen : {sum(amounts)/len(amounts):.2f} | Montant maximal : {max(amounts):.2f}")
    print("RÃ©partition par type d'incident :")
    for kind in INCIDENTS:
        print(f"  {kind}: {sum(row['incident_type'] == kind for row in claims)}")


if __name__ == "__main__":
    main()

