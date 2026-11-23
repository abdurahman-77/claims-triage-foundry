# Claims Triage on Microsoft Foundry

[![CI](https://github.com/abdurahman-77/claims-triage-foundry/actions/workflows/ci.yml/badge.svg)](https://github.com/abdurahman-77/claims-triage-foundry/actions/workflows/ci.yml)
![Python](https://img.shields.io/badge/python-3.11-blue)
![License](https://img.shields.io/badge/license-MIT-green)

A multi-agent insurance claims triage service built with **Microsoft Agent Framework 1.0
(Python)** on **Microsoft Foundry**. It is pinned to `agent-framework` 1.26. A `gpt-4o` coordinator receives a claim and hands it off
to three `gpt-4o-mini` specialists. Each specialist is bound to one real tool that calls an
external system. The coordinator combines their findings into a decision, and deterministic
guardrails get the final say.

```mermaid
flowchart LR
    C([Claim JSON]) --> API[FastAPI on<br/>Azure Container Apps]
    API --> CO{{Coordinator<br/>gpt-4o}}
    CO -- handoff --> V[Validation agent<br/>gpt-4o-mini]
    CO -- handoff --> F[Fraud agent<br/>gpt-4o-mini]
    CO -- handoff --> E[Estimation agent<br/>gpt-4o-mini]
    V -- verify_policy_coverage --> PS[(Policy admin API)]
    F -- check_fraud_score --> FS[(Fraud scoring API)]
    E -- validate_estimate --> ES[(Estimation API)]
    V & F & E -- handback --> CO
    CO --> G[Guardrails<br/>decision.py] --> R([approve / refer / reject])
    API <--> DB[(Cosmos DB<br/>claims + checkpoints)]
    API -. OpenTelemetry .-> AI[(Application Insights)]
```

## Features

- **Handoff orchestration.** `HandoffBuilder` generates the handoff tools. The coordinator
  can route to any specialist, and each specialist can only hand back to the coordinator.
- **One tool per specialist.** Each tool is a typed, documented Python function
  ([`src/claims_triage/tools`](src/claims_triage/tools)).
- **Deterministic guardrails.** Fraud thresholds, policy validity and auto-approve limits
  are enforced in plain code ([`decision.py`](src/claims_triage/decision.py)) after the
  LLM verdict.
- **Durable state.** Cosmos DB (NoSQL) stores in-flight claim status and Agent Framework
  workflow checkpoints.
- **Observability.** `azure-monitor-opentelemetry` sends agent, tool and token spans to
  Application Insights.
- **Keyless.** `DefaultAzureCredential` and a user-assigned managed identity are used
  everywhere. Local auth is disabled on Foundry and Cosmos.
- **Infrastructure as code.** A single Bicep template ([`infra/main.bicep`](infra/main.bicep))
  defines all resources.

## Quickstart

Prerequisites: Python 3.11, [uv](https://docs.astral.sh/uv/), and the Azure CLI with the
`containerapp` extension. You also need a Foundry resource with `gpt-4o` and `gpt-4o-mini`
deployments. Run `make deploy` to provision one.

```bash
git clone https://github.com/abdurahman-77/claims-triage-foundry.git
cd claims-triage-foundry
make install                 # uv sync, with dev dependencies
cp .env.example .env         # fill in FOUNDRY_ENDPOINT etc.
az login                     # DefaultAzureCredential uses your CLI login locally
make test                    # unit tests, no Azure needed

uv run claims-triage run examples/sample_claim.json   # triage one claim
make serve                                            # API on http://localhost:8000/docs
```

```bash
curl -s localhost:8000/claims/triage -H 'content-type: application/json' \
  -d @examples/sample_claim.json | jq
```

## Deploy to Azure

```bash
az login
RESOURCE_GROUP=rg-claims-prod-uks make deploy
```

This provisions the Foundry resource `fdy-claims-prod-uks` (uksouth) with both model
deployments, plus Cosmos DB, Application Insights, ACR and Container Apps. It then builds the
image in ACR and rolls it out. See [docs/deployment.md](docs/deployment.md).

## Repository layout

```
├── src/claims_triage/
│   ├── agents/          # coordinator + specialist definitions and prompts
│   ├── tools/           # one external-system tool per specialist
│   ├── framework.py     # the only module that imports agent_framework
│   ├── workflow.py      # builds and runs the handoff workflow for one claim
│   ├── decision.py      # verdict parsing + deterministic guardrails
│   ├── store.py         # Cosmos DB claim store + checkpoint storage
│   ├── telemetry.py     # Application Insights / OpenTelemetry
│   ├── api.py           # FastAPI service
│   └── cli.py           # `claims-triage run|serve`
├── schemas/             # JSON Schema for the claim payload
├── examples/            # sample claims
├── infra/               # Bicep + deploy scripts
├── tests/               # pytest suite (no network, no Azure)
├── docs/                # architecture, agents, deployment, observability, cost
├── .github/             # CI, issue/PR templates, Dependabot
├── AGENTS.md            # instructions for coding agents (Codex, Claude Code, Copilot)
└── CLAUDE.md            # Claude Code entry point → AGENTS.md
```

## Documentation

| Doc | What's in it |
| --- | --- |
| [Architecture](docs/architecture.md) | Components, request flow, design decisions |
| [Agents & tools](docs/agents.md) | Each agent's role, tool contract, and how to add a specialist |
| [Deployment](docs/deployment.md) | Provisioning, quota, identity and roles, rollout |
| [Observability](docs/observability.md) | Traces, KQL queries, alerts |
| [Cost & tokens](docs/cost-and-tokens.md) | Why handoffs cost about 4.2x the tokens, and how to reduce it |

## Contributing

See [CONTRIBUTING.md](CONTRIBUTING.md). Report security issues privately as described in
[SECURITY.md](SECURITY.md).

## License

[MIT](LICENSE)
