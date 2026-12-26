"""Interactive claims analytics dashboard backed by the Silo Delta Gold tables."""

from __future__ import annotations

import os
import json
from pathlib import Path

import pandas as pd
import streamlit as st
from deltalake import DeltaTable

ROOT = Path(__file__).resolve().parents[1]
BUCKET = os.environ.get("SILO_BUCKET", "insurance-fraud-data")
ENDPOINT = os.environ.get("SILO_ENDPOINT", "http://localhost:9000")
TABLES = {
    "month": f"s3://{BUCKET}/gold/analytics/claims_by_month",
    "incident": f"s3://{BUCKET}/gold/analytics/claims_by_incident_type",
    "region": f"s3://{BUCKET}/gold/analytics/claims_by_region_policy",
    "risk": f"s3://{BUCKET}/gold/analytics/claims_fraud_risk",
    "risk_summary": f"s3://{BUCKET}/gold/analytics/fraud_risk_summary",
}
METRICS_FILE = ROOT / "data/models/fraud_risk_metrics.json"


def load_env() -> None:
    env_file = ROOT / ".env"
    if not env_file.is_file():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


@st.cache_data(ttl=60, show_spinner="Lecture des tables Gold depuis Silo…")
def read_delta(uri: str, storage_options: dict[str, str]) -> pd.DataFrame:
    table = DeltaTable(uri, storage_options=storage_options)
    return table.to_pandas()


def get_storage_options() -> dict[str, str]:
    load_env()
    access_key = os.environ.get("MINIO_ROOT_USER")
    secret_key = os.environ.get("MINIO_ROOT_PASSWORD")
    if not access_key or not secret_key:
        raise RuntimeError("MINIO_ROOT_USER et MINIO_ROOT_PASSWORD doivent être renseignés dans .env")
    return {
        "access_key_id": access_key,
        "secret_access_key": secret_key,
        "endpoint": ENDPOINT,
        "region": os.environ.get("SILO_REGION", "us-east-1"),
        "allow_http": "true" if ENDPOINT.lower().startswith("http://") else "false",
        "virtual_hosted_style_request": "false",
    }


def main() -> None:
    st.set_page_config(page_title="Sinistres | Analytics", page_icon="📊", layout="wide")
    st.title("Analyse des déclarations de sinistres")
    st.caption(f"Tables Gold Delta lues depuis Silo · bucket `{BUCKET}` · actualisation du cache : 60 s")

    try:
        options = get_storage_options()
        monthly = read_delta(TABLES["month"], options)
        incidents = read_delta(TABLES["incident"], options)
        regions = read_delta(TABLES["region"], options)
        risk = read_delta(TABLES["risk"], options)
        risk_summary = read_delta(TABLES["risk_summary"], options)
        if not METRICS_FILE.is_file():
            raise FileNotFoundError(f"Métriques absentes : {METRICS_FILE}")
        model_metrics = json.loads(METRICS_FILE.read_text(encoding="utf-8"))
    except Exception as exc:
        st.error("Impossible de lire les tables Gold de Silo.")
        st.code(str(exc))
        st.info("Vérifiez que Silo tourne, que .env contient les identifiants et que le modèle et les cinq tables Gold ont été créés.")
        st.stop()

    if monthly.empty or incidents.empty or regions.empty:
        st.warning("Une ou plusieurs tables Gold sont vides. Relancez l’étape Gold après avoir vérifié Silver.")
        st.stop()

    total_claims = int(incidents["claim_count"].sum())
    total_amount = float(incidents["total_claim_amount"].sum())
    avg_amount = total_amount / total_claims if total_claims else 0.0
    largest_type = incidents.sort_values("claim_count", ascending=False).iloc[0]
    high_risk_count = int((risk["risk_level"] == "high").sum())
    predicted_count = int(risk["fraud_prediction"].sum())

    c1, c2, c3, c4, c5, c6 = st.columns(6)
    c1.metric("Déclarations", f"{total_claims:,}".replace(",", " "))
    c2.metric("Montant total", f"{total_amount:,.2f}".replace(",", " "))
    c3.metric("Montant moyen", f"{avg_amount:,.2f}".replace(",", " "))
    c4.metric("Type le plus fréquent", str(largest_type["incident_type"]))
    c5.metric("Risque élevé", f"{high_risk_count}")
    c6.metric("Prédits positifs (seuil 50 %)", f"{predicted_count}")

    st.subheader("Score de risque par déclaration")
    st.caption(
        "Le score est la probabilité estimée par le modèle (0–100 %). Classes de triage : "
        "faible < 10 %, moyen 10–29,9 %, élevé ≥ 30 %. La prédiction binaire garde le seuil standard de 50 %; "
        "elle est distincte de ces classes. "
        "Le modèle a été entraîné sur des données synthétiques; "
        "ces résultats servent à prioriser une vérification et ne prouvent pas une fraude."
    )
    risk_order = {"high": 0, "medium": 1, "low": 2}
    risk_chart = risk_summary.copy()
    risk_chart["risk_order"] = risk_chart["risk_level"].map(risk_order)
    risk_chart = risk_chart.sort_values("risk_order")
    score_col, summary_col = st.columns([2, 1])
    with score_col:
        st.bar_chart(
            risk_chart.set_index("risk_level")["claim_count"],
            y_label="Déclarations",
        )
    with summary_col:
        st.dataframe(risk_summary, use_container_width=True, hide_index=True)
    risk_view = risk.sort_values("fraud_risk_score", ascending=False).copy()
    risk_view["fraud_probability"] = (risk_view["fraud_probability"] * 100).round(1)
    risk_view = risk_view.rename(columns={"fraud_probability": "fraud_probability_pct"})
    st.dataframe(risk_view, use_container_width=True, hide_index=True)
    st.subheader("Qualité du modèle sur le jeu de test")
    metrics = model_metrics
    st.caption(
        "Mesures calculées au seuil binaire de 50 % sur les étiquettes synthétiques mises de côté pendant l'entraînement. "
        "La précision et le rappel portent sur la classe positive `fraud_label = 1`."
    )
    m1, m2, m3, m4 = st.columns(4)
    m1.metric("AUC ROC", f"{metrics['roc_auc']:.3f}")
    m2.metric("Précision fraude", f"{metrics['precision']:.1%}")
    m3.metric("Rappel fraude", f"{metrics['recall']:.1%}")
    m4.metric("F1 fraude", f"{metrics['f1']:.3f}")
    st.caption(
        f"Taux de fraude réel dans le jeu de test : {metrics['test_positive_rate']:.1%} · "
        f"Taux prédit positif : {metrics['predicted_positive_rate']:.1%} · "
        f"Évaluation enregistrée le {metrics['trained_at_utc']} (UTC) · "
        f"jeu de test : {metrics['test_rows']} lignes"
    )

    left, right = st.columns(2)
    with left:
        st.subheader("Déclarations par mois")
        monthly = monthly.sort_values("incident_month")
        st.bar_chart(monthly.set_index("incident_month")["claim_count"], y_label="Déclarations")
        st.dataframe(monthly, use_container_width=True, hide_index=True)
    with right:
        st.subheader("Répartition par type d’incident")
        incidents = incidents.sort_values("claim_count", ascending=False)
        st.bar_chart(incidents.set_index("incident_type")["claim_count"], y_label="Déclarations")
        st.dataframe(incidents, use_container_width=True, hide_index=True)

    st.subheader("Régions et formules de contrat")
    region_filter = st.multiselect("Région", sorted(regions["region"].dropna().unique()))
    policy_filter = st.multiselect("Type de contrat", sorted(regions["policy_type"].dropna().unique()))
    filtered = regions.copy()
    if region_filter:
        filtered = filtered[filtered["region"].isin(region_filter)]
    if policy_filter:
        filtered = filtered[filtered["policy_type"].isin(policy_filter)]
    st.dataframe(filtered, use_container_width=True, hide_index=True)


if __name__ == "__main__":
    main()
