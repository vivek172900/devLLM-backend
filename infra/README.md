# Terraform Infrastructure

This directory is the Terraform entry point for DevLLM.

## Current state

- Provider scaffolded: AWS
- No resources are created yet
- Intended as the next step after local Docker Compose validation

## Typical next step

Add one deployment target at a time, for example:

- ECS Fargate for the backend container
- RDS for PostgreSQL
- Managed OpenSearch
- Managed vector store / graph alternatives if moving off local services

## Initialize

```powershell
cd infra
terraform init
```
