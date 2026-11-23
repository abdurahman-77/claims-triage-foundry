"""Deterministic guardrails applied after the coordinator's LLM decision.

The LLM proposes; these rules have the final say. Keeping them in plain code makes the
business policy auditable and unit-testable without calling a model.
"""

import json
import re

from claims_triage.config import Settings
from claims_triage.models import Claim, CoordinatorVerdict, Decision, TokenUsage, TriageResult

_JSON_BLOCK = re.compile(r"\{.*\}", re.DOTALL)
_SEVERITY = {Decision.APPROVE: 0, Decision.REFER: 1, Decision.REJECT: 2}


def parse_verdict(text: str) -> CoordinatorVerdict:
    """Extract the coordinator's JSON verdict, tolerating code fences or surrounding prose."""
    match = _JSON_BLOCK.search(text)
    if not match:
        raise ValueError("coordinator did not return a JSON verdict")
    return CoordinatorVerdict.model_validate(json.loads(match.group(0)))


def _escalate(current: Decision, minimum: Decision) -> Decision:
    return minimum if _SEVERITY[minimum] > _SEVERITY[current] else current


def apply_guardrails(
    claim: Claim, verdict: CoordinatorVerdict, settings: Settings, usage: TokenUsage | None = None
) -> TriageResult:
    decision = verdict.decision
    applied: list[str] = []

    if verdict.policy_valid is False and decision != Decision.REJECT:
        decision = Decision.REJECT
        applied.append("policy_invalid_reject")

    if verdict.fraud_score is None:
        if decision == Decision.APPROVE:
            decision = Decision.REFER
            applied.append("missing_fraud_score_refer")
    else:
        if verdict.fraud_score >= settings.fraud_reject_threshold:
            minimum, rule = Decision.REJECT, "fraud_reject_threshold"
        elif verdict.fraud_score >= settings.fraud_refer_threshold:
            minimum, rule = Decision.REFER, "fraud_refer_threshold"
        else:
            minimum, rule = Decision.APPROVE, ""
        escalated = _escalate(decision, minimum)
        if escalated != decision:
            decision = escalated
            applied.append(rule)

    amount = verdict.approved_estimate_gbp or claim.estimate_gbp
    if decision == Decision.APPROVE and amount > settings.auto_approve_limit_gbp:
        decision = Decision.REFER
        applied.append("auto_approve_limit_refer")

    return TriageResult(
        claim_id=claim.claim_id,
        decision=decision,
        rationale=verdict.rationale,
        fraud_score=verdict.fraud_score,
        approved_estimate_gbp=verdict.approved_estimate_gbp,
        policy_valid=verdict.policy_valid,
        guardrails_applied=applied,
        usage=usage or TokenUsage(),
    )
