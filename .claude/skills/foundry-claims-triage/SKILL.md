---
name: foundry-claims-triage
description: Context for building and changing the multi-agent claims triage system on Microsoft Foundry with Microsoft Agent Framework 1.0 (Python), Cosmos DB checkpoints, Application Insights and Azure Container Apps. Use when editing agents, tools, the handoff workflow, infra/main.bicep or deployment.
---

# Multi-agent claims triage on Microsoft Foundry

## Prerequisites
- Python 3.11, Azure CLI with the `containerapp` extension
- A Foundry resource with `gpt-4o` (coordinator) and `gpt-4o-mini` (specialist) deployments
- Azure Cosmos DB (NoSQL) and Application Insights

## Key libraries
- `agent-framework` (1.26+): Microsoft Agent Framework, used only via `src/claims_triage/framework.py`
- `azure-identity`: `DefaultAzureCredential` everywhere, user-assigned managed identity in Azure
- `azure-cosmos`: claim status store (`store.py`); checkpoints via `agent_framework_azure_cosmos`
- `azure-monitor-opentelemetry`: traces to App Insights (`telemetry.py`)

## Implementation map
1. Claims schema: `schemas/claim.schema.json` and `models.Claim` (keep them identical)
2. Foundry resource and model deployments: `infra/main.bicep` (`fdy-claims-<env>-uks`, uksouth)
3. Coordinator (`gpt-4o`) with `HandoffBuilder`: `agents/__init__.py`, `framework.build_handoff_workflow`
4. Specialists (`gpt-4o-mini`), one tool each: `agents/`, `tools/`
5. Container Apps hosting: `Dockerfile`, `infra/main.bicep`, `infra/scripts/deploy.sh`
6. OpenTelemetry to App Insights: `telemetry.py`, plus custom spans in `workflow.py`

## Gotchas
- Handoffs re-send the full conversation, so expect about 4.2x the tokens of a
  single-agent prototype. Size specialist TPM quota accordingly (Bicep `specialistModel.capacityK`).
- Pinned to `agent-framework` 1.26: use `Agent(client, instructions, ...)`, `FoundryChatClient`
  (project endpoint + async credential), and `agent_framework.orchestrations.HandoffBuilder`.
  Older samples that use `ChatAgent`, `AzureOpenAIChatClient` or `set_coordinator` are out of date.
- Handoff participants must set `require_per_service_call_history_persistence=True`,
  otherwise `build()` raises.
- Checkpoints use `agent_framework_azure_cosmos.CosmosCheckpointStorage`, and its container
  must be partitioned by `/workflow_name`.
- Foundry project calls need the **Azure AI User** role on the Foundry account.
- Deployments on a single Cognitive Services account must be created serially (`dependsOn`).
- Cosmos runs with `disableLocalAuth`. The identity needs the data-plane role
  `00000000-0000-0000-0000-000000000002`, not an ARM role.
- Set `AZURE_CLIENT_ID` in the container so `DefaultAzureCredential` picks the user-assigned identity.
