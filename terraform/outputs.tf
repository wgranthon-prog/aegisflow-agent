output "service_account_email" {
  description = "Least-privilege service account for AegisFlow"
  value       = google_service_account.aegisflow_runner.email
}

output "firestore_database_name" {
  description = "Persistent Firestore database for session state and client memory"
  value       = google_firestore_database.aegisflow_memory.name
}
