targetScope = 'resourceGroup'

param appPrefix string = 'actionloop'
param location string = 'canadacentral'
param containerEnvironmentName string
param registryLoginServer string
param imageTag string
param webFqdn string
param acaSubnetCidr string
param runtimeVaultUri string
param runtimeIdentityId string

resource containerEnvironment 'Microsoft.App/managedEnvironments@2026-07-01' existing = {
  name: containerEnvironmentName
}

var identityMap = {
  '${runtimeIdentityId}': {}
}
var apiImage = '${registryLoginServer}/actionloop-api:${imageTag}'
var webImage = '${registryLoginServer}/actionloop-web:${imageTag}'
var runtimeSecrets = [
  {
    name: 'database-url'
    keyVaultUrl: '${runtimeVaultUri}secrets/database-url'
    identity: runtimeIdentityId
  }
  {
    name: 'jwt-secret'
    keyVaultUrl: '${runtimeVaultUri}secrets/jwt-secret'
    identity: runtimeIdentityId
  }
  {
    name: 'redis-url'
    keyVaultUrl: '${runtimeVaultUri}secrets/redis-url'
    identity: runtimeIdentityId
  }
  {
    name: 'source-simulator-token'
    keyVaultUrl: '${runtimeVaultUri}secrets/source-simulator-token'
    identity: runtimeIdentityId
  }
]
var commonEnvironment = [
  {
    name: 'ENVIRONMENT'
    value: 'staging'
  }
  {
    name: 'DATA_MODE'
    value: 'synthetic'
  }
  {
    name: 'ACTIONLOOP_DATA_DIR'
    value: '/app/.local'
  }
  {
    name: 'DATABASE_URL'
    secretRef: 'database-url'
  }
  {
    name: 'REDIS_URL'
    secretRef: 'redis-url'
  }
  {
    name: 'JWT_SECRET_KEY'
    secretRef: 'jwt-secret'
  }
  {
    name: 'ALLOWED_ORIGINS'
    value: 'https://${webFqdn}'
  }
  {
    name: 'COOKIE_SECURE'
    value: 'true'
  }
  {
    name: 'ENABLE_LIVE_AI'
    value: 'false'
  }
  {
    name: 'OPENAI_API_KEY'
    value: ''
  }
  {
    name: 'OPENAI_MODEL'
    value: ''
  }
  {
    name: 'AI_INPUT_USD_PER_MILLION'
    value: '0'
  }
  {
    name: 'AI_OUTPUT_USD_PER_MILLION'
    value: '0'
  }
  {
    name: 'AI_DAILY_REQUESTS'
    value: '1000'
  }
  {
    name: 'AI_DAILY_USD'
    value: '25'
  }
  {
    name: 'AI_MAX_OUTPUT_TOKENS'
    value: '3000'
  }
  {
    name: 'AI_TIMEOUT_SECONDS'
    value: '60'
  }
  {
    name: 'AGENT_REQUESTS_PER_MINUTE'
    value: '60'
  }
  {
    name: 'MIN_CELL_SIZE'
    value: '10'
  }
  {
    name: 'EMBEDDING_PROVIDER'
    value: 'hash'
  }
  {
    name: 'RETRIEVAL_VECTOR_BACKEND'
    value: 'auto'
  }
]
var dataVolume = [
  {
    name: 'appdata'
    storageType: 'AzureFile'
    storageName: 'appdata'
  }
]
var dataMount = [
  {
    volumeName: 'appdata'
    mountPath: '/app/.local'
  }
]

resource sourceSimulator 'Microsoft.App/containerApps@2024-03-01' = {
  name: 'source-simulator'
  location: location
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: identityMap
  }
  properties: {
    managedEnvironmentId: containerEnvironment.id
    configuration: {
      activeRevisionsMode: 'Single'
      registries: [
        {
          server: registryLoginServer
          identity: runtimeIdentityId
        }
      ]
      secrets: runtimeSecrets
      ingress: {
        external: false
        targetPort: 8090
        transport: 'auto'
        allowInsecure: false
      }
    }
    template: {
      revisionSuffix: imageTag
      containers: [
        {
          name: 'simulator'
          image: apiImage
          command: [
            'python'
            '/app/scripts/source_simulator.py'
            '--host'
            '0.0.0.0'
          ]
          env: [
            {
              name: 'ENVIRONMENT'
              value: 'staging'
            }
            {
              name: 'DATA_MODE'
              value: 'synthetic'
            }
            {
              name: 'SOURCE_SIMULATOR_TOKEN'
              secretRef: 'source-simulator-token'
            }
          ]
          resources: {
            cpu: json('0.25')
            memory: '0.5Gi'
          }
          probes: [
            {
              type: 'Readiness'
              httpGet: {
                path: '/health'
                port: 8090
                scheme: 'HTTP'
              }
              periodSeconds: 10
              timeoutSeconds: 3
            }
          ]
        }
      ]
      scale: {
        minReplicas: 1
        maxReplicas: 1
      }
    }
  }
}

resource api 'Microsoft.App/containerApps@2024-03-01' = {
  name: '${appPrefix}-api'
  location: location
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: identityMap
  }
  properties: {
    managedEnvironmentId: containerEnvironment.id
    configuration: {
      activeRevisionsMode: 'Single'
      registries: [
        {
          server: registryLoginServer
          identity: runtimeIdentityId
        }
      ]
      secrets: runtimeSecrets
      ingress: {
        external: false
        targetPort: 8000
        transport: 'auto'
        allowInsecure: false
      }
    }
    template: {
      revisionSuffix: imageTag
      containers: [
        {
          name: 'api'
          image: apiImage
          env: concat(commonEnvironment, [
            {
              name: 'SOURCE_SIMULATOR_URL'
              value: 'http://source-simulator'
            }
            {
              name: 'SOURCE_SIMULATOR_TOKEN'
              secretRef: 'source-simulator-token'
            }
            {
              name: 'FORWARDED_ALLOW_IPS'
              value: acaSubnetCidr
            }
          ])
          resources: {
            cpu: json('0.5')
            memory: '1Gi'
          }
          volumeMounts: dataMount
          probes: [
            {
              type: 'Readiness'
              httpGet: {
                path: '/api/health'
                port: 8000
                scheme: 'HTTP'
              }
              initialDelaySeconds: 10
              periodSeconds: 10
              timeoutSeconds: 4
            }
          ]
        }
      ]
      scale: {
        minReplicas: 1
        maxReplicas: 3
      }
      volumes: dataVolume
    }
  }
  dependsOn: [
    sourceSimulator
  ]
}

resource worker 'Microsoft.App/containerApps@2024-03-01' = {
  name: '${appPrefix}-worker'
  location: location
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: identityMap
  }
  properties: {
    managedEnvironmentId: containerEnvironment.id
    configuration: {
      activeRevisionsMode: 'Single'
      registries: [
        {
          server: registryLoginServer
          identity: runtimeIdentityId
        }
      ]
      secrets: runtimeSecrets
    }
    template: {
      revisionSuffix: imageTag
      containers: [
        {
          name: 'worker'
          image: apiImage
          command: [
            'celery'
            '-A'
            'app.jobs:celery_app'
            'worker'
            '--loglevel=INFO'
            '--concurrency=2'
          ]
          env: commonEnvironment
          resources: {
            cpu: json('0.5')
            memory: '1Gi'
          }
          volumeMounts: dataMount
        }
      ]
      scale: {
        minReplicas: 1
        maxReplicas: 3
      }
      volumes: dataVolume
    }
  }
  dependsOn: [
    api
  ]
}

resource scheduler 'Microsoft.App/containerApps@2024-03-01' = {
  name: '${appPrefix}-scheduler'
  location: location
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: identityMap
  }
  properties: {
    managedEnvironmentId: containerEnvironment.id
    configuration: {
      activeRevisionsMode: 'Single'
      registries: [
        {
          server: registryLoginServer
          identity: runtimeIdentityId
        }
      ]
      secrets: runtimeSecrets
    }
    template: {
      revisionSuffix: imageTag
      containers: [
        {
          name: 'scheduler'
          image: apiImage
          command: [
            'celery'
            '-A'
            'app.jobs:celery_app'
            'beat'
            '--loglevel=INFO'
            '--schedule=/app/.local/celerybeat-schedule'
          ]
          env: commonEnvironment
          resources: {
            cpu: json('0.25')
            memory: '0.5Gi'
          }
          volumeMounts: dataMount
        }
      ]
      scale: {
        minReplicas: 1
        maxReplicas: 1
      }
      volumes: dataVolume
    }
  }
  dependsOn: [
    api
  ]
}

resource web 'Microsoft.App/containerApps@2024-03-01' = {
  name: '${appPrefix}-web'
  location: location
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: identityMap
  }
  properties: {
    managedEnvironmentId: containerEnvironment.id
    configuration: {
      activeRevisionsMode: 'Single'
      registries: [
        {
          server: registryLoginServer
          identity: runtimeIdentityId
        }
      ]
      ingress: {
        external: true
        targetPort: 8080
        transport: 'auto'
        allowInsecure: false
      }
    }
    template: {
      revisionSuffix: imageTag
      containers: [
        {
          name: 'web'
          image: webImage
          resources: {
            cpu: json('0.25')
            memory: '0.5Gi'
          }
          probes: [
            {
              type: 'Readiness'
              httpGet: {
                path: '/api/health'
                port: 8080
                scheme: 'HTTP'
              }
              periodSeconds: 10
              timeoutSeconds: 5
            }
          ]
        }
      ]
      scale: {
        minReplicas: 1
        maxReplicas: 3
      }
    }
  }
  dependsOn: [
    api
  ]
}

output webFqdn string = web.properties.configuration.ingress.fqdn
