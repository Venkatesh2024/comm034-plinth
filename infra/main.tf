# Adapted from Azure Samples Flex Consumption, see NOTICE.md.
data "azurerm_client_config" "current" {}
locals {
  suffix = substr(sha256(join("/", [
    data.azurerm_client_config.current.subscription_id, var.group_name
  ])), 0, 10)
  name     = "plinth-${local.suffix}"
  schedule = var.test_clock ? "0 */2 * * * *" : "0 0 */8 * * *"
  files = sort(tolist(setunion(
    fileset("..", "labels/*.txt"), fileset("..", "static/*"),
    fileset("..", "templates/*.html"), fileset("..", "sql/*.sql"),
    toset(["function_app.py", "catalog.py", "reading.py", "web.py",
    "host.json", "requirements.txt", "gallery_store.py"])
  )))
  revision = substr(sha256(join("", [
    for f in local.files : "${f}:${filesha256("../${f}")}"
  ])), 0, 12)
}
resource "azurerm_resource_group" "rg" {
  name     = var.group_name
  location = var.location
  tags     = { workload = "plinth" }
}
module "data" {
  source = "./data"
  group  = azurerm_resource_group.rg.name
  region = var.location
  suffix = local.suffix
}
module "service" {
  source     = "./service"
  parent     = azurerm_resource_group.rg.id
  name       = local.name
  region     = var.location
  account    = module.data.account
  identity   = module.data.identity
  client     = module.data.client
  clock      = local.schedule
  revision   = local.revision
  depends_on = [module.data]
}
resource "terraform_data" "release" {
  triggers_replace = [module.service.id, local.revision, filesha256("publish.py")]
  provisioner "local-exec" {
    command = "python publish.py"
    environment = {
      SOURCE_FILES = jsonencode(local.files)
      TARGET_SUB   = data.azurerm_client_config.current.subscription_id
      TARGET_RG    = azurerm_resource_group.rg.name
      TARGET_NAME  = local.name
    }
  }
}
output "site" { value = "https://${module.service.host}" }
output "clock" { value = local.schedule }
output "revision" { value = local.revision }
