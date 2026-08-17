variable "aws_region" {
  description = "AWS region to deploy into"
  type        = string
  default     = "us-east-1"
}

variable "environment" {
  description = "Environment name, used in resource tags"
  type        = string
  default     = "class"
}

variable "course_start_date" {
  description = "ISO date (YYYY-MM-DD) the challenge series begins"
  type        = string
  default     = "2026-08-17"
}

variable "course_length_days" {
  description = "Total number of days the challenge series runs"
  type        = number
  default     = 21
}

variable "anthropic_key_param_name" {
  description = "SSM parameter name (SecureString) holding the Anthropic API key. You create this value manually, outside Terraform, so the key never ends up in state or a .tf file."
  type        = string
  default     = "/python-challenge-site/anthropic-api-key"
}

variable "alert_email" {
  description = "Email address for SNS alerts on generation/publish failures. Leave blank to skip creating the SNS topic entirely."
  type        = string
  default     = ""
}
