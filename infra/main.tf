resource "google_project_service" "api" {
  for_each = toset([
    "artifactregistry", "run", "bigquery", "cloudbuild", "storage",
    "cloudscheduler", "firestore", "iam", "logging", "iamcredentials"
  ])
  project            = var.project_id
  service            = "${each.key}.googleapis.com"
  disable_on_destroy = false
}

locals {
  clock = var.test_clock ? "*/2 * * * *" : "0 */8 * * *"
  files = sort(tolist(setunion(
    fileset("..", "labels/*.txt"), fileset("..", "templates/*.html"),
    fileset("..", "static/*"), fileset("..", "sql/*.sql"),
    toset(["Dockerfile", "requirements.txt", "web.py", "reading.py", "catalog.py", "gcp.py"])
  )))
  version = substr(sha256(join("", [for f in local.files : "${f}:${filesha256("../${f}")}"])), 0, 14)
  image   = "${var.region}-docker.pkg.dev/${var.project_id}/plinth/gallery:${local.version}"
}

resource "google_service_account" "identity" {
  for_each   = toset(["web", "worker", "build", "timer"])
  account_id = "plinth-${each.key}"
  depends_on = [google_project_service.api]
}

resource "google_project_iam_member" "access" {
  for_each = {
    web_job      = ["web", "roles/bigquery.jobUser"]
    worker_job   = ["worker", "roles/bigquery.jobUser"]
    worker_cache = ["worker", "roles/datastore.user"]
    build_logs   = ["build", "roles/logging.logWriter"]
  }
  project = var.project_id
  member  = "serviceAccount:${google_service_account.identity[each.value[0]].email}"
  role    = each.value[1]
}

module "data" {
  source     = "./data"
  region     = var.region
  web        = google_service_account.identity["web"].email
  worker     = google_service_account.identity["worker"].email
  depends_on = [google_project_service.api]
}

module "worker" {
  source     = "./service"
  project    = var.project_id
  region     = var.region
  image      = local.image
  role       = "worker"
  identity   = google_service_account.identity["worker"].email
  clock      = local.clock
  build_id   = local.version
  depends_on = [terraform_data.image, module.data, google_project_iam_member.access]
}

resource "google_cloud_run_v2_service_iam_member" "dispatch" {
  for_each = toset(["web", "timer"])
  name     = module.worker.name
  location = var.region
  role     = "roles/run.invoker"
  member   = "serviceAccount:${google_service_account.identity[each.key].email}"
}

module "web" {
  source     = "./service"
  project    = var.project_id
  region     = var.region
  image      = local.image
  role       = "web"
  identity   = google_service_account.identity["web"].email
  clock      = local.clock
  build_id   = local.version
  endpoint   = module.worker.url
  depends_on = [google_cloud_run_v2_service_iam_member.dispatch]
}

resource "google_cloud_scheduler_job" "publish" {
  name             = "plinth-edition"
  region           = var.region
  schedule         = local.clock
  time_zone        = "Etc/UTC"
  attempt_deadline = "180s"
  retry_config {
    retry_count          = 1
    min_backoff_duration = "45s"
  }
  http_target {
    uri         = "${module.worker.url}/publish/scheduled"
    http_method = "POST"
    oidc_token {
      service_account_email = google_service_account.identity["timer"].email
      audience              = module.worker.url
    }
  }
  depends_on = [google_cloud_run_v2_service_iam_member.dispatch]
}

output "site" { value = module.web.url }
output "schedule" { value = google_cloud_scheduler_job.publish.schedule }
output "revision" { value = local.version }
