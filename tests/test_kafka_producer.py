import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from unittest.mock import Mock

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from kafka.producers import claims_producer as cp


@pytest.fixture
def row():
    return {
        "claim_id": "CLM0000001", "customer_id": "CUS000001", "policy_id": "POL000001",
        "incident_date": "2024-01-01", "claim_date": "2024-01-03", "incident_type": "collision",
        "claim_amount": "1250.50", "approved_amount": "900", "vehicle_age": "5",
        "vehicle_type": "sedan", "region": "north", "policy_type": "standard",
        "coverage_amount": "30000", "previous_claims": "1", "customer_age": "42",
        "policy_tenure_months": "48", "days_between_incident_and_claim": "2",
        "police_report_available": "1", "witness_count": "2", "claim_channel": "web",
        "claim_hour": "14", "fraud_label": "0",
    }


class ConfirmingProducer:
    def __init__(self, error=None):
        self.error = error
        self.produce_calls = []

    def produce(self, **kwargs):
        self.produce_calls.append(kwargs)
        self.callback = kwargs["callback"]

    def poll(self, _timeout):
        self.callback(self.error, Mock())


def test_builds_typed_event_and_excludes_training_only_fields(row):
    event = cp.build_event(row, datetime(2025, 1, 2, tzinfo=timezone.utc))
    assert event["event_type"] == "CLAIM_CREATED"
    assert event["event_timestamp"] == "2025-01-02T00:00:00.000+00:00"
    assert event["claim"]["claim_amount"] == 1250.50
    assert event["claim"]["police_report_available"] is True
    assert "fraud_label" not in event["claim"]
    assert "approved_amount" not in event["claim"]


def test_publish_uses_claim_id_as_key_and_utf8_json(row):
    producer = ConfirmingProducer()
    report = cp.publish_claims([row], producer, "insurance-claims", delay=0)
    call = producer.produce_calls[0]
    assert call["key"] == b"CLM0000001"
    assert call["topic"] == "insurance-claims"
    sent = json.loads(call["value"].decode("utf-8"))
    assert sent["claim"]["claim_id"] == "CLM0000001"
    assert report.sent == 1 and report.failed == 0


def test_invalid_line_is_counted_and_not_published(row):
    invalid = dict(row, claim_amount="not-a-number")
    producer = ConfirmingProducer()
    report = cp.publish_claims([invalid], producer, "claims", delay=0)
    assert report.failed == 1 and report.sent == 0
    assert producer.produce_calls == []


def test_delivery_error_is_counted_as_failure(row):
    producer = ConfirmingProducer(error=RuntimeError("broker rejected message"))
    report = cp.publish_claims([row], producer, "claims", delay=0)
    assert report.failed == 1 and report.sent == 0


def test_cli_parameters():
    args = cp.parse_args(["--limit", "5", "--delay", "0.2", "--broker", "kafka:9092", "--topic", "claims"])
    assert args.limit == 5 and args.delay == .2
    assert args.broker == "kafka:9092" and args.topic == "claims"
    assert cp.parse_args([]).topic == "insurance-claims"
    with pytest.raises(SystemExit):
        cp.parse_args(["--limit", "0"])


def test_schema_validation(tmp_path, row):
    path = tmp_path / "bad.csv"
    path.write_text("claim_id,fraud_label\nx,0\n", encoding="utf-8")
    with pytest.raises(ValueError, match="missing required columns"):
        cp.read_claim_rows(path)

