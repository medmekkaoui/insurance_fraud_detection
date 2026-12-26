"""Copy existing local Delta tables into Silo without overwriting bucket data."""

from __future__ import annotations

from pathlib import Path
from pyspark.sql import SparkSession

from spark.storage import ROOT, configure_spark, lakehouse_root, resolve_data_path


def main() -> int:
    sources = {
        "bronze/claims_stream": ROOT / "data/bronze/claims_stream",
        "silver/claims_stream": ROOT / "data/silver/claims_stream",
        "silver/claims_rejected": ROOT / "data/silver/claims_rejected",
        **{
            f"gold/analytics/{name}": ROOT / "data/gold/analytics" / name
            for name in ("claims_by_month", "claims_by_incident_type", "claims_by_region_policy")
        },
    }
    available = {key: source for key, source in sources.items()
                 if (source / "_delta_log").is_dir()}
    if not available:
        print("Aucune table Delta locale n'a été trouvée.")
        return 2

    spark = None
    try:
        spark = configure_spark(
            SparkSession.builder
            .appName("insurance-local-delta-to-silo")
            .master("local[*]")
            .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
            .config("spark.sql.catalog.spark_catalog", "org.apache.spark.sql.delta.catalog.DeltaCatalog")
        )
        spark.sparkContext.setLogLevel("WARN")
        jvm = spark._jvm
        jsc = spark._jsc
        dest_root = lakehouse_root()
        filesystem = jvm.org.apache.hadoop.fs.FileSystem.get(
            jvm.java.net.URI(dest_root), jsc.hadoopConfiguration()
        )
        plan = []
        for relative, source in available.items():
            destination = f"{dest_root}/{relative}"
            dest_path = jvm.org.apache.hadoop.fs.Path(destination)
            if filesystem.exists(dest_path):
                log_path = jvm.org.apache.hadoop.fs.Path(destination + "/_delta_log")
                if not filesystem.isDirectory(log_path):
                    raise RuntimeError(f"Destination exists but is not a Delta table: {destination}")
                print(f"Déjà présente, conservée: {destination}")
                continue
            plan.append((relative, source, destination))

        for relative, source, destination in plan:
            frame = spark.read.format("delta").load(str(source))
            frame.write.format("delta").mode("errorifexists").save(destination)
            print(f"Copiée: {relative} ({frame.count()} ligne(s)) -> {destination}")
        print(f"Migration terminée. Destination: {dest_root}")
        return 0
    except Exception as exc:
        print(f"Migration locale vers Silo échouée: {exc}")
        return 1
    finally:
        if spark is not None:
            spark.stop()


if __name__ == "__main__":
    raise SystemExit(main())
