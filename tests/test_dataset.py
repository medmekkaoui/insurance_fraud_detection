import importlib.util
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.data.validate_dataset import validate

spec = importlib.util.spec_from_file_location("generate_claims", ROOT / "scripts" / "generate_claims.py")
generator = importlib.util.module_from_spec(spec)
assert spec.loader is not None
spec.loader.exec_module(generator)


def test_generation_is_reproducible():
    assert generator.generate_claims(100, 42) == generator.generate_claims(100, 42)


def test_constraints_and_label_balance(tmp_path):
    claims = generator.generate_claims(3000, 42)
    path = tmp_path / "claims.csv"
    generator.write_claims(claims, path)
    assert validate(path) == []
    labels = [row["fraud_label"] for row in claims]
    rate = sum(labels) / len(labels)
    assert 0.08 <= rate <= 0.15
    assert len({row["claim_id"] for row in claims}) == len(claims)
    assert all(row["claim_amount"] > 0 for row in claims)
    assert all(row["claim_date"] >= row["incident_date"] for row in claims)
    assert all(0 <= row["approved_amount"] <= row["claim_amount"] for row in claims)


def test_generator_rejects_invalid_size():
    try:
        generator.generate_claims(0, 1)
    except ValueError:
        return
    raise AssertionError("rows=0 should be rejected")
