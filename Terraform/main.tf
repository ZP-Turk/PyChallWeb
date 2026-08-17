terraform {
  required_version = ">= 1.7"

  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 5.0"
    }
    archive = {
      source  = "hashicorp/archive"
      version = "~> 2.4"
    }
  }

  # If this ever becomes a team project or runs longer, move to a remote backend before
  # that happens, since local state has no locking and no history.
}

provider "aws" {
  region = var.aws_region

  default_tags {
    tags = {
      Project     = "python-challenge-site"
      Environment = var.environment
      ManagedBy   = "terraform"
    }
  }
}
