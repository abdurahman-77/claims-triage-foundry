using './main.bicep'

param env = 'prod'
param location = 'uksouth'
param foundryName = 'fdy-claims-prod-uks'

// Point these at your fraud, estimation and policy systems.
param fraudApiUrl = 'https://fraud.internal.example.com'
param estimationApiUrl = 'https://estimation.internal.example.com'
param policyApiUrl = 'https://policy.internal.example.com'
