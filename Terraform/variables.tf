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

variable "bedrock_model_id" {
  description = "Bedrock model ID for the generator's daily challenge calls. Requires model access enabled for this model in the Bedrock console before first apply."
  type        = string
  default     = "us.anthropic.claude-haiku-4-5-20251001-v1:0"
}

variable "alert_email" {
  description = "Email address for SNS alerts on generation/publish failures. Leave blank to skip creating the SNS topic entirely."
  type        = string
  default     = ""
}
