.PHONY: test eval tf-init tf-plan tf-apply deploy-adk

test:
	PYTHONPATH=src pytest -v

eval:
	PYTHONPATH=src pytest tests/evals/test_agent_evals.py -v

tf-init:
	cd terraform && terraform init

tf-plan:
	cd terraform && terraform plan -var="project_id=$(GCP_PROJECT_ID)"

tf-apply:
	cd terraform && terraform apply -auto-approve -var="project_id=$(GCP_PROJECT_ID)"

deploy-adk:
	adk deploy cloud_run --project=$(GCP_PROJECT_ID) --region=us-central1 --service_name=aegisflow-agent src/aegisflow/agents
