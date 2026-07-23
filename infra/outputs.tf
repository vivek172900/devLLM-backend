output "project_name" {
  description = "Project name used by the Terraform stack."
  value       = var.project_name
}

output "aws_region" {
  description = "AWS region configured for the stack."
  value       = var.aws_region
}
