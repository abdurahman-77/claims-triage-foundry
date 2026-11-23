import json
from datetime import date, timedelta
from pathlib import Path

import pytest
from pydantic import ValidationError

from claims_triage.models import Claim

ROOT = Path(__file__).resolve().parents[1]


def _claim(**overrides: object) -> dict[str, object]:
    base: dict[str, object] = {
        "claim_id": "CLM-000123",
        "policy_number": "POL-UK12345",
        "incident_date": "2026-01-15",
        "description": "Rear-ended at a roundabout, bumper damaged.",
        "estimate_gbp": 1200.0,
    }
    return {**base, **overrides}


def test_sample_claim_is_valid() -> None:
    Claim.model_validate(json.loads((ROOT / "examples/sample_claim.json").read_text()))


@pytest.mark.parametrize(
    "overrides",
    [
        {"claim_id": "123"},
        {"policy_number": "uk-1"},
        {"estimate_gbp": 0},
        {"description": "short"},
        {"incident_date": (date.today() + timedelta(days=2)).isoformat()},
        {"unexpected": "field"},
    ],
)
def test_invalid_claims_rejected(overrides: dict[str, object]) -> None:
    with pytest.raises(ValidationError):
        Claim.model_validate(_claim(**overrides))


def test_pydantic_model_matches_json_schema_required_fields() -> None:
    schema = json.loads((ROOT / "schemas/claim.schema.json").read_text())
    assert set(schema["required"]) == set(Claim.model_fields)
