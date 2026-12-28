"""Train a Spark MLlib fraud-risk model from the labelled synthetic dataset."""

from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

from pyspark.sql import SparkSession

from spark.ml.fraud_model import MODEL_PATH, ROOT, train_and_save
from spark.storage import configure_spark, lakehouse_path, lakehouse_root


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--dataset", default=str(ROOT / "data/raw/claims.csv"))
    parser.add_argument("--model", default=lakehouse_path(lakehouse_root(), MODEL_PATH))
    parser.add_argument("--metrics", default=str(ROOT / "data/models/fraud_risk_metrics.json"))
    parser.add_argument("--master", default="local[*]")
    args = parser.parse_args(argv)

    spark = None
    try:
        spark = configure_spark(
            SparkSession.builder.appName("insurance-fraud-risk-model-training")
            .master(args.master)
            .config("spark.sql.extensions", "io.delta.sql.DeltaSparkSessionExtension")
            .config("spark.sql.catalog.spark_catalog", "org.apache.spark.sql.delta.catalog.DeltaCatalog")
        )
        spark.sparkContext.setLogLevel("WARN")
        result = train_and_save(spark, args.dataset, args.model)
        metrics_file = Path(args.metrics)
        metrics_file.parent.mkdir(parents=True, exist_ok=True)
        metrics_file.write_text(json.dumps(result, indent=2), encoding="utf-8")
        tracking_uri = os.environ.get("MLFLOW_TRACKING_URI")
        if tracking_uri:
            import mlflow

            mlflow.set_tracking_uri(tracking_uri)
            mlflow.set_experiment("insurance-fraud-detection")
            with mlflow.start_run(run_name="spark-mllib-random-forest") as run:
                mlflow.log_params({
                    "algorithm": "Spark MLlib RandomForestClassifier",
                    "dataset_rows": result["dataset_rows"],
                    "train_rows": result["train_rows"],
                    "test_rows": result["test_rows"],
                    "train_test_split": "80/20",
                    "seed": 2026,
                })
                mlflow.log_metrics({
                    "roc_auc": result["roc_auc"],
                    "precision": result["precision"],
                    "recall": result["recall"],
                    "f1": result["f1"],
                    "test_positive_rate": result["test_positive_rate"],
                    "predicted_positive_rate": result["predicted_positive_rate"],
                })
                mlflow.set_tags({
                    "model_path": args.model,
                    "dataset": Path(args.dataset).name,
                    "label": "fraud_label",
                })
            print(f"Mesures MLflow enregistrées (run {run.info.run_id})")
        print(f"Modèle entraîné et enregistré : {args.model}")
        print(f"Données : {result['dataset_rows']} | apprentissage : {result['train_rows']} | évaluation : {result['test_rows']}")
        print(
            f"Jeu de test — AUC ROC : {result['roc_auc']:.4f} | "
            f"précision : {result['precision']:.4f} | rappel : {result['recall']:.4f} | "
            f"F1 : {result['f1']:.4f} | prévalence réelle : {result['test_positive_rate']:.2%} | "
            f"prédictions positives : {result['predicted_positive_rate']:.2%}"
        )
        print(f"Métriques enregistrées : {metrics_file}")
        return 0
    except Exception as exc:
        print(f"Training fraud model failed: {exc}", file=sys.stderr)
        return 1
    finally:
        if spark is not None:
            spark.stop()


if __name__ == "__main__":
    raise SystemExit(main())
