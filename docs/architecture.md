# Architecture

## Components

| Component | Azure service | Purpose |
| --- | --- | --- |
| Triage API | Azure Container Apps (`ca-claims-triage-<env>`) | FastAPI service that runs the workflow |
| Models | Microsoft Foundry (`fdy-claims-<env>-uks`, uksouth) | `gpt-4o` coordinator, `gpt-4o-mini` specialists |
| State | Azure Cosmos DB for NoSQL, serverless | `claims` (status/result) and `checkpoints` (workflow state) |
| Telemetry | Application Insights + Log Analytics | Traces, logs, token metrics |
| Images | Azure Container Registry | Pulled by the app's managed identity |
| Identity | User-assigned managed identity | One identity, data-plane roles only, no keys |

## Request flow

```mermaid
sequenceDiagram
    participant Client
    participant API as Triage API
    participant DB as Cosmos DB
    participant CO as Coordinator (gpt-4o)
    participant V as Validation
    participant F as Fraud
    participant E as Estimation

    Client->>API: POST /claims/triage {claim}
    API->>API: validate against Claim schema (422 on failure)
    API->>DB: upsert status=in_progress
    API->>CO: "Triage this claim: {...}"
    CO->>V: handoff
    V->>V: verify_policy_coverage() → Policy API
    V-->>CO: handback {policy_valid, ...}
    CO->>F: handoff
    F->>F: check_fraud_score() → Fraud API
    F-->>CO: handback {fraud_score, signals}
    CO->>E: handoff
    E->>E: validate_estimate() → Estimation API
    E-->>CO: handback {recommended_gbp, ...}
    CO-->>API: FINAL_DECISION {decision, rationale, ...}
    API->>API: guardrails (decision.py)
    API->>DB: upsert status=decided, result
    API-->>Client: TriageResult
```

Agent Framework's own `CosmosCheckpointStorage` writes workflow checkpoints to Cosmos at
each superstep (container partitioned by `/workflow_name`). If a replica dies
mid-claim, the workflow can resume from the last checkpoint instead of re-running every
specialist.

## Design decisions

**Handoff, not a sequential pipeline.** The coordinator decides the routing, so it can skip
or reorder specialists, for example by not estimating a claim whose policy has lapsed.
`HandoffBuilder` generates the handoff tools for it. Specialists can only hand back to the
coordinator, which prevents loops between specialists.

**Two model tiers.** Routing and synthesis need the stronger model. Specialists make one tool
call and summarise the result, which `gpt-4o-mini` handles well at roughly 1/15th of the
per-token price.

**One tool per specialist.** A narrow toolset makes each agent's behaviour predictable,
testable and simple to trace. When you need a new capability, add a new specialist rather
than a second tool on an existing one.

**Guardrails in code.** The LLM's verdict is a proposal. `decision.py` enforces hard rules:
an invalid policy means reject, the fraud thresholds apply, and claims over the auto-approve
limit are referred. Guardrails can make a decision stricter but never more lenient. Every
override is recorded in `guardrails_applied` for audit.

**Framework adapter.** `framework.py` is the only module that imports `agent_framework`.
The Python API changed names between preview and 1.x (`ChatAgent` became `Agent`, and
`AzureOpenAIChatClient` became `FoundryChatClient`). The adapter is pinned to and tested
against `agent-framework` 1.26, and `tests/test_workflow_wiring.py` builds the real workflow
offline to catch API drift.

**Keyless by default.** Foundry and Cosmos run with `disableLocalAuth: true`. The app
authenticates with `DefaultAzureCredential`, which uses the managed identity in Azure and
`az login` locally.
