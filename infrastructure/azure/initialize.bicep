targetScope = 'resourceGroup'

param jobName string = 'actionloop-initialize'
param location string = 'canadacentral'
param containerEnvironmentName string
param registryLoginServer string
param imageTag string
param webFqdn string
param runtimeIdentityId string
param bootstrapIdentityId string
param bootstrapVaultUri string

resource containerEnvironment 'Microsoft.App/managedEnvironments@2026-07-01' existing = {
  name: containerEnvironmentName
}

var identityMap = {
  '${runtimeIdentityId}': {}
  '${bootstrapIdentityId}': {}
}
var bootstrapSecrets = [
  {
    name: 'database-owner-url'
    keyVaultUrl: '${bootstrapVaultUri}secrets/database-owner-url'
    identity: bootstrapIdentityId
  }
  {
    name: 'jwt-secret'
    keyVaultUrl: '${bootstrapVaultUri}secrets/jwt-secret'
    identity: bootstrapIdentityId
  }
  {
    name: 'redis-url'
    keyVaultUrl: '${bootstrapVaultUri}secrets/redis-url'
    identity: bootstrapIdentityId
  }
  {
    name: 'postgres-app-password'
    keyVaultUrl: '${bootstrapVaultUri}secrets/postgres-app-password'
    identity: bootstrapIdentityId
  }
  {
    name: 'seed-credentials-json'
    keyVaultUrl: '${bootstrapVaultUri}secrets/seed-credentials-json'
    identity: bootstrapIdentityId
  }
]

resource initialize 'Microsoft.App/jobs@2024-03-01' = {
  name: jobName
  location: location
  identity: {
    type: 'UserAssigned'
    userAssignedIdentities: identityMap
  }
  properties: {
    environmentId: containerEnvironment.id
    configuration: {
      triggerType: 'Manual'
      replicaTimeout: 3600
      replicaRetryLimit: 0
      manualTriggerConfig: {
        parallelism: 1
        replicaCompletionCount: 1
      }
      registries: [
        {
          server: registryLoginServer
          identity: runtimeIdentityId
        }
      ]
      secrets: bootstrapSecrets
    }
    template: {
      containers: [
        {
          name: 'initialize'
          image: '${registryLoginServer}/actionloop-api:${imageTag}'
          command: [
            'sh'
            '-c'
          ]
          args: [
            'python -m alembic upgrade head && python -m app.database_permissions && python -m app.bootstrap'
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
              name: 'ACTIONLOOP_DATA_DIR'
              value: '/app/.local'
            }
            {
              name: 'DATABASE_URL'
              secretRef: 'database-owner-url'
            }
            {
              name: 'POSTGRES_APP_PASSWORD'
              secretRef: 'postgres-app-password'
            }
            {
              name: 'SEED_CREDENTIALS_JSON'
              secretRef: 'seed-credentials-json'
            }
            {
              name: 'JWT_SECRET_KEY'
              secretRef: 'jwt-secret'
            }
            {
              name: 'REDIS_URL'
              secretRef: 'redis-url'
            }
            {
              name: 'SEED_SYNTHETIC'
              value: 'true'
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
          ]
          resources: {
            cpu: json('0.5')
            memory: '1Gi'
          }
        }
      ]
    }
  }
}
