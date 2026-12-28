"""Great Expectations checks applied to Spark Silver micro-batches."""

from __future__ import annotations

import json
import os
from datetime import datetime, timezone
from pathlib import Path


def validate_silver_microbatch(dataframe, batch_id: int) -> dict[str, object]:
    """Validate a Spark micro-batch and persist a compact, non-row-level report."""
    try:
        import great_expectations as gx
        from great_expectations import expectations as gxe
    except ImportError as exc:
        raise RuntimeError(
            "Great Expectations is required for Silver. Install requirements-spark.txt."
        ) from exc

    context = gx.get_context(mode="ephemeral")
    source = context.data_sources.add_spark(name="silver_microbatch")
    asset = source.add_dataframe_asset(name="validated_claims")
    definition = asset.add_batch_definition_whole_dataframe("all_rows")
    batch = definition.get_batch(batch_parameters={"dataframe": dataframe})

    expectations = [
        gxe.ExpectColumnValuesToNotBeNull(column="claim_id"),
        gxe.ExpectColumnValuesToBeUnique(column="claim_id"),
        gxe.ExpectColumnValuesToNotBeNull(column="incident_date"),
        gxe.ExpectColumnValuesToNotBeNull(column="claim_date"),
        gxe.ExpectColumnValuesToBeBetween(
            column="claim_amount", min_value=0, strict_min=True, max_value=100000
        ),
        gxe.ExpectColumnValuesToBeBetween(
            column="coverage_amount", min_value=0, strict_min=True, max_value=100000
        ),
        gxe.ExpectColumnValuesToBeBetween(column="customer_age", min_value=18, max_value=100),
        gxe.ExpectColumnValuesToBeBetween(column="claim_hour", min_value=0, max_value=23),
    ]
    outcomes = []
    for expectation in expectations:
        result = batch.validate(expectation)
        outcomes.append({
            "expectation": expectation.__class__.__name__,
            "column": expectation.column,
            "success": bool(result.success),
        })

    report = {
        "checked_at_utc": datetime.now(timezone.utc).isoformat(),
        "batch_id": int(batch_id),
        "row_count": int(dataframe.count()),
        "success": all(item["success"] for item in outcomes),
        "expectations": outcomes,
    }
    report_dir = Path(os.environ.get("QUALITY_REPORT_DIR", "data/quality"))
    report_dir.mkdir(parents=True, exist_ok=True)
    stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S%fZ")
    report_path = report_dir / f"silver_batch_{batch_id}_{stamp}.json"
    report_path.write_text(json.dumps(report, indent=2), encoding="utf-8")
    report["report_path"] = str(report_path)
    if not report["success"]:
        failed = [item["expectation"] + ":" + str(item["column"])
                  for item in outcomes if not item["success"]]
        raise RuntimeError(
            f"Great Expectations failed for micro-batch {batch_id}: {', '.join(failed)}"
        )
    return report
