"""Shared Spark configuration for the local Silo S3-compatible lakehouse."""

from __future__ import annotations

import os
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_BUCKET = "insurance-fraud-data"
HADOOP_AWS_VERSION = "3.4.1"


def load_project_env() -> None:
    """Load missing variables from the project .env without printing credentials."""
    env_file = ROOT / ".env"
    if not env_file.is_file():
        return
    for line in env_file.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip("\"'"))


def lakehouse_root() -> str:
    return os.environ.get("LAKEHOUSE_ROOT", f"s3a://{DEFAULT_BUCKET}").rstrip("/")


def lakehouse_path(root: str, relative: str) -> str:
    return f"{root.rstrip('/')}/{relative.strip('/')}"


def configure_spark(builder):
    """Add Silo endpoint configuration; dependencies are supplied by spark-submit."""
    load_project_env()
    endpoint = os.environ.get("SILO_ENDPOINT", "http://localhost:9000")
    access_key = os.environ.get("MINIO_ROOT_USER")
    secret_key = os.environ.get("MINIO_ROOT_PASSWORD")
    local_tmp = ROOT / ".tools" / "spark-tmp"
    s3a_buffer = ROOT / ".tools" / "s3a-buffer"
    local_tmp.mkdir(parents=True, exist_ok=True)
    s3a_buffer.mkdir(parents=True, exist_ok=True)

    builder = (
        builder
        .config("spark.hadoop.fs.s3a.endpoint", endpoint)
        .config("spark.hadoop.fs.s3a.endpoint.region", os.environ.get("SILO_REGION", "us-east-1"))
        .config("spark.hadoop.fs.s3a.path.style.access", "true")
        .config("spark.hadoop.fs.s3a.connection.ssl.enabled",
                "true" if endpoint.lower().startswith("https://") else "false")
        .config("spark.hadoop.fs.s3a.impl", "org.apache.hadoop.fs.s3a.S3AFileSystem")
        .config("spark.delta.logStore.s3a.impl", "io.delta.storage.S3SingleDriverLogStore")
        .config("spark.hadoop.fs.s3a.buffer.dir", str(s3a_buffer))
        .config("spark.hadoop.hadoop.tmp.dir", str(local_tmp))
        .config("spark.local.dir", str(local_tmp))
    )
    if access_key and secret_key:
        builder = (
            builder
            .config("spark.hadoop.fs.s3a.access.key", access_key)
            .config("spark.hadoop.fs.s3a.secret.key", secret_key)
            .config("spark.hadoop.fs.s3a.aws.credentials.provider",
                    "org.apache.hadoop.fs.s3a.SimpleAWSCredentialsProvider")
        )
    else:
        raise RuntimeError("MINIO_ROOT_USER and MINIO_ROOT_PASSWORD must be set in .env or the environment")

    return builder.getOrCreate()


def resolve_data_path(value: str | Path) -> str:
    """Preserve object-store URIs; resolve local paths relative to the project."""
    value = str(value)
    if value.startswith(("s3a://", "s3://")):
        return value
    path = Path(value)
    return str(path if path.is_absolute() else ROOT / path)
