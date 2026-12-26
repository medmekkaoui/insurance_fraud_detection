"""Validate the generated claims CSV and return a non-zero status on errors."""

from __future__ import annotations

import csv
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
DATASET = ROOT / "data" / "raw" / "claims.csv"
REQUIRED = {
    "claim_id", "customer_id", "policy_id", "incident_date", "claim_date",
    "incident_type", "claim_amount", "approved_amount", "vehicle_age", "vehicle_type",
    "region", "policy_type", "coverage_amount", "previous_claims", "customer_age",
    "policy_tenure_months", "days_between_incident_and_claim", "police_report_available",
    "witness_count", "claim_channel", "claim_hour", "fraud_label",
}


def validate(path: Path = DATASET) -> list[str]:
    errors: list[str] = []
    if not path.is_file():
        return [f"Fichier introuvable : {path}"]
    with path.open("r", newline="", encoding="utf-8") as stream:
        reader = csv.DictReader(stream)
        fields = set(reader.fieldnames or [])
        missing = REQUIRED - fields
        if missing:
            return [f"Colonnes manquantes : {', '.join(sorted(missing))}"]
        rows = list(reader)
    if not rows:
        return ["Le fichier ne contient aucune ligne de données."]
    ids: set[str] = set()
    for line, row in enumerate(rows, start=2):
        prefix = f"Ligne {line}"
        if any(row.get(col) is None or not row[col].strip() for col in REQUIRED):
            errors.append(f"{prefix}: valeur manquante")
            continue
        if row["claim_id"] in ids:
            errors.append(f"{prefix}: claim_id dupliqué ({row['claim_id']})")
        ids.add(row["claim_id"])
        try:
            incident, claimed = date.fromisoformat(row["incident_date"]), date.fromisoformat(row["claim_date"])
            amount, approved, coverage = float(row["claim_amount"]), float(row["approved_amount"]), float(row["coverage_amount"])
            vehicle_age, customer_age = int(row["vehicle_age"]), int(row["customer_age"])
            previous, tenure = int(row["previous_claims"]), int(row["policy_tenure_months"])
            delay, witnesses, hour = int(row["days_between_incident_and_claim"]), int(row["witness_count"]), int(row["claim_hour"])
            label, police = int(row["fraud_label"]), int(row["police_report_available"])
        except (ValueError, TypeError):
            errors.append(f"{prefix}: format numérique ou date invalide")
            continue
        checks = [
            (claimed >= incident, "claim_date antérieure à incident_date"),
            (amount > 0 and amount <= coverage, "claim_amount hors limites de couverture"),
            (0 <= approved <= amount, "approved_amount hors intervalle [0, claim_amount]"),
            (0 <= vehicle_age <= 40, "vehicle_age irréaliste"),
            (18 <= customer_age <= 100, "customer_age irréaliste"),
            (previous >= 0, "previous_claims négatif"),
            (tenure >= 0 and delay >= 0 and (claimed-incident).days == delay, "ancienneté/délai incohérent"),
            (witnesses >= 0 and 0 <= hour <= 23, "witness_count ou claim_hour invalide"),
            (label in (0, 1) and police in (0, 1), "variable binaire invalide"),
        ]
        errors.extend(f"{prefix}: {message}" for ok, message in checks if not ok)
    print(f"Fichier : {path}\nLignes : {len(rows)}\nIdentifiants de sinistre uniques : {len(ids)}")
    print(f"Valeurs manquantes : vérifiées | Contraintes métier : vérifiées")
    if errors:
        print(f"ÉCHEC : {len(errors)} erreur(s)")
        for error in errors[:20]:
            print(f"- {error}")
        if len(errors) > 20:
            print(f"- ... et {len(errors)-20} autre(s)")
    else:
        print("SUCCÈS : aucune anomalie détectée.")
    return errors


if __name__ == "__main__":
    sys.exit(1 if validate() else 0)
