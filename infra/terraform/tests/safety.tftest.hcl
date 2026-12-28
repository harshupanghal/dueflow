# The promises docs/deploy-aws.md makes, checked without an AWS account: terraform test
mock_provider "aws" {
  mock_resource "aws_iam_openid_connect_provider" {
    defaults = { arn = "arn:aws:iam::123456789012:oidc-provider/token.actions.githubusercontent.com" }
  }
  mock_resource "aws_s3_bucket" {
    defaults = { arn = "arn:aws:s3:::dueflow-backups-test", bucket = "dueflow-backups-test" }
  }
  mock_resource "aws_instance" {
    defaults = { arn = "arn:aws:ec2:ap-south-1:123456789012:instance/i-0123456789abcdef0" }
  }
  mock_resource "aws_ssm_document" {
    defaults = { arn = "arn:aws:ssm:ap-south-1:123456789012:document/dueflow-release" }
  }
  mock_resource "aws_iam_role" {
    defaults = { arn = "arn:aws:iam::123456789012:role/dueflow" }
  }
  mock_resource "aws_sns_topic" {
    defaults = { arn = "arn:aws:sns:ap-south-1:123456789012:dueflow-alerts" }
  }
}

variables {
  domain        = "dueflow.example.org"
  alert_email   = "alerts@example.org"
  gmail_address = "sender@example.org"
}

run "safe_by_default" {
  assert {
    condition     = toset([for rule in aws_vpc_security_group_ingress_rule.web : rule.from_port]) == toset([80, 443])
    error_message = "Only web traffic may come in; there is no SSH."
  }
  assert {
    condition     = aws_instance.server.metadata_options[0].http_tokens == "required" && aws_instance.server.metadata_options[0].http_put_response_hop_limit == 1
    error_message = "A container must not reach the server's credentials."
  }
  assert {
    condition     = aws_instance.server.root_block_device[0].encrypted && !aws_instance.server.root_block_device[0].delete_on_termination
    error_message = "The disk is encrypted and outlives the server."
  }
  assert {
    condition     = jsondecode(aws_iam_role.release.assume_role_policy).Statement[0].Condition.StringEquals["token.actions.githubusercontent.com:sub"] == "repo:harshupanghal@155952563/dueflow@1492147969:environment:production"
    error_message = "Only the approved production environment of this repository may release."
  }
  assert {
    condition     = !strcontains(aws_iam_role_policy.server.policy, "Delete")
    error_message = "The server may not delete backups."
  }
  assert {
    condition     = aws_s3_bucket_versioning.documents.versioning_configuration[0].status == "Enabled" && aws_s3_bucket_public_access_block.documents.restrict_public_buckets && aws_s3_bucket_public_access_block.documents.block_public_policy
    error_message = "Documents are private, and a deleted one can be had back."
  }
  assert {
    condition     = toset(flatten([for s in jsondecode(aws_iam_role_policy.documents.policy).Statement : s.Action])) == toset(["s3:PutObject", "s3:GetObject", "s3:DeleteObject", "s3:ListBucket"])
    error_message = "What the app is given opens the documents and nothing else, and cannot delete them for good."
  }
  assert {
    condition     = can(regex(jsondecode(aws_ssm_document.release.content).parameters.image.allowedPattern, "ghcr.io/harshupanghal/dueflow@sha256:${sha256("x")}")) && !can(regex(jsondecode(aws_ssm_document.release.content).parameters.image.allowedPattern, "ghcr.io/harshupanghal/dueflow@sha256:${sha256("x")}'; reboot; '"))
    error_message = "The release takes an image of this repository and nothing else."
  }
  assert {
    condition     = toset(keys(aws_ssm_parameter.setting)) == toset(["AWS_DEFAULT_REGION", "DOMAIN", "FILE_KEY_CURRENT", "SMTP_HOST", "SMTP_USER"])
    error_message = "Parameter Store takes no empty value, so settings left out are not made."
  }
}

run "refuses_a_web_address_as_domain" {
  command = plan
  variables { domain = "https://dueflow.example.org" }
  expect_failures = [var.domain]
}
