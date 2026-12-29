mock_provider "google" {}

variables {
  project_id = "plinth-offline-validation"
}
run "normal_schedule" {
  command = plan
  assert {
    condition     = google_cloud_scheduler_job.publish.schedule == "0 */8 * * *" && google_cloud_scheduler_job.publish.time_zone == "Etc/UTC"
    error_message = "Unexpected production clock."
  }
  assert {
    condition     = length(google_cloud_run_v2_service_iam_member.dispatch) == 2 && alltrue([for grant in google_cloud_run_v2_service_iam_member.dispatch : grant.role == "roles/run.invoker"])
    error_message = "Only the web and scheduler identities should invoke the worker."
  }
  assert {
    condition     = length(google_service_account.identity) == 4 && google_storage_bucket.source.public_access_prevention == "enforced"
    error_message = "Build context must remain private and identities must be separated."
  }
}
run "short_rehearsal" {
  command = plan
  variables {
    test_clock = true
  }
  assert {
    condition     = google_cloud_scheduler_job.publish.schedule == "*/2 * * * *"
    error_message = "The test schedule must be opt-in."
  }
}
