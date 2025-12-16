param location string = resourceGroup().location
param tags object = {}
param accountName string
param projectName string
param projectDescription string = 'AI Agents Project'
param projectDisplayName string

// Model deployment parameters
param modelName string = 'gpt-4o-mini'
param modelFormat string = 'OpenAI'
param modelVersion string = '2024-07-18'
param modelSkuName string = 'GlobalStandard'
param modelCapacity int = 100

// Embedding model deployment parameters
param embeddingModelName string = 'text-embedding-ada-002'
param embeddingModelFormat string = 'OpenAI'
param embeddingModelVersion string = '2'
param embeddingModelSkuName string = 'Standard'
param embeddingModelCapacity int = 120



// Deploy AI Services Account (AI Foundry Hub)
#disable-next-line BCP081
resource account 'Microsoft.CognitiveServices/accounts@2025-09-01' = {
  name: accountName
  location: location
  tags: tags
  sku: {
    name: 'S0'
  }
  kind: 'AIServices'
  identity: {
    type: 'SystemAssigned'
  }
  properties: {
    allowProjectManagement: true
    customSubDomainName: toLower(accountName)
    networkAcls: {
      defaultAction: 'Allow'
      virtualNetworkRules: []
      ipRules: []
    }
    publicNetworkAccess: 'Enabled'
    disableLocalAuth: false  // Enable API key authentication for inference
  }
}

// Deploy Project under AI Services Account
#disable-next-line BCP081
resource project 'Microsoft.CognitiveServices/accounts/projects@2025-09-01' = {
  parent: account
  name: projectName
  location: location
  identity: {
    type: 'SystemAssigned'
  }
  properties: {
    description: projectDescription
    displayName: projectDisplayName
  }
}


// Deploy primary model (gpt-5-mini by default)
#disable-next-line BCP081
resource modelDeployment 'Microsoft.CognitiveServices/accounts/deployments@2025-09-01' = {
  parent: account
  name: modelName
  sku: {
    capacity: modelCapacity
    name: modelSkuName
  }
  properties: {
    model: {
      name: modelName
      format: modelFormat
      version: modelVersion
    }
  }
}

// Deploy embedding model for vector search
#disable-next-line BCP081
resource embeddingModelDeployment 'Microsoft.CognitiveServices/accounts/deployments@2025-09-01' = {
  parent: account
  name: embeddingModelName
  sku: {
    capacity: embeddingModelCapacity
    name: embeddingModelSkuName
  }
  properties: {
    model: {
      name: embeddingModelName
      format: embeddingModelFormat
      version: embeddingModelVersion
    }
  }
  dependsOn: [
    modelDeployment
  ]
}

output accountName string = account.name
output projectName string = project.name
output accountEndpoint string = account.properties.endpoint
output accountId string = account.id
output projectId string = project.id
output modelDeploymentName string = modelDeployment.name
output embeddingModelDeploymentName string = embeddingModelDeployment.name
