"""Parse raw Bronze claim events and write valid and rejected Delta records."""

from __future__ import annotations

import argparse
import sys
from functools import reduce
from operator import and_
from pathlib import Path
from spark.storage import configure_spark, lakehouse_path, lakehouse_root, resolve_data_path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_BRONZE = lakehouse_path(lakehouse_root(), "bronze/claims_stream")
DEFAULT_SILVER = lakehouse_path(lakehouse_root(), "silver/claims_stream")
DEFAULT_REJECTED = lakehouse_path(lakehouse_root(), "silver/claims_rejected")
DEFAULT_CHECKPOINT = ROOT / "data" / "silver" / "_checkpoints" / "bronze_to_silver"


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--bronze", default=DEFAULT_BRONZE, help="input Bronze Delta table")
    parser.add_argument("--silver", default=DEFAULT_SILVER, help="valid claims Silver Delta table")
    parser.add_argument("--rejected", default=DEFAULT_REJECTED, help="invalid records quarantine Delta table")
    parser.add_argument("--checkpoint", type=Path, default=DEFAULT_CHECKPOINT, help="stream checkpoint directory")
    parser.add_argument("--trigger", default="10 seconds", help="continuous processing trigger interval")
    parser.add_argument("--master", default="local[*]", help="Spark master URL")
    parser.add_argument("--once", action="store_true", help="process currently available Bronze data then exit")
    return parser.parse_args(argv)


def _event_schema():
    """Build an explicit JSON schema without importing PySpark at module import time."""
    from pyspark.sql.types import (
        BooleanType, DoubleType, IntegerType, StringType, StructField, StructType,
    )

    claim_schema = StructType([
        StructField("claim_id", StringType()), StructField("customer_id", StringType()),
        StructField("policy_id", StringType()), StructField("incident_date", StringType()),
        StructField("claim_date", StringType()), StructField("incident_type", StringType()),
        StructField("claim_amount", DoubleType()), StructField("vehicle_age", IntegerType()),
        StructField("vehicle_type", StringType()), StructField("region", StringType()),
        StructField("policy_type", StringType()), StructField("coverage_amount", DoubleType()),
        StructField("previous_claims", IntegerType()), StructField("customer_age", IntegerType()),
        StructField("policy_tenure_months", IntegerType()),
        StructField("days_between_incident_and_claim", IntegerType()),
        StructField("police_report_available", BooleanType()), StructField("witness_count", IntegerType()),
        StructField("claim_channel", StringType()), StructField("claim_hour", IntegerType()),
    ])
    return StructType([
        StructField("event_id", StringType()), StructField("event_type", StringType()),
        StructField("event_timestamp", StringType()), StructField("claim", claim_schema),
    ])


def _debezium_schema():
    """Describe the schema-less JSON envelope emitted by the Debezium connector."""
    from pyspark.sql.types import LongType, StringType, StructField, StructType
    claim_schema = _event_schema().fields[-1].dataType
    return StructType([
        StructField("before", claim_schema),
        StructField("after", claim_schema),
        StructField("op", StringType()),
        StructField("ts_ms", LongType()),
    ])


def split_bronze_records(bronze_df):
    """Return (valid claims, rejected raw records) using explicit types and business checks."""
    from pyspark.sql import functions as F

    parsed = (
        bronze_df
        .withColumn("_event", F.from_json(F.col("raw_json"), _event_schema()))
        .withColumn("_cdc", F.from_json(F.col("raw_json"), _debezium_schema()))
        .withColumn("_claim", F.coalesce(F.col("_event.claim"), F.col("_cdc.after")))
        .withColumn(
            "_cdc_operation",
            F.when(F.col("_cdc.op").isNotNull(), F.col("_cdc.op"))
             .when(F.col("_event.event_type") == "CLAIM_CREATED", "c")
             .otherwise("c"),
        )
    )
    event_timestamp = F.coalesce(
        F.to_timestamp(F.col("_event.event_timestamp")),
        F.to_timestamp(F.from_unixtime(F.col("_cdc.ts_ms") / F.lit(1000.0))),
        F.col("kafka_timestamp"),
    )
    event_type = (
        F.when(F.col("_event.event_type").isNotNull(), F.col("_event.event_type"))
         .when(F.col("_cdc.op") == "u", "CLAIM_UPDATED")
         .when(F.col("_cdc.op") == "d", "CLAIM_DELETED")
         .otherwise("CLAIM_CREATED")
    )
    columns = [
        F.coalesce(
            F.col("_event.event_id"),
            F.concat_ws(":", F.col("kafka_topic"), F.col("kafka_partition"), F.col("kafka_offset")),
        ).alias("event_id"),
        event_type.alias("event_type"),
        event_timestamp.alias("event_timestamp"),
        F.coalesce(F.col("_claim.claim_id"), F.col("_cdc.before.claim_id")).alias("claim_id"),
        F.col("_claim.customer_id").alias("customer_id"),
        F.col("_claim.policy_id").alias("policy_id"),
        F.to_date(F.col("_claim.incident_date")).alias("incident_date"),
        F.to_date(F.col("_claim.claim_date")).alias("claim_date"),
        F.col("_claim.incident_type").alias("incident_type"),
        F.col("_claim.claim_amount").alias("claim_amount"),
        F.col("_claim.vehicle_age").alias("vehicle_age"),
        F.col("_claim.vehicle_type").alias("vehicle_type"),
        F.col("_claim.region").alias("region"),
        F.col("_claim.policy_type").alias("policy_type"),
        F.col("_claim.coverage_amount").alias("coverage_amount"),
        F.col("_claim.previous_claims").alias("previous_claims"),
        F.col("_claim.customer_age").alias("customer_age"),
        F.col("_claim.policy_tenure_months").alias("policy_tenure_months"),
        F.col("_claim.days_between_incident_and_claim").alias("days_between_incident_and_claim"),
        F.col("_claim.police_report_available").cast("boolean").alias("police_report_available"),
        F.col("_claim.witness_count").alias("witness_count"),
        F.col("_claim.claim_channel").alias("claim_channel"),
        F.col("_claim.claim_hour").alias("claim_hour"),
        F.col("_cdc_operation").alias("cdc_operation"),
        F.col("kafka_key"), F.col("kafka_topic"), F.col("kafka_partition"),
        F.col("kafka_offset"), F.col("kafka_timestamp"),
    ]
    typed = parsed.select(*columns, F.col("raw_json"))

    required = [
        "event_id", "event_type", "event_timestamp", "claim_id", "customer_id", "policy_id",
        "incident_date", "claim_date", "incident_type", "claim_amount", "vehicle_age",
        "vehicle_type", "region", "policy_type", "coverage_amount", "previous_claims",
        "customer_age", "policy_tenure_months", "days_between_incident_and_claim",
        "police_report_available", "witness_count", "claim_channel", "claim_hour",
    ]
    is_delete = F.col("event_type") == "CLAIM_DELETED"
    checks = [(F.col(name).isNotNull(), f"missing_or_invalid_{name}")
              for name in required if name != "event_type"]
    checks.extend([
        (F.col("event_type").isin("CLAIM_CREATED", "CLAIM_UPDATED", "CLAIM_DELETED"),
         "unexpected_event_type"),
        (F.col("claim_date") >= F.col("incident_date"), "claim_before_incident"),
        (F.col("claim_amount") > 0, "non_positive_claim_amount"),
        (F.col("coverage_amount") > 0, "non_positive_coverage"),
        (F.col("claim_amount") <= F.col("coverage_amount"), "claim_exceeds_coverage"),
        (F.col("vehicle_age").between(0, 40), "vehicle_age_out_of_range"),
        (F.col("customer_age").between(18, 100), "customer_age_out_of_range"),
        (F.col("previous_claims") >= 0, "negative_previous_claims"),
        (F.col("policy_tenure_months") >= 0, "negative_policy_tenure"),
        (F.col("days_between_incident_and_claim") >= 0, "negative_claim_delay"),
        (F.datediff("claim_date", "incident_date") == F.col("days_between_incident_and_claim"),
         "claim_delay_does_not_match_dates"),
        (F.col("witness_count") >= 0, "negative_witness_count"),
        (F.col("claim_hour").between(0, 23), "claim_hour_out_of_range"),
    ])
    is_valid_upsert = reduce(and_, (condition for condition, _ in checks))
    is_valid = F.when(is_delete, F.col("claim_id").isNotNull()).otherwise(is_valid_upsert)
    reasons = F.concat_ws("|", *[
        F.when(~condition & ~is_delete, F.lit(reason)) for condition, reason in checks
    ])
    valid = typed.where(is_valid).drop("raw_json")
    rejected = (
        typed.where(~is_valid)
        .withColumn("rejection_reasons", reasons)
        .select("kafka_topic", "kafka_partition", "kafka_offset", "kafka_timestamp",
                "raw_json", "rejection_reasons")
    )
    return valid, rejected


def build_spark_session(master: str):
    try:
        from delta import configure_spark_with_delta_pip
        from pyspark.sql import SparkSession
    except ImportError as exc:
        raise RuntimeError("Spark dependencies missing; install requirements-spark.txt") from exc
    builder = (
        SparkSession.builder.appName("insurance-claims-bronze-to-silver")
        .master(master)
        .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
        .config("spark.sql.catalog.spark_catalog", "org.apache.spark.sql.delta.catalog.DeltaCatalog")
    )
    return configure_spark(builder)


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    paths = [resolve_data_path(args.bronze), resolve_data_path(args.silver),
             resolve_data_path(args.rejected), resolve_data_path(args.checkpoint)]
    if len(set(paths)) != len(paths):
        print("Bronze, Silver, rejected, and checkpoint paths must all be different", file=sys.stderr)
        return 2
    spark = None
    try:
        spark = build_spark_session(args.master)
        spark.sparkContext.setLogLevel("WARN")
        bronze = spark.readStream.format("delta").load(resolve_data_path(args.bronze))
        valid, rejected = split_bronze_records(bronze)
        trigger = {"availableNow": True} if args.once else {"processingTime": args.trigger}

        def merge_valid_claims(batch, batch_id: int) -> None:
            from delta.tables import DeltaTable
            from pyspark.sql import Window, functions as F
            from quality.gx_silver_validation import validate_silver_microbatch

            if batch.isEmpty():
                return
            ordering = [F.col("kafka_timestamp").desc_nulls_last(),
                        F.col("kafka_partition").desc_nulls_last(),
                        F.col("kafka_offset").desc_nulls_last()]
            latest = (
                batch.withColumn("_rank", F.row_number().over(
                    Window.partitionBy("claim_id").orderBy(*ordering)
                ))
                .where(F.col("_rank") == 1)
                .drop("_rank")
            )
            upserts = latest.where(F.col("event_type") != "CLAIM_DELETED")
            deletes = latest.where(F.col("event_type") == "CLAIM_DELETED").select("claim_id")
            if not upserts.isEmpty():
                validate_silver_microbatch(upserts, batch_id)
                destination = resolve_data_path(args.silver)
                if DeltaTable.isDeltaTable(spark, destination):
                    (DeltaTable.forPath(spark, destination).alias("target")
                     .merge(upserts.alias("source"), "target.claim_id = source.claim_id")
                     .whenMatchedUpdateAll()
                     .whenNotMatchedInsertAll()
                     .execute())
                else:
                    upserts.write.format("delta").mode("overwrite").save(destination)
            if not deletes.isEmpty() and DeltaTable.isDeltaTable(spark, resolve_data_path(args.silver)):
                (DeltaTable.forPath(spark, resolve_data_path(args.silver)).alias("target")
                 .merge(deletes.alias("source"), "target.claim_id = source.claim_id")
                 .whenMatchedDelete()
                 .execute())

        valid_query = (
            valid.writeStream.foreachBatch(merge_valid_claims)
            .option("checkpointLocation", str((args.checkpoint / "valid").resolve()))
            .trigger(**trigger).start()
        )
        rejected_query = (
            rejected.writeStream.format("delta").outputMode("append")
            .option("checkpointLocation", str((args.checkpoint / "rejected").resolve()))
            .trigger(**trigger).start(resolve_data_path(args.rejected))
        )
        print(f"Bronze -> Silver: {resolve_data_path(args.bronze)} -> {resolve_data_path(args.silver)}")
        print(f"Rejected records -> {resolve_data_path(args.rejected)}")
        if args.once:
            valid_query.awaitTermination()
            rejected_query.awaitTermination()
        else:
            spark.streams.awaitAnyTermination()
        return 0
    except KeyboardInterrupt:
        print("Stopping Bronze-to-Silver streams after keyboard interrupt.")
        return 0
    except Exception as exc:
        print(f"Bronze-to-Silver job failed: {exc}", file=sys.stderr)
        return 1
    finally:
        if spark is not None:
            spark.stop()


if __name__ == "__main__":
    raise SystemExit(main())
