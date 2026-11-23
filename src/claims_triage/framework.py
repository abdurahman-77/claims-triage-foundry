"""Thin adapter over Microsoft Agent Framework (pinned to 1.x, verified against 1.26).

Every ``agent_framework`` import lives in this module. The framework's Python API changed
names during preview (``ChatAgent`` -> ``Agent``, ``set_coordinator`` -> ``with_start_agent``,
``AzureOpenAIChatClient`` -> ``FoundryChatClient``), so when the pin moves, this is the only
file that should need to change.
"""

from collections.abc import Callable, Sequence
from functools import lru_cache
from typing import Any

from claims_triage.config import Settings


@lru_cache
def _credential() -> Any:
    # One async credential per process: it caches tokens across all clients.
    from azure.identity.aio import DefaultAzureCredential

    return DefaultAzureCredential()


def chat_client(settings: Settings, deployment: str) -> Any:
    """Chat client for one model deployment in the Foundry project, authenticated with Entra ID."""
    from agent_framework.foundry import FoundryChatClient

    return FoundryChatClient(
        project_endpoint=settings.foundry_project_endpoint,
        model=deployment,
        credential=_credential(),
    )


def make_agent(
    client: Any, *, name: str, instructions: str, tools: Sequence[Callable[..., Any]] = ()
) -> Any:
    from agent_framework import Agent

    return Agent(
        client,
        instructions,
        name=name,
        tools=list(tools) or None,
        # Required by HandoffBuilder: handoff tool calls are short-circuited by middleware,
        # so history must be persisted per service call to stay consistent across handoffs.
        require_per_service_call_history_persistence=True,
    )


def build_handoff_workflow(
    *,
    coordinator: Any,
    specialists: Sequence[Any],
    termination: Callable[[list[Any]], bool],
    checkpoint_storage: Any | None = None,
) -> Any:
    """Coordinator routes to each specialist; specialists can only hand back to the coordinator."""
    from agent_framework.orchestrations import HandoffBuilder

    builder = (
        HandoffBuilder(name="claims_triage", participants=[coordinator, *specialists])
        .with_start_agent(coordinator)
        .add_handoff(coordinator, list(specialists))
    )
    for specialist in specialists:
        builder = builder.add_handoff(specialist, [coordinator])

    # Run end to end without pausing for human input between turns.
    builder = builder.with_autonomous_mode().with_termination_condition(termination)
    if checkpoint_storage is not None:
        builder = builder.with_checkpointing(checkpoint_storage)
    return builder.build()


def cosmos_checkpoint_storage(settings: Settings) -> Any:
    """Agent Framework's Cosmos DB checkpoint store (container partitioned by /workflow_name)."""
    from agent_framework_azure_cosmos import CosmosCheckpointStorage

    return CosmosCheckpointStorage(
        endpoint=settings.cosmos_endpoint,
        credential=_credential(),
        database_name=settings.cosmos_database,
        container_name=settings.cosmos_checkpoints_container,
    )


def enable_framework_instrumentation() -> None:
    """Turn on Agent Framework's OpenTelemetry spans (agent runs, tool calls, token usage).

    Exporters are configured separately by ``configure_azure_monitor``. Prompt and
    completion content is excluded because claim descriptions can contain personal data.
    """
    from agent_framework.observability import enable_instrumentation

    enable_instrumentation(enable_sensitive_data=False)
