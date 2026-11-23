#!/usr/bin/env bash
# Grant the signed-in developer the same data-plane roles the app's managed identity has,
# so DefaultAzureCredential (via `az login`) works when running locally.
# Usage: RESOURCE_GROUP=rg-claims-prod-uks ./infra/scripts/grant-local-dev.sh
set -euo pipefail

RESOURCE_GROUP="${RESOURCE_GROUP:-rg-claims-prod-uks}"
ME="$(az ad signed-in-user show --query id -o tsv)"

FOUNDRY_ID="$(az cognitiveservices account list -g "$RESOURCE_GROUP" --query "[0].id" -o tsv)"
az role assignment create --assignee-object-id "$ME" --assignee-principal-type User \
  --role "Azure AI User" --scope "$FOUNDRY_ID" --output none

COSMOS="$(az cosmosdb list -g "$RESOURCE_GROUP" --query "[0].name" -o tsv)"
az cosmosdb sql role assignment create -g "$RESOURCE_GROUP" --account-name "$COSMOS" \
  --role-definition-id 00000000-0000-0000-0000-000000000002 \
  --principal-id "$ME" --scope "/" --output none

echo "Granted Foundry + Cosmos data access to $ME"
