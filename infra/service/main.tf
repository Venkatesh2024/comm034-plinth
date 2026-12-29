variable "region" { type = string }
variable "project" { type = string }
variable "image" { type = string }
variable "identity" { type = string }
variable "role" { type = string }
variable "build_id" { type = string }
variable "clock" { type = string }
variable "endpoint" {
  type    = string
  default = ""
}

resource "google_cloud_run_v2_service" "app" {
  name                 = "plinth-${var.role}"
  location             = var.region
  deletion_protection  = false
  invoker_iam_disabled = var.role == "web"
  template {
    service_account                  = var.identity
    timeout                          = "180s"
    max_instance_request_concurrency = var.role == "web" ? 3 : 2
    scaling {
      min_instance_count = 0
      max_instance_count = var.role == "web" ? 2 : 4
    }
    containers {
      image = var.image
      resources {
        limits   = { cpu = "1", memory = "512Mi" }
        cpu_idle = true
      }
      dynamic "env" {
        for_each = {
          PLINTH_ROLE    = var.role
          PLINTH_WORKER  = var.endpoint
          PLINTH_VERSION = var.build_id
          PLINTH_PROJECT = var.project
          PLINTH_REGION  = var.region
          PLINTH_CLOCK   = var.clock
        }
        content {
          name  = env.key
          value = env.value
        }
      }
    }
  }
}
output "url" { value = google_cloud_run_v2_service.app.uri }
output "name" { value = google_cloud_run_v2_service.app.name }
