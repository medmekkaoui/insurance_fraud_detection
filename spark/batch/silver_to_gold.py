"""Build Gold analytics tables from validated Silver claims using Spark SQL."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from pyspark.ml import PipelineModel
from pyspark.ml.functions import vector_to_array
from spark.storage import configure_spark, lakehouse_path, lakehouse_root, resolve_data_path
from spark.ml.fraud_model import MODEL_PATH

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_SILVER = lakehouse_path(lakehouse_root(), "silver/claims_stream")
DEFAULT_GOLD = lakehouse_path(lakehouse_root(), "gold/analytics")
REQUIRED_COLUMNS = {
    "claim_id", "incident_date", "incident_type", "claim_amount", "region", "policy_type",
    "vehicle_type", "vehicle_age", "coverage_amount", "previous_claims", "customer_age",
    "policy_tenure_months", "days_between_incident_and_claim", "police_report_available",
    "witness_count", "claim_channel", "claim_hour",
}
TABLE_NAMES = (
    "claims_by_month", "claims_by_incident_type", "claims_by_region_policy",
    "claims_fraud_risk", "fraud_risk_summary",
)


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--silver", default=DEFAULT_SILVER, help="input Silver Delta table")
    parser.add_argument("--gold", default=DEFAULT_GOLD, help="Gold analytics output directory")
    parser.add_argument("--model", default=lakehouse_path(lakehouse_root(), MODEL_PATH), help="trained fraud-risk PipelineModel")
    parser.add_argument("--master", default="local[*]", help="Spark master URL")
    return parser.parse_args(argv)


def build_spark_session(master: str):
    try:
        from delta import configure_spark_with_delta_pip
        from pyspark.sql import SparkSession
    except ImportError as exc:
        raise RuntimeError("Spark dependencies missing; install requirements-spark.txt") from exc
    builder = (
        SparkSession.builder.appName("insurance-claims-silver-to-gold")
        .master(master)
        .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
        .config("spark.sql.catalog.spark_catalog", "org.apache.spark.sql.delta.catalog.DeltaCatalog")
    )
    return configure_spark(builder)


def build_analytics(spark, silver_path: str, model_path: str):
    """Return named aggregate DataFrames from the typed Silver table."""
    from pyspark.sql import functions as F

    claims = spark.read.format("delta").load(resolve_data_path(silver_path))
    missing = REQUIRED_COLUMNS - set(claims.columns)
    if missing:
        raise ValueError(f"Silver table is missing columns: {', '.join(sorted(missing))}")
    claims.createOrReplaceTempView("silver_claims")
    model = PipelineModel.load(resolve_data_path(model_path))
    scored = (
        model.transform(claims)
        .withColumn("fraud_probability", vector_to_array("probability")[1])
        .withColumn("fraud_risk_score", F.round(F.col("fraud_probability") * 100, 1))
        .withColumn(
            "risk_level",
            F.when(F.col("fraud_risk_score") >= 30, "high")
            .when(F.col("fraud_risk_score") >= 10, "medium")
            .otherwise("low"),
        )
        .withColumn("fraud_prediction", F.col("prediction").cast("integer"))
    )
    risk = scored.select(
        "claim_id", "incident_date", "incident_type", "region", "policy_type", "claim_amount",
        "fraud_probability", "fraud_risk_score", "risk_level", "fraud_prediction",
    )
    risk.createOrReplaceTempView("claims_fraud_risk")
    return {
        "claims_by_month": spark.sql("""
            SELECT date_format(incident_date, 'yyyy-MM') AS incident_month,
                   COUNT(*) AS claim_count,
                   ROUND(SUM(claim_amount), 2) AS total_claim_amount,
                   ROUND(AVG(claim_amount), 2) AS average_claim_amount,
                   ROUND(MAX(claim_amount), 2) AS maximum_claim_amount
            FROM silver_claims
            GROUP BY date_format(incident_date, 'yyyy-MM')
            ORDER BY incident_month
        """),
        "claims_by_incident_type": spark.sql("""
            SELECT incident_type,
                   COUNT(*) AS claim_count,
                   ROUND(SUM(claim_amount), 2) AS total_claim_amount,
                   ROUND(AVG(claim_amount), 2) AS average_claim_amount,
                   ROUND(MAX(claim_amount), 2) AS maximum_claim_amount
            FROM silver_claims
            GROUP BY incident_type
            ORDER BY claim_count DESC, incident_type
        """),
        "claims_by_region_policy": spark.sql("""
            SELECT region,
                   policy_type,
                   COUNT(*) AS claim_count,
                   ROUND(SUM(claim_amount), 2) AS total_claim_amount,
                   ROUND(AVG(claim_amount), 2) AS average_claim_amount
            FROM silver_claims
            GROUP BY region, policy_type
            ORDER BY region, policy_type
        """),
        "claims_fraud_risk": risk,
        "fraud_risk_summary": spark.sql("""
            SELECT risk_level, COUNT(*) AS claim_count,
                   SUM(fraud_prediction) AS predicted_fraud_count,
                   ROUND(AVG(fraud_risk_score), 1) AS average_risk_score,
                   ROUND(MAX(fraud_risk_score), 1) AS maximum_risk_score,
                   ROUND(SUM(claim_amount), 2) AS total_claim_amount
            FROM claims_fraud_risk
            GROUP BY risk_level
            ORDER BY CASE risk_level WHEN 'high' THEN 1 WHEN 'medium' THEN 2 ELSE 3 END
        """),
    }


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    silver = resolve_data_path(args.silver)
    gold = resolve_data_path(args.gold)
    if (gold == silver or gold.startswith(silver.rstrip("/") + "/")
            or silver.startswith(gold.rstrip("/") + "/")):
        print("Gold output must not be the Silver table or a child of it", file=sys.stderr)
        return 2

    spark = None
    try:
        spark = build_spark_session(args.master)
        spark.sparkContext.setLogLevel("WARN")
        tables = build_analytics(spark, silver, args.model)
        for name, frame in tables.items():
            destination = f"{gold.rstrip('/')}/{name}"
            frame.write.format("delta").mode("overwrite").save(destination)
            print(f"{name}: {frame.count()} ligne(s) -> {destination}")
            frame.show(truncate=False)
        return 0
    except Exception as exc:
        print(f"Silver-to-Gold job failed: {exc}", file=sys.stderr)
        return 1
    finally:
        if spark is not None:
            spark.stop()


if __name__ == "__main__":
    raise SystemExit(main())
