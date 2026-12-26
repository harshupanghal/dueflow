terraform {
  required_version = ">= 1.10"
  required_providers {
    aws = {
      source  = "hashicorp/aws"
      version = "~> 6.0"
    }
  }
  # The record of what exists lives in a private bucket: terraform init -backend-config=backend.conf
  backend "s3" {
    key          = "production.tfstate"
    encrypt      = true
    use_lockfile = true
  }
}

provider "aws" {
  region = var.region
  default_tags {
    tags = { Project = "dueflow", ManagedBy = "terraform" }
  }
}

data "aws_caller_identity" "me" {}
