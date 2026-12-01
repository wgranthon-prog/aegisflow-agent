terraform {
  required_version = ">= 1.6.0"
  required_providers {
    google = {
      source  = "hashicorp/google"
      version = "~> 5.30"
    }
  }
}

provider "google" {
  project = var.project_id
  region  = var.region
}

resource "google_secret_manager_secret" "gemini_api_key" {
  secret_id = "AEGISFLOW_GEMINI_API_KEY"
  replication {
    auto {}
  }
}

resource "google_firestore_database" "aegisflow_memory" {
  name        = "aegisflow-memory-db"
  location_id = var.region
  type        = "FIRESTORE_NATIVE"
}

resource "google_service_account" "aegisflow_runner" {
  account_id   = "aegisflow-agent-runner"
  display_name = "AegisFlow Agent Runner Service Account"
}

resource "google_secret_manager_secret_iam_member" "runner_secret_access" {
  secret_id = google_secret_manager_secret.gemini_api_key.id
  role      = "roles/secretmanager.secretAccessor"
  member    = "serviceAccount:${google_service_account.aegisflow_runner.email}"
}

resource "google_project_iam_member" "runner_dlp_user" {
  project = var.project_id
  role    = "roles/dlp.user"
  member  = "serviceAccount:${google_service_account.aegisflow_runner.email}"
}
