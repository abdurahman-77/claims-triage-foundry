from typing import Annotated, Any

from pydantic import Field

from claims_triage.config import get_settings
from claims_triage.tools._http import request_json


async def validate_estimate(
    claim_id: Annotated[str, Field(description="Claim identifier, e.g. CLM-000123")],
    description: Annotated[str, Field(description="Free-text incident description")],
    estimate_gbp: Annotated[float, Field(description="Claimed repair estimate in GBP")],
) -> dict[str, Any]:
    """Benchmark the claimed estimate against market repair costs.

    Returns a dict with ``benchmark_gbp`` (expected cost), ``variance_pct`` (how far the
    claim deviates from the benchmark) and ``recommended_gbp`` (amount to approve).
    """
    return await request_json(
        get_settings().estimation_api_url,
        "POST",
        "/v1/estimates/validate",
        json={"claim_id": claim_id, "description": description, "estimate_gbp": estimate_gbp},
    )
