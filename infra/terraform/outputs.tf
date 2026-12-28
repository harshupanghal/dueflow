output "server_address" {
  description = "Point the domain's A record here"
  value       = aws_eip.server.public_ip
}

output "github_settings" {
  description = "Run these once the production environment asks for approval (docs/deploy-aws.md)"
  value       = <<-TEXT
    gh variable set AWS_REGION --body '${var.region}'
    gh variable set AWS_INSTANCE_ID --body '${aws_instance.server.id}'
    gh variable set SITE_DOMAIN --body '${var.domain}'
    ${var.google_client_id == "" ? "# Google sign-in is off" : "gh variable set GOOGLE_CLIENT_ID --body '${var.google_client_id}'"}
    ${var.google_api_key == "" ? "# Choosing files from Google Drive is off" : "gh variable set GOOGLE_API_KEY --body '${var.google_api_key}'"}
    gh variable set AWS_DEPLOY_ROLE_ARN --body '${aws_iam_role.release.arn}'
  TEXT
}

output "open_a_shell" {
  value = "aws ssm start-session --region ${var.region} --target ${aws_instance.server.id}"
}
