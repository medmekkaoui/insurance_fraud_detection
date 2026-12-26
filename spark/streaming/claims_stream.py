"""Ingest Kafka claim events into a raw Bronze Delta table."""

from __future__ import annotations

import argparse
import sys
from pathlib import Path
from spark.storage import configure_spark, lakehouse_path, lakehouse_root, resolve_data_path

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_BROKER = "localhost:9092"
DEFAULT_TOPIC = "insurance-claims"
DEFAULT_OUTPUT = lakehouse_path(lakehouse_root(), "bronze/claims_stream")
DEFAULT_CHECKPOINT = ROOT / "data" / "bronze" / "_checkpoints" / "claims_stream"
SPARK_VERSION = "4.0.1"
DELTA_VERSION = "4.0.1"


def positive_int(value: str) -> int:
    parsed = int(value)
    if parsed <= 0:
        raise argparse.ArgumentTypeError("must be greater than zero")
    return parsed


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--broker", default=DEFAULT_BROKER, help="Kafka bootstrap servers")
    parser.add_argument("--topic", default=DEFAULT_TOPIC, help="Kafka topic to subscribe to")
    parser.add_argument("--output", default=DEFAULT_OUTPUT, help="Bronze Delta table path")
    parser.add_argument("--checkpoint", type=Path, default=DEFAULT_CHECKPOINT, help="streaming checkpoint path")
    parser.add_argument("--starting-offsets", choices=("earliest", "latest"), default="earliest",
                        help="initial offsets for a new checkpoint; an existing checkpoint takes precedence")
    parser.add_argument("--trigger", default="10 seconds", help="continuous processing trigger interval")
    parser.add_argument("--max-offsets-per-trigger", type=positive_int, default=1000,
                        help="upper bound on Kafka records read per trigger")
    parser.add_argument("--master", default="local[*]", help="Spark master URL")
    parser.add_argument("--once", action="store_true",
                        help="process currently available records and exit (availableNow trigger)")
    return parser.parse_args(argv)


def build_spark_session(master: str, app_name: str = "insurance-claims-kafka-to-bronze"):
    """Create Spark with matching Delta and Kafka connector packages."""
    try:
        from delta import configure_spark_with_delta_pip
        from pyspark.sql import SparkSession
    except ImportError as exc:
        raise RuntimeError("Spark dependencies missing; install requirements-spark.txt") from exc

    builder = (
        SparkSession.builder
        .appName(app_name)
        .master(master)
        .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
        .config("spark.sql.catalog.spark_catalog", "org.apache.spark.sql.delta.catalog.DeltaCatalog")
    )
    return configure_spark(builder)


def start_stream(spark, args: argparse.Namespace):
    """Start Kafka ingestion, preserving the original JSON and Kafka source metadata."""
    source = (
        spark.readStream.format("kafka")
        .option("kafka.bootstrap.servers", args.broker)
        .option("subscribe", args.topic)
        .option("startingOffsets", args.starting_offsets)
        .option("maxOffsetsPerTrigger", args.max_offsets_per_trigger)
        .option("failOnDataLoss", "true")
        .load()
    )
    bronze_rows = source.selectExpr(
        "CAST(key AS STRING) AS kafka_key",
        "CAST(value AS STRING) AS raw_json",
        "topic AS kafka_topic",
        "partition AS kafka_partition",
        "offset AS kafka_offset",
        "timestamp AS kafka_timestamp",
        "timestampType AS kafka_timestamp_type",
    )
    writer = (
        bronze_rows.writeStream.format("delta")
        .outputMode("append")
        .option("checkpointLocation", resolve_data_path(args.checkpoint))
    )
    if args.once:
        writer = writer.trigger(availableNow=True)
    else:
        writer = writer.trigger(processingTime=args.trigger)
    return writer.start(resolve_data_path(args.output))


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    if resolve_data_path(args.output) == resolve_data_path(args.checkpoint):
        print("Output and checkpoint must use different paths", file=sys.stderr)
        return 2
    spark = None
    try:
        spark = build_spark_session(args.master)
        spark.sparkContext.setLogLevel("WARN")
        query = start_stream(spark, args)
        print(f"Streaming topic '{args.topic}' from {args.broker} to Delta Bronze at {resolve_data_path(args.output)}")
        if args.once:
            print("One-shot mode: draining records currently available in Kafka.")
        query.awaitTermination()
        return 0
    except KeyboardInterrupt:
        print("Stopping stream after keyboard interrupt.")
        return 0
    except Exception as exc:
        print(f"Streaming job failed: {exc}", file=sys.stderr)
        return 1
    finally:
        if spark is not None:
            spark.stop()


if __name__ == "__main__":
    raise SystemExit(main())
