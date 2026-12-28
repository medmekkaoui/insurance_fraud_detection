"""Orchestrate the Kafka CDC to Delta Lakehouse pipeline for the local demo."""

from __future__ import annotations

from datetime import datetime, timedelta, timezone

from airflow import DAG
from airflow.operators.bash import BashOperator

PROJECT = "/opt/project"
PACKAGES = "io.delta:delta-spark_2.13:4.0.1,org.apache.hadoop:hadoop-aws:3.4.1"
KAFKA_PACKAGE = "org.apache.spark:spark-sql-kafka-0-10_2.13:4.0.1"


def spark_task(module: str, arguments: str = "", *, include_kafka: bool = False) -> str:
    packages = f"{PACKAGES},{KAFKA_PACKAGE}" if include_kafka else PACKAGES
    return (
        f"cd {PROJECT} && spark-submit --master 'local[*]' "
        f"--packages '{packages}' --repositories 'https://repo.maven.apache.org/maven2/' "
        f"--conf spark.jars.ivy=/opt/project/.tools/ivy "
        f"{PROJECT}/scripts/run_spark_module.py {module} {arguments}"
    )


default_args = {
    "owner": "insurance-fraud-project",
    "retries": 1,
    "retry_delay": timedelta(minutes=2),
}

with DAG(
    dag_id="insurance_claims_kappa_pipeline",
    description="PostgreSQL CDC through Debezium, Kafka, Delta Bronze/Silver/Gold and MLflow",
    start_date=datetime(2026, 1, 1, tzinfo=timezone.utc),
    schedule=None,
    catchup=False,
    max_active_runs=1,
    default_args=default_args,
    tags=["kappa", "kafka", "delta", "claims"],
) as dag:
    generate_dataset = BashOperator(
        task_id="generate_synthetic_training_dataset",
        bash_command=f"cd {PROJECT} && python scripts/generate_claims.py",
    )
    load_source = BashOperator(
        task_id="load_postgres_source",
        bash_command=(
            f"cd {PROJECT} && python scripts/load_claims_postgres.py "
            "--host claims-postgres --port 5432"
        ),
    )
    register_connector = BashOperator(
        task_id="register_debezium_postgres_connector",
        bash_command=f"cd {PROJECT} && python scripts/register_debezium_connector.py",
    )
    wait_for_cdc = BashOperator(
        task_id="wait_for_cdc_snapshot",
        bash_command=f"cd {PROJECT} && python scripts/wait_for_claims_topic.py",
    )
    ingest_bronze = BashOperator(
        task_id="kafka_to_bronze",
        bash_command=spark_task(
            "spark.streaming.claims_stream",
            "--broker kafka:29092 --topic claims-cdc.insurance.claims "
            "--checkpoint data/bronze/_checkpoints/claims_stream_cdc --once",
            include_kafka=True,
        ),
    )
    validate_silver = BashOperator(
        task_id="bronze_to_silver_with_great_expectations",
        bash_command=spark_task(
            "spark.streaming.bronze_to_silver",
            "--checkpoint data/silver/_checkpoints/bronze_to_silver_cdc --once",
        ),
    )
    train_model = BashOperator(
        task_id="train_and_track_spark_mllib_model",
        bash_command=spark_task("spark.ml.train_fraud_model"),
    )
    build_gold = BashOperator(
        task_id="build_gold_analytics_and_risk_scores",
        bash_command=spark_task("spark.batch.silver_to_gold"),
    )

    (
        generate_dataset
        >> load_source
        >> register_connector
        >> wait_for_cdc
        >> ingest_bronze
        >> validate_silver
        >> train_model
        >> build_gold
    )
