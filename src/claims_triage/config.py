"""Runtime configuration, loaded from environment variables (or a local .env file)."""

from functools import lru_cache

from pydantic import Field
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(env_file=".env", env_file_encoding="utf-8", extra="ignore")

    # Microsoft Foundry project; model deployments are addressed by name
    foundry_project_endpoint: str = Field(
        default="",
        description="e.g. https://fdy-claims-prod-uks.services.ai.azure.com/api/projects/claims-triage",
    )
    coordinator_deployment: str = "gpt-4o"
    specialist_deployment: str = "gpt-4o-mini"

    # Azure Cosmos DB (NoSQL) — in-flight claim state and workflow checkpoints
    cosmos_endpoint: str = ""
    cosmos_database: str = "claims"
    cosmos_claims_container: str = "claims"
    cosmos_checkpoints_container: str = "checkpoints"

    # Observability
    applicationinsights_connection_string: str = ""
    otel_service_name: str = "claims-triage"

    # External systems the specialist tools call
    fraud_api_url: str = "http://localhost:8081"
    estimation_api_url: str = "http://localhost:8082"
    policy_api_url: str = "http://localhost:8083"
    external_api_timeout_s: float = 10.0
    # Optional Entra ID scope used to get a bearer token for the external APIs
    external_api_scope: str = ""

    # Business guardrails applied on top of the coordinator's decision
    fraud_refer_threshold: float = 0.6
    fraud_reject_threshold: float = 0.9
    auto_approve_limit_gbp: float = 5000.0

    # Max handoffs before the workflow is force-terminated
    max_turns: int = 12


@lru_cache
def get_settings() -> Settings:
    return Settings()
