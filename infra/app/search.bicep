param name string
param location string = resourceGroup().location
param tags object = {}

@allowed([
  'free'
  'basic'
  'standard'
  'standard2'
  'standard3'
])
param sku string = 'basic'

@description('The number of replicas in the search service.')
@minValue(1)
@maxValue(12)
param replicaCount int = 1

@description('The number of partitions in the search service.')
@allowed([1, 2, 3, 4, 6, 12])
param partitionCount int = 1

@description('Enable semantic search capability.')
@allowed(['disabled', 'free', 'standard'])
param semanticSearch string = 'free'

resource search 'Microsoft.Search/searchServices@2024-06-01-preview' = {
  name: name
  location: location
  tags: tags
  identity: {
    type: 'SystemAssigned'
  }
  sku: {
    name: sku
  }
  properties: {
    replicaCount: replicaCount
    partitionCount: partitionCount
    hostingMode: 'default'
    publicNetworkAccess: 'Enabled'
    semanticSearch: semanticSearch
    authOptions: {
      aadOrApiKey: {
        aadAuthFailureMode: 'http401WithBearerChallenge'
      }
    }
  }
}

output id string = search.id
output name string = search.name
output endpoint string = 'https://${search.name}.search.windows.net'
output principalId string = search.identity.principalId
#disable-next-line outputs-should-not-contain-secrets
output apiKey string = search.listAdminKeys().primaryKey
