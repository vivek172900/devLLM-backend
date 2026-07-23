variable "project_name" {
  description = "Name prefix used for Terraform-managed resources."
  type        = string
  default     = "devllm"
}

variable "aws_region" {
  description = "AWS region for future infrastructure resources."
  type        = string
  default     = "us-east-1"
}
