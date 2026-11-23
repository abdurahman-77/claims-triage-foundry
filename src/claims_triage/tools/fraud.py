from typing import Annotated, Any

from pydantic import Field

from claims_triage.config import get_settings
from claims_triage.tools._http import request_json


async def check_fraud_score(
    claim_id: Annotated[str, Field(description="Claim identifier, e.g. CLM-000123")],
    policy_number: Annotated[str, Field(description="Policy number, e.g. POL-UK12345")],
    incident_date: Annotated[str, Field(description="Incident date in ISO format YYYY-MM-DD")],
    description: Annotated[str, Field(description="Free-text incident description")],
    estimate_gbp: Annotated[float, Field(description="Claimed repair estimate in GBP")],
) -> dict[str, Any]:
    """Score a claim for fraud risk using the fraud scoring service.

    Returns a dict with ``score`` (0.0 = no risk, 1.0 = certain fraud) and ``signals``,
    a list of human-readable reasons that contributed to the score.
    """
    return await request_json(
        get_settings().fraud_api_url,
        "POST",
        "/v1/score",
        json={
            "claim_id": claim_id,
            "policy_number": policy_number,
            "incident_date": incident_date,
            "description": description,
            "estimate_gbp": estimate_gbp,
        },
    )
