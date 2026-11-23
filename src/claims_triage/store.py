"""Azure Cosmos DB (NoSQL) persistence.

* ``ClaimStore`` tracks in-flight claims (status + final result), partitioned by /claim_id.
* Workflow checkpoints use Agent Framework's own ``CosmosCheckpointStorage``
  (see ``framework.cosmos_checkpoint_storage``), partitioned by /workflow_name, so a
  workflow interrupted mid-handoff (replica restart, scale-in) can resume.

Both authenticate with DefaultAzureCredential, so the account can run with local
(key) auth disabled. The identity needs the "Cosmos DB Built-in Data Contributor" role.
"""

from datetime import UTC, datetime
from typing import Any

from azure.cosmos.aio import ContainerProxy, CosmosClient
from azure.cosmos.exceptions import CosmosResourceNotFoundError
from azure.identity.aio import DefaultAzureCredential

from claims_triage import framework
from claims_triage.config import Settings
from claims_triage.models import Claim, ClaimStatus, TriageResult


class CosmosStores:
    """Owns the Cosmos clients; open once at app startup and close on shutdown."""

    def __init__(self, settings: Settings) -> None:
        self._credential = DefaultAzureCredential()
        self._client = CosmosClient(settings.cosmos_endpoint, credential=self._credential)
        db = self._client.get_database_client(settings.cosmos_database)
        self.claims = ClaimStore(db.get_container_client(settings.cosmos_claims_container))
        self.checkpoints = framework.cosmos_checkpoint_storage(settings)

    async def close(self) -> None:
        await self.checkpoints.close()
        await self._client.close()
        await self._credential.close()


class ClaimStore:
    def __init__(self, container: ContainerProxy) -> None:
        self._c = container

    async def upsert_status(
        self,
        claim: Claim,
        status: ClaimStatus,
        result: TriageResult | None = None,
        error: str | None = None,
    ) -> None:
        await self._c.upsert_item(
            {
                "id": claim.claim_id,
                "claim_id": claim.claim_id,
                "claim": claim.model_dump(mode="json"),
                "status": status.value,
                "result": result.model_dump(mode="json") if result else None,
                "error": error,
                "updated_at": datetime.now(UTC).isoformat(),
            }
        )

    async def get(self, claim_id: str) -> dict[str, Any] | None:
        try:
            item: dict[str, Any] = await self._c.read_item(claim_id, partition_key=claim_id)
            return item
        except CosmosResourceNotFoundError:
            return None
