resource "google_storage_bucket" "source" {
  name                        = "${var.project_id}-plinth-builds"
  location                    = upper(var.region)
  uniform_bucket_level_access = true
  public_access_prevention    = "enforced"
  force_destroy               = true
  lifecycle_rule {
    condition { age = 2 }
    action { type = "Delete" }
  }
  depends_on = [google_project_service.api]
}
resource "google_artifact_registry_repository" "images" {
  location      = var.region
  repository_id = "plinth"
  format        = "DOCKER"
  depends_on    = [google_project_service.api]
}
resource "google_storage_bucket_iam_member" "source" {
  bucket = google_storage_bucket.source.name
  role   = "roles/storage.objectViewer"
  member = "serviceAccount:${google_service_account.identity["build"].email}"
}
resource "google_artifact_registry_repository_iam_member" "writer" {
  location   = var.region
  repository = google_artifact_registry_repository.images.name
  role       = "roles/artifactregistry.writer"
  member     = "serviceAccount:${google_service_account.identity["build"].email}"
}
resource "terraform_data" "image" {
  triggers_replace = [local.image, filesha256("build.py")]
  depends_on = [google_storage_bucket_iam_member.source,
  google_artifact_registry_repository_iam_member.writer, google_project_iam_member.access]
  provisioner "local-exec" {
    command = "python build.py"
    environment = {
      GOOGLE_TARGET = var.project_id
      IMAGE_NAME    = local.image
      BUILD_REGION  = var.region
      BUILD_SA      = google_service_account.identity["build"].name
      SOURCE_BUCKET = google_storage_bucket.source.name
      BUNDLE_FILES  = jsonencode(local.files)
    }
  }
}
