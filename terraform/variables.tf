variable "project_id" {
  description = "GCP Project ID for AegisFlow synthetic deployment"
  type        = string
}

variable "region" {
  description = "GCP Region"
  type        = string
  default     = "us-central1"
}
