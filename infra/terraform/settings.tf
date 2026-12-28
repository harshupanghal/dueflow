# Settings that are not secret. The secret ones are put beside them by put-secrets.sh, so that no
# password is ever in Terraform's record.
locals {
  parameter_path = "/dueflow/production"
  settings = {
    DOMAIN             = var.domain
    FILE_KEY_CURRENT   = "k1"
    AWS_DEFAULT_REGION = var.region
    GOOGLE_CLIENT_ID   = var.google_client_id
    ZOHO_CLIENT_ID     = var.zoho_client_id
    SMTP_HOST          = var.gmail_address == "" ? "" : "smtp.gmail.com"
    SMTP_USER          = var.gmail_address
    AI_PROVIDER        = var.ai_provider
    AI_MODEL           = var.ai_model
  }
}

resource "aws_ssm_parameter" "setting" {
  for_each = { for name, value in local.settings : name => value if value != "" }
  name     = "${local.parameter_path}/${each.key}"
  type     = "String"
  value    = each.value
}

# Beside them, because Terraform cannot leave out empty values it does not know before creating.
resource "aws_ssm_parameter" "documents" {
  for_each = {
    DOCUMENT_BUCKET   = aws_s3_bucket.documents.bucket
    DOCUMENT_ROLE_ARN = aws_iam_role.documents.arn
  }
  name  = "${local.parameter_path}/${each.key}"
  type  = "String"
  value = each.value
}
