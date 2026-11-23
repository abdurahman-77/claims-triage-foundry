// Claims triage infrastructure: Foundry (AIServices) + model deployments, Cosmos DB (NoSQL),
// Application Insights, ACR and Azure Container Apps, wired together with one
// user-assigned managed identity and Entra-only auth (no keys).
targetScope = 'resourceGroup'

@description('Short environment name used in resource names, e.g. prod')
param env string = 'prod'

@description('Azure region. uksouth keeps claims data in the UK.')
param location string = 'uksouth'

@description('Foundry resource name; also used as the custom subdomain')
param foundryName string = 'fdy-claims-${env}-uks'

@description('Coordinator model')
param coordinatorModel object = { name: 'gpt-4o', version: '2024-11-20', capacityK: 100 }

@description('Specialist model. Specialists make 3 calls per claim, so give them more TPM.')
param specialistModel object = { name: 'gpt-4o-mini', version: '2024-07-18', capacityK: 300 }

@description('Container image to run; deploy.sh sets this after the ACR build')
param image string = 'mcr.microsoft.com/k8se/quickstart:latest'

param fraudApiUrl string = ''
param estimationApiUrl string = ''
param policyApiUrl string = ''

var suffix = uniqueString(resourceGroup().id)
var tags = { app: 'claims-triage', env: env }
var foundryProjectEndpoint = 'https://${foundryName}.services.ai.azure.com/api/projects/claims-triage'

// Built-in role definition IDs
var roleAzureAIUser = '53ca6127-db72-4b80-b1b0-d745d6d5456d' // data actions on Foundry projects
var roleAcrPull = '7f951dda-4ed3-4680-a7ca-43fe172d538d'
var roleCosmosDataContributor = '00000000-0000-0000-0000-000000000002' // Cosmos data-plane role

resource identity 'Microsoft.ManagedIdentity/userAssignedIdentities@2023-01-31' = {
  name: 'id-claims-${env}'
  location: location
  tags: tags
}

// ---------- Observability ----------
resource logs 'Microsoft.OperationalInsights/workspaces@2023-09-01' = {
  name: 'log-claims-${env}-${suffix}'
  location: location
  tags: tags
  properties: { sku: { name: 'PerGB2018' }, retentionInDays: 30 }
}

resource appInsights 'Microsoft.Insights/components@2020-02-02' = {
  name: 'appi-claims-${env}'
  location: location
  tags: tags
  kind: 'web'
  properties: { Application_Type: 'web', WorkspaceResourceId: logs.id }
}

// ---------- Microsoft Foundry ----------
resource foundry 'Microsoft.CognitiveServices/accounts@2025-06-01' = {
  name: foundryName
  location: location
  tags: tags
  kind: 'AIServices'
  sku: { name: 'S0' }
  identity: { type: 'SystemAssigned' }
  properties: {
    customSubDomainName: foundryName
    allowProjectManagement: true
    disableLocalAuth: true
    publicNetworkAccess: 'Enabled'
  }
}

resource foundryProject 'Microsoft.CognitiveServices/accounts/projects@2025-06-01' = {
  parent: foundry
  name: 'claims-triage'
  location: location
  identity: { type: 'SystemAssigned' }
  properties: {}
}

resource coordinatorDeployment 'Microsoft.CognitiveServices/accounts/deployments@2025-06-01' = {
  parent: foundry
  name: coordinatorModel.name
  sku: { name: 'GlobalStandard', capacity: coordinatorModel.capacityK }
  properties: {
    model: { format: 'OpenAI', name: coordinatorModel.name, version: coordinatorModel.version }
  }
}

resource specialistDeployment 'Microsoft.CognitiveServices/accounts/deployments@2025-06-01' = {
  parent: foundry
  name: specialistModel.name
  sku: { name: 'GlobalStandard', capacity: specialistModel.capacityK }
  properties: {
    model: { format: 'OpenAI', name: specialistModel.name, version: specialistModel.version }
  }
  dependsOn: [coordinatorDeployment] // deployments on one account must be serialised
}

resource foundryRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: foundry
  name: guid(foundry.id, identity.id, roleAzureAIUser)
  properties: {
    principalId: identity.properties.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roleAzureAIUser)
  }
}

// ---------- Cosmos DB (NoSQL) ----------
resource cosmos 'Microsoft.DocumentDB/databaseAccounts@2024-11-15' = {
  name: 'cosmos-claims-${env}-${suffix}'
  location: location
  tags: tags
  kind: 'GlobalDocumentDB'
  properties: {
    databaseAccountOfferType: 'Standard'
    disableLocalAuth: true
    capabilities: [{ name: 'EnableServerless' }]
    consistencyPolicy: { defaultConsistencyLevel: 'Session' }
    locations: [{ locationName: location, failoverPriority: 0 }]
  }
}

resource cosmosDb 'Microsoft.DocumentDB/databaseAccounts/sqlDatabases@2024-11-15' = {
  parent: cosmos
  name: 'claims'
  properties: { resource: { id: 'claims' } }
}

resource claimsContainer 'Microsoft.DocumentDB/databaseAccounts/sqlDatabases/containers@2024-11-15' = {
  parent: cosmosDb
  name: 'claims'
  properties: {
    resource: { id: 'claims', partitionKey: { paths: ['/claim_id'], kind: 'Hash' } }
  }
}

resource checkpointsContainer 'Microsoft.DocumentDB/databaseAccounts/sqlDatabases/containers@2024-11-15' = {
  parent: cosmosDb
  name: 'checkpoints'
  properties: {
    resource: {
      id: 'checkpoints'
      partitionKey: { paths: ['/workflow_name'], kind: 'Hash' } // required by agent_framework_azure_cosmos
      defaultTtl: 604800 // checkpoints are only useful while a claim is in flight: 7 days
    }
  }
}

resource cosmosRole 'Microsoft.DocumentDB/databaseAccounts/sqlRoleAssignments@2024-11-15' = {
  parent: cosmos
  name: guid(cosmos.id, identity.id, roleCosmosDataContributor)
  properties: {
    principalId: identity.properties.principalId
    roleDefinitionId: '${cosmos.id}/sqlRoleDefinitions/${roleCosmosDataContributor}'
    scope: cosmos.id
  }
}

// ---------- Container registry + Container Apps ----------
resource acr 'Microsoft.ContainerRegistry/registries@2023-07-01' = {
  name: 'acrclaims${env}${suffix}'
  location: location
  tags: tags
  sku: { name: 'Basic' }
  properties: { adminUserEnabled: false }
}

resource acrRole 'Microsoft.Authorization/roleAssignments@2022-04-01' = {
  scope: acr
  name: guid(acr.id, identity.id, roleAcrPull)
  properties: {
    principalId: identity.properties.principalId
    principalType: 'ServicePrincipal'
    roleDefinitionId: subscriptionResourceId('Microsoft.Authorization/roleDefinitions', roleAcrPull)
  }
}

resource acaEnv 'Microsoft.App/managedEnvironments@2024-03-01' = {
  name: 'cae-claims-${env}'
  location: location
  tags: tags
  properties: {
    appLogsConfiguration: {
      destination: 'log-analytics'
      logAnalyticsConfiguration: {
        customerId: logs.properties.customerId
        sharedKey: logs.listKeys().primarySharedKey
      }
    }
  }
}

resource app 'Microsoft.App/containerApps@2024-03-01' = {
  name: 'ca-claims-triage-${env}'
  location: location
  tags: tags
  identity: { type: 'UserAssigned', userAssignedIdentities: { '${identity.id}': {} } }
  properties: {
    managedEnvironmentId: acaEnv.id
    configuration: {
      ingress: { external: true, targetPort: 8000, transport: 'auto' }
      registries: [{ server: acr.properties.loginServer, identity: identity.id }]
    }
    template: {
      containers: [
        {
          name: 'claims-triage'
          image: image
          resources: { cpu: json('1.0'), memory: '2Gi' }
          env: [
            { name: 'AZURE_CLIENT_ID', value: identity.properties.clientId } // DefaultAzureCredential picks the UAMI
            { name: 'FOUNDRY_PROJECT_ENDPOINT', value: foundryProjectEndpoint }
            { name: 'COORDINATOR_DEPLOYMENT', value: coordinatorDeployment.name }
            { name: 'SPECIALIST_DEPLOYMENT', value: specialistDeployment.name }
            { name: 'COSMOS_ENDPOINT', value: cosmos.properties.documentEndpoint }
            { name: 'APPLICATIONINSIGHTS_CONNECTION_STRING', value: appInsights.properties.ConnectionString }
            { name: 'FRAUD_API_URL', value: fraudApiUrl }
            { name: 'ESTIMATION_API_URL', value: estimationApiUrl }
            { name: 'POLICY_API_URL', value: policyApiUrl }
          ]
          probes: [
            { type: 'Liveness', httpGet: { path: '/healthz', port: 8000 } }
            { type: 'Readiness', httpGet: { path: '/healthz', port: 8000 } }
          ]
        }
      ]
      scale: {
        minReplicas: 1
        maxReplicas: 10
        rules: [{ name: 'http', http: { metadata: { concurrentRequests: '10' } } }]
      }
    }
  }
  dependsOn: [acrRole, foundryRole, cosmosRole]
}

output appUrl string = 'https://${app.properties.configuration.ingress.fqdn}'
output acrName string = acr.name
output containerAppName string = app.name
output foundryProjectEndpoint string = foundryProjectEndpoint
output cosmosEndpoint string = cosmos.properties.documentEndpoint
output foundryProjectName string = foundryProject.name
