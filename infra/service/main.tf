terraform {
  required_providers {
    azapi = { source = "Azure/azapi" }
  }
}
variable "parent" { type = string }
variable "name" { type = string }
variable "region" { type = string }
variable "account" { type = string }
variable "client" { type = string }
variable "identity" { type = string }
variable "revision" { type = string }
variable "clock" { type = string }

resource "azapi_resource" "serverFarm" {
  type      = "Microsoft.Web/serverfarms@2024-04-01"
  parent_id = var.parent
  location  = var.region
  name      = var.name
  body = {
    kind       = "functionapp"
    sku        = { tier = "FlexConsumption", name = "FC1" }
    properties = { reserved = true, zoneRedundant = false }
  }
}
locals {
  settings = {
    AzureWebJobsStorage__accountName = var.account
    AzureWebJobsStorage__credential  = "managedidentity"
    AzureWebJobsStorage__clientId    = var.client
    PLINTH_CLIENT                    = var.client
    PLINTH_ACCOUNT                   = var.account
    PLINTH_CLOCK                     = var.clock
    PLINTH_VERSION                   = var.revision
    PYTHON_ENABLE_INIT_INDEXING      = "1"
  }
}
resource "azapi_resource" "functionApps" {
  type      = "Microsoft.Web/sites@2024-04-01"
  parent_id = var.parent
  name      = var.name
  location  = var.region
  identity {
    type         = "UserAssigned"
    identity_ids = [var.identity]
  }
  body = {
    kind = "functionapp,linux"
    properties = {
      serverFarmId = azapi_resource.serverFarm.id
      httpsOnly    = true
      functionAppConfig = {
        deployment = {
          storage = {
            type  = "blobContainer"
            value = "https://${var.account}.blob.core.windows.net/deploymentpackage"
            authentication = {
              type                           = "UserAssignedIdentity"
              userAssignedIdentityResourceId = var.identity
            }
          }
        }
        scaleAndConcurrency = {
          maximumInstanceCount = 40
          instanceMemoryMB     = 512
          triggers             = { http = { perInstanceConcurrency = 3 } }
        }
        runtime = { name = "python", version = "3.14" }
      }
      siteConfig = {
        ftpsState     = "Disabled"
        minTlsVersion = "1.2"
        appSettings   = [for k, v in local.settings : { name = k, value = v }]
      }
    }
  }
  response_export_values = ["properties.defaultHostName"]
}
output "id" { value = azapi_resource.functionApps.id }
output "host" { value = azapi_resource.functionApps.output.properties.defaultHostName }
