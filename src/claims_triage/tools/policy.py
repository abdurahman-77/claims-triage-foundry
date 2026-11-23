from typing import Annotated, Any

from pydantic import Field

from claims_triage.config import get_settings
from claims_triage.tools._http import request_json


async def verify_policy_coverage(
    policy_number: Annotated[str, Field(description="Policy number, e.g. POL-UK12345")],
    incident_date: Annotated[str, Field(description="Incident date in ISO format YYYY-MM-DD")],
) -> dict[str, Any]:
    """Check that a policy was active on the incident date and what it covers.

    Returns a dict with ``active`` (bool), ``cover_type``, ``excess_gbp`` and
    ``exclusions`` (list of excluded perils).
    """
    return await request_json(
        get_settings().policy_api_url,
        "GET",
        f"/v1/policies/{policy_number}/coverage?date={incident_date}",
    )
