"""Publish historical claims as paced JSON events to Apache Kafka."""

from __future__ import annotations

import argparse
import csv
import json
import sys
import time
from dataclasses import dataclass
from datetime import date, datetime, timezone
from pathlib import Path
from typing import Any, Callable, Iterable

ROOT = Path(__file__).resolve().parents[2]
DEFAULT_FILE = ROOT / "data" / "raw" / "claims.csv"
DEFAULT_BROKER = "localhost:9092"
DEFAULT_TOPIC = "insurance-claims"
DELIVERY_TIMEOUT_SECONDS = 15.0

CLAIM_FIELDS = (
    "claim_id", "customer_id", "policy_id", "incident_date", "claim_date",
    "incident_type", "claim_amount", "vehicle_age", "vehicle_type", "region",
    "policy_type", "coverage_amount", "previous_claims", "customer_age",
    "policy_tenure_months", "days_between_incident_and_claim",
    "police_report_available", "witness_count", "claim_channel", "claim_hour",
)
INTEGER_FIELDS = {
    "vehicle_age", "previous_claims", "customer_age", "policy_tenure_months",
    "days_between_incident_and_claim", "witness_count", "claim_hour",
}
FLOAT_FIELDS = {"claim_amount", "coverage_amount"}
BOOLEAN_FIELDS = {"police_report_available"}
REQUIRED_COLUMNS = set(CLAIM_FIELDS)


@dataclass
class PublishReport:
    attempted: int = 0
    sent: int = 0
    failed: int = 0


def parse_args(argv: list[str] | None = None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--limit", type=positive_int, default=None, help="maximum CSV rows to process")
    parser.add_argument("--delay", type=non_negative_float, default=1.0, help="seconds between events")
    parser.add_argument("--broker", default=DEFAULT_BROKER, help="Kafka bootstrap server (default: localhost:9092)")
    parser.add_argument("--topic", default=DEFAULT_TOPIC, help="Kafka topic")
    parser.add_argument("--file", type=Path, default=DEFAULT_FILE, help="source claims CSV")
    parser.add_argument("--delivery-timeout", type=positive_float, default=DELIVERY_TIMEOUT_SECONDS,
                        help="seconds to wait for each broker delivery confirmation")
    return parser.parse_args(argv)


def positive_int(value: str) -> int:
    parsed = int(value)
    if parsed <= 0:
        raise argparse.ArgumentTypeError("must be greater than zero")
    return parsed


def positive_float(value: str) -> float:
    parsed = float(value)
    if parsed <= 0:
        raise argparse.ArgumentTypeError("must be greater than zero")
    return parsed


def non_negative_float(value: str) -> float:
    parsed = float(value)
    if parsed < 0:
        raise argparse.ArgumentTypeError("must be zero or greater")
    return parsed


def _required_text(row: dict[str, str], field: str) -> str:
    value = row.get(field)
    if value is None or not value.strip():
        raise ValueError(f"missing required value: {field}")
    return value.strip()


def build_event(row: dict[str, str], event_timestamp: datetime | None = None) -> dict[str, Any]:
    """Convert one CSV row to the public event contract, excluding label and approval."""
    claim: dict[str, Any] = {}
    for field in CLAIM_FIELDS:
        raw = _required_text(row, field)
        try:
            if field in INTEGER_FIELDS:
                claim[field] = int(raw)
            elif field in FLOAT_FIELDS:
                claim[field] = float(raw)
            elif field in BOOLEAN_FIELDS:
                normalized = raw.lower()
                if normalized not in {"0", "1", "true", "false"}:
                    raise ValueError("expected 0/1 or true/false")
                claim[field] = normalized in {"1", "true"}
            else:
                claim[field] = raw
        except ValueError as exc:
            raise ValueError(f"invalid {field}: {raw!r}") from exc
    try:
        incident_date = date.fromisoformat(claim["incident_date"])
        claim_date = date.fromisoformat(claim["claim_date"])
    except ValueError as exc:
        raise ValueError(f"invalid incident_date or claim_date: {exc}") from exc
    if claim_date < incident_date:
        raise ValueError("claim_date cannot be earlier than incident_date")
    if claim["claim_amount"] <= 0 or claim["coverage_amount"] <= 0:
        raise ValueError("claim_amount and coverage_amount must be positive")
    timestamp = event_timestamp or datetime.now(timezone.utc)
    if timestamp.tzinfo is None:
        timestamp = timestamp.replace(tzinfo=timezone.utc)
    return {
        "event_id": f"claim-created-{claim['claim_id']}",
        "event_type": "CLAIM_CREATED",
        "event_timestamp": timestamp.astimezone(timezone.utc).isoformat(timespec="milliseconds"),
        "claim": claim,
    }


def read_claim_rows(path: Path) -> tuple[list[str], Iterable[dict[str, str]]]:
    """Open and check the CSV schema; caller owns the returned iterator's stream lifetime."""
    # This helper materializes rows to keep the file closed before Kafka publishing begins.
    if not path.is_file():
        raise FileNotFoundError(f"Claims CSV not found: {path}")
    with path.open("r", newline="", encoding="utf-8-sig") as stream:
        reader = csv.DictReader(stream)
        columns = reader.fieldnames or []
        missing = REQUIRED_COLUMNS - set(columns)
        if missing:
            raise ValueError(f"CSV missing required columns: {', '.join(sorted(missing))}")
        return columns, list(reader)


def publish_claims(
    rows: Iterable[dict[str, str]], producer: Any, topic: str, *,
    limit: int | None = None, delay: float = 1.0, delivery_timeout: float = DELIVERY_TIMEOUT_SECONDS,
    sleep_fn: Callable[[float], None] = time.sleep,
    output: Callable[[str], None] = print,
) -> PublishReport:
    """Publish rows one at a time and count success only after delivery callback confirmation."""
    report = PublishReport()
    for row_number, row in enumerate(rows, start=1):
        if limit is not None and report.attempted >= limit:
            break
        report.attempted += 1
        try:
            event = build_event(row)
            value = json.dumps(event, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
            key = event["claim"]["claim_id"].encode("utf-8")
        except (ValueError, TypeError) as exc:
            report.failed += 1
            output(f"Row {row_number}: invalid claim; not published: {exc}")
        else:
            result: dict[str, Any] = {"done": False, "error": None}

            def on_delivery(error: Any, _message: Any, state: dict[str, Any] = result) -> None:
                if not state["done"]:
                    state["error"] = error
                    state["done"] = True

            try:
                producer.produce(topic=topic, key=key, value=value, callback=on_delivery)
                deadline = time.monotonic() + delivery_timeout
                while not result["done"] and time.monotonic() < deadline:
                    producer.poll(min(0.25, max(0.0, deadline - time.monotonic())))
                if not result["done"]:
                    result["done"] = True
                    result["error"] = TimeoutError(f"no delivery confirmation within {delivery_timeout:g}s")
                if result["error"] is None:
                    report.sent += 1
                else:
                    report.failed += 1
                    output(f"Row {row_number}: Kafka delivery failed: {result['error']}")
            except Exception as exc:  # Kafka client errors must be reported and counted.
                report.failed += 1
                output(f"Row {row_number}: Kafka publish error: {exc}")
        if delay and (limit is None or report.attempted < limit):
            sleep_fn(delay)
    return report


def main(argv: list[str] | None = None) -> int:
    args = parse_args(argv)
    try:
        _columns, rows = read_claim_rows(args.file)
    except (OSError, ValueError) as exc:
        print(f"Input error: {exc}", file=sys.stderr)
        return 2
    try:
        from confluent_kafka import Producer
    except ImportError:
        print("Kafka dependency missing. Install with: python -m pip install -r requirements-kafka.txt", file=sys.stderr)
        return 2
    producer = None
    try:
        producer = Producer({
            "bootstrap.servers": args.broker,
            "message.timeout.ms": int(args.delivery_timeout * 1000),
            "socket.timeout.ms": int(args.delivery_timeout * 1000),
        })
        report = publish_claims(rows, producer, args.topic, limit=args.limit, delay=args.delay,
                                delivery_timeout=args.delivery_timeout)
        print(f"Événements confirmés : {report.sent} | Échecs : {report.failed} | Tentatives : {report.attempted}")
        return 0 if report.failed == 0 else 1
    except Exception as exc:
        print(f"Kafka producer error: {exc}", file=sys.stderr)
        return 1
    finally:
        if producer is not None:
            remaining = producer.flush(args.delivery_timeout)
            if remaining:
                print(f"Warning: {remaining} Kafka message(s) still pending at shutdown", file=sys.stderr)


if __name__ == "__main__":
    raise SystemExit(main())
