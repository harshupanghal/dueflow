#!/usr/bin/env bash
# Once per computer, before the first terraform command:  bash start.sh
# Makes the private bucket where Terraform records what it created, if it is not there yet, and
# points this folder at it.
set -euo pipefail
cd "$(dirname "${BASH_SOURCE[0]}")"
export AWS_REGION="${AWS_REGION:-ap-south-1}"
account="$(aws sts get-caller-identity --query Account --output text)" || {
  echo "Sign in to AWS first: aws login" >&2
  exit 1
}
bucket="dueflow-terraform-$account"
if ! aws s3api head-bucket --bucket "$bucket" 2>/dev/null; then
  aws s3api create-bucket --bucket "$bucket" --create-bucket-configuration "LocationConstraint=$AWS_REGION" >/dev/null
  aws s3api put-bucket-versioning --bucket "$bucket" --versioning-configuration Status=Enabled
  echo "Made the bucket $bucket."
fi
printf 'bucket = "%s"\nregion = "%s"\n' "$bucket" "$AWS_REGION" >backend.conf
terraform init -backend-config=backend.conf
