"""Specialist tools. Each specialist agent is bound to exactly one of these functions.

Agent Framework turns a plain Python function into a tool from its type hints,
``Annotated`` field descriptions and docstring, so keep all three accurate.
"""

from claims_triage.tools.estimation import validate_estimate
from claims_triage.tools.fraud import check_fraud_score
from claims_triage.tools.policy import verify_policy_coverage

__all__ = ["check_fraud_score", "validate_estimate", "verify_policy_coverage"]
