variable "region" { type = string }
variable "web" { type = string }
variable "worker" { type = string }

resource "google_firestore_database" "readings" {
  name            = "(default)"
  location_id     = var.region
  type            = "FIRESTORE_NATIVE"
  deletion_policy = "DELETE"
}

resource "google_bigquery_dataset" "gallery" {
  dataset_id = "plinth"
  location   = var.region
}

locals {
  ranked = [
    { name = "term", type = "STRING", mode = "NULLABLE" },
    { name = "hits", type = "INTEGER", mode = "NULLABLE" }
  ]
  fields = {
    digest       = "STRING", original_name = "STRING", received = "TIMESTAMP"
    words        = "INTEGER", sentences = "INTEGER", mean_words = "FLOAT"
    median_words = "FLOAT", sd = "FLOAT", peak = "INTEGER", run_id = "STRING"
  }
}

resource "google_bigquery_table" "labels" {
  dataset_id          = google_bigquery_dataset.gallery.dataset_id
  table_id            = "labels"
  deletion_protection = false
  clustering          = ["digest"]
  schema = jsonencode(concat(
    [for key, kind in local.fields : { name = key, type = kind, mode = "NULLABLE" }],
    [for key in ["terms", "openings"] : {
      name = key, type = "RECORD", mode = "REPEATED", fields = local.ranked
    }]
  ))
}

resource "google_bigquery_table" "editions" {
  dataset_id          = google_bigquery_dataset.gallery.dataset_id
  table_id            = "editions"
  deletion_protection = false
  schema = jsonencode([for key, kind in {
    run_id = "STRING", published = "TIMESTAMP", cause = "STRING", added = "INTEGER"
  } : { name = key, type = kind, mode = "NULLABLE" }])
}

resource "google_bigquery_dataset_iam_member" "access" {
  for_each   = { web = "dataViewer", worker = "dataEditor" }
  dataset_id = google_bigquery_dataset.gallery.dataset_id
  role       = "roles/bigquery.${each.value}"
  member     = "serviceAccount:${each.key == "web" ? var.web : var.worker}"
}
