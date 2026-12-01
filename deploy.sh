#!/usr/bin/env bash
set -euo pipefail

: "${GCP_PROJECT_ID:?Set GCP_PROJECT_ID before deploying}"
GCP_REGION="${GCP_REGION:-us-central1}"

echo "==> Provisioning GCP infrastructure with Terraform..."
terraform -chdir=terraform init
terraform -chdir=terraform apply -auto-approve \
  -var="project_id=${GCP_PROJECT_ID}" \
  -var="region=${GCP_REGION}"

echo "==> Deploying ADK multi-agent pipeline via Agent CLI..."
adk deploy cloud_run \
  --project="${GCP_PROJECT_ID}" \
  --region="${GCP_REGION}" \
  --service_name="aegisflow-agent" \
  src/aegisflow/agents
