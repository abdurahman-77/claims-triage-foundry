import pytest

from claims_triage.config import Settings
from claims_triage.decision import apply_guardrails, parse_verdict
from claims_triage.models import Claim, CoordinatorVerdict, Decision

SETTINGS = Settings(
    fraud_refer_threshold=0.6, fraud_reject_threshold=0.9, auto_approve_limit_gbp=5000
)
CLAIM = Claim(
    claim_id="CLM-000001",
    policy_number="POL-ABC123",
    incident_date="2026-01-01",
    description="Water leak damaged kitchen ceiling.",
    estimate_gbp=1500,
)


def _verdict(**kw: object) -> CoordinatorVerdict:
    base: dict[str, object] = {
        "decision": "approve",
        "rationale": "ok",
        "fraud_score": 0.1,
        "approved_estimate_gbp": 1400,
        "policy_valid": True,
    }
    return CoordinatorVerdict.model_validate({**base, **kw})


def test_parse_verdict_handles_code_fences() -> None:
    text = '```json\n{"decision": "refer", "rationale": "x"}\n```'
    assert parse_verdict(text).decision == Decision.REFER


def test_parse_verdict_without_json_raises() -> None:
    with pytest.raises(ValueError):
        parse_verdict("I could not decide.")


def test_clean_claim_is_approved() -> None:
    result = apply_guardrails(CLAIM, _verdict(), SETTINGS)
    assert result.decision == Decision.APPROVE
    assert result.guardrails_applied == []


@pytest.mark.parametrize(
    ("overrides", "expected", "rule"),
    [
        ({"policy_valid": False}, Decision.REJECT, "policy_invalid_reject"),
        ({"fraud_score": 0.95}, Decision.REJECT, "fraud_reject_threshold"),
        ({"fraud_score": 0.7}, Decision.REFER, "fraud_refer_threshold"),
        ({"fraud_score": None}, Decision.REFER, "missing_fraud_score_refer"),
        ({"approved_estimate_gbp": 9000}, Decision.REFER, "auto_approve_limit_refer"),
    ],
)
def test_guardrails_override_llm(
    overrides: dict[str, object], expected: Decision, rule: str
) -> None:
    result = apply_guardrails(CLAIM, _verdict(**overrides), SETTINGS)
    assert result.decision == expected
    assert rule in result.guardrails_applied


def test_guardrails_never_downgrade_a_reject() -> None:
    result = apply_guardrails(CLAIM, _verdict(decision="reject", fraud_score=0.7), SETTINGS)
    assert result.decision == Decision.REJECT
