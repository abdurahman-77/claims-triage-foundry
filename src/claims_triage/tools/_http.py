"""Shared async HTTP plumbing for the specialist tools.

Tools call external systems (fraud scoring, estimation, policy admin). When
EXTERNAL_API_SCOPE is set, requests carry an Entra ID bearer token obtained through
DefaultAzureCredential, so the container's managed identity is used in Azure.
"""

from typing import Any

import httpx

from claims_triage.config import get_settings

# Tests swap this for an httpx.MockTransport.
_transport: httpx.AsyncBaseTransport | None = None


def set_transport(transport: httpx.AsyncBaseTransport | None) -> None:
    global _transport
    _transport = transport


async def _auth_headers() -> dict[str, str]:
    scope = get_settings().external_api_scope
    if not scope:
        return {}
    from azure.identity.aio import DefaultAzureCredential

    async with DefaultAzureCredential() as credential:
        token = await credential.get_token(scope)
    return {"Authorization": f"Bearer {token.token}"}


async def request_json(
    base_url: str, method: str, path: str, *, json: dict[str, Any] | None = None
) -> dict[str, Any]:
    settings = get_settings()
    async with httpx.AsyncClient(
        base_url=base_url,
        timeout=settings.external_api_timeout_s,
        transport=_transport,
        headers=await _auth_headers(),
    ) as client:
        response = await client.request(method, path, json=json)
        response.raise_for_status()
        data: dict[str, Any] = response.json()
        return data
