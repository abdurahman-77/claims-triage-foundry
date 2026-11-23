#!/usr/bin/env bash
# Provision infrastructure, build the image in ACR and roll it out to Container Apps.
# Usage: RESOURCE_GROUP=rg-claims-prod ./infra/scripts/deploy.sh
set -euo pipefail

RESOURCE_GROUP="${RESOURCE_GROUP:-rg-claims-prod-uks}"
LOCATION="${LOCATION:-uksouth}"
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"
TAG="${TAG:-$(git -C "$ROOT" rev-parse --short HEAD 2>/dev/null || date +%s)}"

az extension add --name containerapp --upgrade --only-show-errors
az provider register --namespace Microsoft.App --wait
az provider register --namespace Microsoft.CognitiveServices --wait

echo ">> Resource group $RESOURCE_GROUP ($LOCATION)"
az group create --name "$RESOURCE_GROUP" --location "$LOCATION" --output none

echo ">> Provisioning infrastructure (Foundry, Cosmos DB, App Insights, ACR, ACA)"
az deployment group create \
  --resource-group "$RESOURCE_GROUP" \
  --template-file "$ROOT/infra/main.bicep" \
  --parameters "$ROOT/infra/main.bicepparam" \
  --name "claims-triage-$TAG" --output none

out() {
  az deployment group show -g "$RESOURCE_GROUP" -n "claims-triage-$TAG" \
    --query "properties.outputs.$1.value" -o tsv
}
ACR_NAME="$(out acrName)"
APP_NAME="$(out containerAppName)"

echo ">> Building image in $ACR_NAME"
az acr build --registry "$ACR_NAME" --image "claims-triage:$TAG" "$ROOT"

echo ">> Rolling out to $APP_NAME"
az containerapp update \
  --resource-group "$RESOURCE_GROUP" \
  --name "$APP_NAME" \
  --image "$ACR_NAME.azurecr.io/claims-triage:$TAG" --output none

echo ">> Done: $(out appUrl)"
