targetScope = 'subscription'

@minLength(1)
@maxLength(64)
@description('Name of the the environment which is used to generate a short unique hash used in all resources.')
param environmentName string

@minLength(1)
@description('Primary location for all resources')
@allowed([
  'australiaeast'
  'brazilsouth'
  'canadaeast'
  'eastus'
  'eastus2'
  'francecentral'
  'germanywestcentral'
  'italynorth'
  'japaneast'
  'koreacentral'
  'norwayeast'
  'polandcentral'
  'southafricanorth'
  'southcentralus'
  'southeastasia'
  'southindia'
  'swedencentral'
  'switzerlandnorth'
  'uaenorth'
  'uksouth'
  'westeurope'
  'westus'
  'westus2'
  'westus3'
])
@metadata({
  azd: {
    type: 'location'
    default: 'swedencentral'
  }
})
param location string

// Infrastructure resource parameters
param containerRegistryName string = ''
param appUserAssignedIdentityName string = ''
param applicationInsightsName string = ''
param logAnalyticsName string = ''
param resourceGroupName string = ''
param searchServiceName string = ''

// Principal ID of the user running azd up (for development access)
param principalId string = ''

// AI Foundry parameters
@description('The name of the Microsoft Foundry resource.')
@maxLength(9)
param aiFoundryName string = 'foundry1'

@description('Name for your foundry project resource.')
param projectName string = 'afproject1'

@description('The description of your project.')
param projectDescription string = 'Evaluations and monitoring'

@description('The display name of your project.')
param projectDisplayName string = 'Evaluations and monitoring project'


// Model deployment parameters
@description('The name of the primary OpenAI model to deploy (AZURE_AI_MODEL_DEPLOYMENT_NAME)')
param modelName string = 'gpt-5-mini'

@description('The model format')
param modelFormat string = 'OpenAI'

@description('The version of the primary model. Example: 2025-08-07')
param modelVersion string = '2025-08-07'

@description('The SKU name for the model deployment')
param modelSkuName string = 'GlobalStandard'

@description('The capacity of the model deployment in TPM')
param modelCapacity int = 400

// Embedding model deployment parameters
@description('The name of the embedding model to deploy')
param embeddingModelName string = 'text-embedding-ada-002'

@description('The version of the embedding model')
param embeddingModelVersion string = '2'

@description('The SKU name for the embedding model deployment')
param embeddingModelSkuName string = 'Standard'

@description('The capacity of the embedding model deployment in TPM')
param embeddingModelCapacity int = 120

// --- Load abbreviations and generate unique names ---
var abbrs = loadJsonContent('./abbreviations.json')
var resourceToken = toLower(uniqueString(subscription().id, environmentName, location))
var tags = { 'azd-env-name': environmentName }

// Organize resources in a resource group
resource rg 'Microsoft.Resources/resourceGroups@2021-04-01' = {
  name: !empty(resourceGroupName) ? resourceGroupName : '${abbrs.resourcesResourceGroups}${environmentName}'
  location: location
  tags: tags
}

// =================================================================
// STEP 1: DEPLOY Microsoft Foundry (SIMPLIFIED)
// Deploys AI Services account, project, and model
// =================================================================

// Deploy simplified AI Foundry with models
module aiFoundry './app/ai-foundry.bicep' = {
  name: 'ai-foundry'
  scope: rg
  params: {
    accountName: '${aiFoundryName}${resourceToken}'
    projectName: '${projectName}${resourceToken}'
    projectDescription: !empty(projectDescription) ? projectDescription : 'Evaluations and monitoring'
    projectDisplayName: !empty(projectDisplayName) ? projectDisplayName : 'Evaluations and monitoring project'
    modelName: modelName
    modelVersion: modelVersion
    modelFormat: modelFormat
    modelSkuName: modelSkuName
    modelCapacity: modelCapacity
    embeddingModelName: embeddingModelName
    embeddingModelVersion: embeddingModelVersion
    embeddingModelSkuName: embeddingModelSkuName
    embeddingModelCapacity: embeddingModelCapacity
    location: location
    tags: tags
  }
}

// =================================================================
// STEP 2: DEPLOY YOUR EXISTING APPLICATION INFRASTRUCTURE
// This section is mostly the same, but we will update it to use
// the new AI platform outputs.
// =================================================================

// User assigned managed identity for the app
module appUserAssignedIdentity 'br/public:avm/res/managed-identity/user-assigned-identity:0.4.1' = {
  name: 'appUserAssignedIdentity'
  scope: rg
  params: {
    location: location
    tags: tags
    name: !empty(appUserAssignedIdentityName) ? appUserAssignedIdentityName : '${abbrs.managedIdentityUserAssignedIdentities}app-${resourceToken}'
  }
}

// Monitor application with Azure Monitor
module monitoring 'app/monitoring.bicep' = {
  name: 'monitoring'
  scope: rg
  params: {
    location: location
    tags: tags
    logAnalyticsName: !empty(logAnalyticsName) ? logAnalyticsName : '${abbrs.operationalInsightsWorkspaces}${resourceToken}'
    applicationInsightsName: !empty(applicationInsightsName) ? applicationInsightsName : '${abbrs.insightsComponents}${resourceToken}'
  }
}

// Container Registry for storing Docker images
module containerRegistry './app/container-registry.bicep' = {
  name: 'acr-${resourceToken}'
  scope: rg
  params: {
    name: !empty(containerRegistryName) ? containerRegistryName : '${abbrs.containerRegistryRegistries}${resourceToken}'
    location: location
    tags: tags
    sku: 'Basic'
    adminUserEnabled: false
  }
}

// Grant Container Registry pull permissions to the app identity
var AcrPullRole = '7f951dda-4ed3-4680-a7ca-43fe172d538d'
module acrRoleAssignment 'app/rbac/acr-access.bicep' = {
  name: 'acr-rbac-${resourceToken}'
  scope: rg
  params: {
    containerRegistryName: containerRegistry.outputs.name
    roleDefinitionID: AcrPullRole
    principalID: appUserAssignedIdentity.outputs.principalId
  }
}

// Grant Azure AI User role to the logged-in user (for development)
var AzureAIUserRole = '53ca6127-db72-4b80-b1b0-d745d6d5456d'
module aiFoundryRoleAssignmentUser 'app/rbac/ai-foundry-access.bicep' = if (!empty(principalId)) {
  name: 'ai-foundry-user-rbac-${resourceToken}'
  scope: rg
  params: {
    aiAccountName: aiFoundry.outputs.accountName
    roleDefinitionID: AzureAIUserRole
    principalID: principalId
    principalType: 'User'
  }
}

// =================================================================
// STEP 3: DEPLOY AZURE AI SEARCH WITH INTEGRATED VECTORIZATION
// =================================================================

// Deploy Azure AI Search service with system-assigned managed identity
module searchService './app/search.bicep' = {
  name: 'search-${resourceToken}'
  scope: rg
  params: {
    name: !empty(searchServiceName) ? searchServiceName : '${abbrs.searchSearchServices}${resourceToken}'
    location: location
    tags: tags
    sku: 'basic'
    semanticSearch: 'free'
  }
}

// Grant Cognitive Services OpenAI User role to Search service for integrated vectorization
// This allows the Search service's managed identity to call the embedding model
var CognitiveServicesOpenAIUserRole = '5e0bd9bd-7b93-4f28-af87-19fc36ad61bd'
module searchToAIFoundryRoleAssignment 'app/rbac/ai-foundry-access.bicep' = {
  name: 'search-ai-foundry-rbac-${resourceToken}'
  scope: rg
  params: {
    aiAccountName: aiFoundry.outputs.accountName
    roleDefinitionID: CognitiveServicesOpenAIUserRole
    principalID: searchService.outputs.principalId
    principalType: 'ServicePrincipal'
  }
}

// Grant Search Index Data Contributor to the logged-in user (for development)
var SearchIndexDataContributorRole = '8ebe5a00-799e-43f5-93ac-243d3dce84a7'
module searchRoleAssignmentUser 'app/rbac/search-access.bicep' = if (!empty(principalId)) {
  name: 'search-user-rbac-${resourceToken}'
  scope: rg
  params: {
    searchServiceName: searchService.outputs.name
    roleDefinitionID: SearchIndexDataContributorRole
    principalID: principalId
    principalType: 'User'
  }
}

// Grant Search Service Contributor to the logged-in user (for development)
var SearchServiceContributorRole = '7ca78c08-252a-4471-8644-bb5ff32d4ba0'
module searchServiceContributorRoleAssignmentUser 'app/rbac/search-access.bicep' = if (!empty(principalId)) {
  name: 'search-service-contributor-rbac-${resourceToken}'
  scope: rg
  params: {
    searchServiceName: searchService.outputs.name
    roleDefinitionID: SearchServiceContributorRole
    principalID: principalId
    principalType: 'User'
  }
}


// ==================================
// Outputs
// ==================================
@description('The name of the AI Foundry account.')
output AZURE_AI_ACCOUNT_NAME string = aiFoundry.outputs.accountName

@description('The name of the AI Project.')
output AZURE_AI_PROJECT_NAME string = aiFoundry.outputs.projectName

@description('The endpoint for the AI Foundry account.')
output AZURE_AI_ENDPOINT string = aiFoundry.outputs.accountEndpoint

@description('The name of the deployed model.')
output AZURE_OPENAI_DEPLOYMENT_NAME string = aiFoundry.outputs.modelDeploymentName

@description('The login server for the Azure Container Registry.')
output AZURE_CONTAINER_REGISTRY_ENDPOINT string = containerRegistry.outputs.loginServer

@description('The full project endpoint URL for Microsoft Foundry.')
output AZURE_AI_PROJECT_ENDPOINT string = '${aiFoundry.outputs.accountEndpoint}api/projects/${aiFoundry.outputs.projectName}'

@description('The name of the model deployment.')
output AZURE_AI_MODEL_DEPLOYMENT_NAME string = aiFoundry.outputs.modelDeploymentName

@description('The connection string for Application Insights.')
output APPLICATIONINSIGHTS_CONNECTION_STRING string = monitoring.outputs.applicationInsightsConnectionString

@description('The Azure OpenAI API version to use.')
output AZURE_OPENAI_API_VERSION string = '2024-12-01-preview'

@description('The name of the Azure AI Search service.')
output AZURE_SEARCH_SERVICE_NAME string = searchService.outputs.name

@description('The endpoint for the Azure AI Search service.')
output AZURE_SEARCH_ENDPOINT string = searchService.outputs.endpoint

@description('The API key for the Azure AI Search service.')
#disable-next-line outputs-should-not-contain-secrets
output AZURE_SEARCH_API_KEY string = searchService.outputs.apiKey

@description('The name of the embedding model deployment.')
output AZURE_EMBEDDING_DEPLOYMENT_NAME string = aiFoundry.outputs.embeddingModelDeploymentName
