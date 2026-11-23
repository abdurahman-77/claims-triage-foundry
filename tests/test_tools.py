import json
from collections.abc import Iterator

import httpx
import pytest

from claims_triage.tools import _http, check_fraud_score, validate_estimate, verify_policy_coverage


@pytest.fixture
def captured() -> Iterator[list[httpx.Request]]:
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.path == "/v1/score":
            return httpx.Response(200, json={"score": 0.12, "signals": []})
        if request.url.path == "/v1/estimates/validate":
            return httpx.Response(200, json={"benchmark_gbp": 2000, "recommended_gbp": 2100})
        if request.url.path.startswith("/v1/policies/"):
            return httpx.Response(200, json={"active": True, "cover_type": "comprehensive"})
        return httpx.Response(404)

    _http.set_transport(httpx.MockTransport(handler))
    yield requests
    _http.set_transport(None)


async def test_fraud_tool_posts_claim(captured: list[httpx.Request]) -> None:
    result = await check_fraud_score(
        "CLM-000001", "POL-ABC123", "2026-01-01", "Bumper damage", 1200.0
    )
    assert result["score"] == 0.12
    assert json.loads(captured[0].content)["claim_id"] == "CLM-000001"


async def test_estimate_tool(captured: list[httpx.Request]) -> None:
    result = await validate_estimate("CLM-000001", "Bumper damage", 1200.0)
    assert result["recommended_gbp"] == 2100


async def test_policy_tool_passes_date(captured: list[httpx.Request]) -> None:
    result = await verify_policy_coverage("POL-ABC123", "2026-01-01")
    assert result["active"] is True
    assert captured[0].url.params["date"] == "2026-01-01"


async def test_tool_raises_on_http_error() -> None:
    _http.set_transport(httpx.MockTransport(lambda r: httpx.Response(500)))
    try:
        with pytest.raises(httpx.HTTPStatusError):
            await validate_estimate("CLM-000001", "x", 1.0)
    finally:
        _http.set_transport(None)


def test_tools_have_docstrings_for_the_llm() -> None:
    for tool in (check_fraud_score, validate_estimate, verify_policy_coverage):
        assert tool.__doc__ and len(tool.__doc__) > 40
