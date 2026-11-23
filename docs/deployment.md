# Deployment

## Prerequisites

- Azure CLI 2.60 or later: `az extension add --name containerapp --upgrade`
- Owner, or Contributor plus User Access Administrator, on the target resource group.
  The Bicep template creates role assignments.
- Model quota in **uksouth** for `gpt-4o` and `gpt-4o-mini` (GlobalStandard). Check it with:

```bash
az cognitiveservices usage list --location uksouth \
  --query "[?contains(name.value,'gpt-4o')].{model:name.value, used:currentValue, limit:limit}" -o table
```

## Sizing TPM quota

Each claim makes about 7 model calls: 4 on the coordinator (start plus one after each
handback) and 1–2 per specialist (tool call plus summary). Every call re-sends the growing
conversation (see [cost-and-tokens.md](cost-and-tokens.md)). A rough starting point is
~25k tokens per claim, split about 40% gpt-4o and 60% gpt-4o-mini.

| Target throughput | gpt-4o TPM | gpt-4o-mini TPM |
| --- | --- | --- |
| 5 claims/min | 50k | 75k |
| 20 claims/min | 200k | 300k |

Set this with `coordinatorModel.capacityK` and `specialistModel.capacityK` in
`infra/main.bicep`. Capacity is measured in units of 1k TPM. Measure real usage in App
Insights after the first deployment and adjust.

> Model versions (`2024-11-20`, `2024-07-18`) are parameters. Check
> [model retirements](https://learn.microsoft.com/azure/ai-foundry/openai/concepts/model-retirements)
> and bump them as needed.

## One-shot deploy

```bash
az login
az account set --subscription <id>
RESOURCE_GROUP=rg-claims-prod-uks ./infra/scripts/deploy.sh
```

The script:

1. Registers the `Microsoft.App` and `Microsoft.CognitiveServices` providers
2. Runs `az deployment group create` with `infra/main.bicep` and `main.bicepparam`
3. Runs `az acr build` to build the image in the registry (no local Docker needed)
4. Runs `az containerapp update` to roll out the new image as a new revision

## Identity & roles

All roles are granted to one user-assigned identity (`id-claims-<env>`):

| Scope | Role | Why |
| --- | --- | --- |
| Foundry account | Azure AI User | Call model deployments through the Foundry project endpoint |
| Cosmos account | Cosmos DB Built-in Data Contributor (data plane) | Read/write claims and checkpoints |
| ACR | AcrPull | Pull the image |

The container sets `AZURE_CLIENT_ID`, so `DefaultAzureCredential` selects this identity.

To run locally against the deployed resources, grant yourself the same data-plane roles:

```bash
RESOURCE_GROUP=rg-claims-prod-uks ./infra/scripts/grant-local-dev.sh
```

## External systems

Set `fraudApiUrl`, `estimationApiUrl` and `policyApiUrl` in `infra/main.bicepparam`. If
those APIs are protected by Entra ID, set `EXTERNAL_API_SCOPE` (for example
`api://claims-apis/.default`) and grant the managed identity an app role on them.

## Hardening checklist for production

- [ ] Private endpoints for Foundry, Cosmos and ACR, plus a VNet-integrated Container Apps environment
- [ ] Set `publicNetworkAccess: 'Disabled'` on Foundry and Cosmos once private networking is in place
- [ ] Put Front Door with WAF, or APIM, in front of the app. Ingress is public and unauthenticated by default.
- [ ] Enable Container Apps built-in auth (Easy Auth) or validate JWTs in the API
- [ ] Turn on Foundry content filters and abuse monitoring that fit your claims data
- [ ] Add availability tests and alerts (see [observability.md](observability.md))
