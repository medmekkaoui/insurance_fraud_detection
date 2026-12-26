"""Train and load the synthetic-label fraud risk classifier."""

from __future__ import annotations

from datetime import datetime, timezone

from pyspark.ml import Pipeline
from pyspark.ml.classification import RandomForestClassifier
from pyspark.ml.evaluation import BinaryClassificationEvaluator
from pyspark.ml.feature import OneHotEncoder, StringIndexer, VectorAssembler
from pyspark.sql import functions as F

ROOT = __import__("pathlib").Path(__file__).resolve().parents[2]
MODEL_PATH = "models/fraud_risk_random_forest"
LABEL = "fraud_label"
CATEGORICAL = ["incident_type", "vehicle_type", "region", "policy_type", "claim_channel"]
NUMERIC = [
    "claim_amount", "vehicle_age", "coverage_amount", "previous_claims",
    "customer_age", "policy_tenure_months", "days_between_incident_and_claim",
    "police_report_available", "witness_count", "claim_hour",
]
INDEXED = [f"{name}_idx" for name in CATEGORICAL]
ENCODED = [f"{name}_vec" for name in CATEGORICAL]


def build_pipeline() -> Pipeline:
    indexer = StringIndexer(
        inputCols=CATEGORICAL,
        outputCols=INDEXED,
        handleInvalid="keep",
    )
    encoder = OneHotEncoder(inputCols=INDEXED, outputCols=ENCODED, handleInvalid="keep")
    assembler = VectorAssembler(inputCols=NUMERIC + ENCODED, outputCol="features", handleInvalid="keep")
    classifier = RandomForestClassifier(
        labelCol=LABEL,
        featuresCol="features",
        predictionCol="prediction",
        probabilityCol="probability",
        numTrees=80,
        maxDepth=9,
        seed=2026,
        subsamplingRate=0.8,
    )
    return Pipeline(stages=[indexer, encoder, assembler, classifier])


def train_and_save(spark, dataset_path: str, model_path: str) -> dict[str, float | int | str]:
    data = spark.read.option("header", True).option("inferSchema", True).csv(dataset_path)
    required = set(CATEGORICAL + NUMERIC + [LABEL])
    missing = required - set(data.columns)
    if missing:
        raise ValueError(f"Training dataset is missing columns: {', '.join(sorted(missing))}")
    data = data.select(*CATEGORICAL, *NUMERIC, F.col(LABEL).cast("double").alias(LABEL)).na.drop()
    total = data.count()
    if total < 100 or data.select(LABEL).distinct().count() < 2:
        raise ValueError("Training requires at least 100 rows and both fraud_label classes")

    train, test = data.randomSplit([0.8, 0.2], seed=2026)
    model = build_pipeline().fit(train)
    predictions = model.transform(test).persist()
    evaluator = BinaryClassificationEvaluator(labelCol=LABEL, rawPredictionCol="rawPrediction", metricName="areaUnderROC")
    auc = float(evaluator.evaluate(predictions))
    counts = predictions.agg(
        F.sum(F.when((F.col(LABEL) == 1) & (F.col("prediction") == 1), 1).otherwise(0)).alias("tp"),
        F.sum(F.when((F.col(LABEL) == 0) & (F.col("prediction") == 1), 1).otherwise(0)).alias("fp"),
        F.sum(F.when((F.col(LABEL) == 1) & (F.col("prediction") == 0), 1).otherwise(0)).alias("fn"),
        F.sum(F.when(F.col(LABEL) == 1, 1).otherwise(0)).alias("actual_positive"),
        F.sum(F.when(F.col("prediction") == 1, 1).otherwise(0)).alias("predicted_positive"),
        F.count(F.lit(1)).alias("test_rows"),
    ).first()
    tp, fp, fn = int(counts["tp"] or 0), int(counts["fp"] or 0), int(counts["fn"] or 0)
    precision = tp / (tp + fp) if tp + fp else 0.0
    recall = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * precision * recall / (precision + recall) if precision + recall else 0.0
    positive_rate = float(counts["actual_positive"] / counts["test_rows"])
    predicted_positive_rate = float(counts["predicted_positive"] / counts["test_rows"])
    predictions.unpersist()
    model.write().overwrite().save(model_path)
    metrics = {
        "trained_at_utc": datetime.now(timezone.utc).isoformat(),
        "dataset_rows": int(total),
        "train_rows": int(train.count()),
        "test_rows": int(counts["test_rows"]),
        "test_positive_rate": positive_rate,
        "predicted_positive_rate": predicted_positive_rate,
        "roc_auc": auc,
        "precision": precision,
        "recall": recall,
        "f1": f1,
    }
    return metrics
