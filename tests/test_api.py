from typing import Any

import pytest
from fastapi.testclient import TestClient

from claims_triage import api
from claims_triage.models import Claim, Decision, TriageResult

CLAIM = {
    "claim_id": "CLM-000123",
    "policy_number": "POL-UK12345",
    "incident_date": "2026-01-15",
    "description": "Rear-ended at a roundabout, bumper damaged.",
    "estimate_gbp": 1200.0,
}


@pytest.fixture
def client(monkeypatch: pytest.MonkeyPatch) -> TestClient:
    async def fake_triage(
        claim: Claim, settings: Any, checkpoint_storage: Any = None
    ) -> TriageResult:
        return TriageResult(claim_id=claim.claim_id, decision=Decision.APPROVE, rationale="ok")

    monkeypatch.setattr(api, "triage_claim", fake_triage)
    monkeypatch.delenv("COSMOS_ENDPOINT", raising=False)
    return TestClient(api.app)


def test_healthz(client: TestClient) -> None:
    with client:
        assert client.get("/healthz").json()["status"] == "ok"


def test_triage_endpoint(client: TestClient) -> None:
    with client:
        response = client.post("/claims/triage", json=CLAIM)
    assert response.status_code == 200
    assert response.json()["decision"] == "approve"


def test_triage_rejects_invalid_claim(client: TestClient) -> None:
    with client:
        response = client.post("/claims/triage", json={**CLAIM, "estimate_gbp": -1})
    assert response.status_code == 422
