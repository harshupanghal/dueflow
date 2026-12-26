# How GitHub releases: it signs in with a token that lasts minutes, only from the approved
# "production" environment of this repository, and may do one thing: ask Systems Manager to run the
# release below on this server, for an image of this repository.

resource "aws_iam_openid_connect_provider" "github" {
  url            = "https://token.actions.githubusercontent.com"
  client_id_list = ["sts.amazonaws.com"]
}

resource "aws_iam_role" "release" {
  name                 = "dueflow-release"
  max_session_duration = 3600
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = "sts:AssumeRoleWithWebIdentity"
      Principal = { Federated = aws_iam_openid_connect_provider.github.arn }
      Condition = {
        StringEquals = {
          "token.actions.githubusercontent.com:aud" = "sts.amazonaws.com"
          "token.actions.githubusercontent.com:sub" = "${var.github_subject_prefix}:environment:production"
        }
      }
    }]
  })
}

resource "aws_iam_role_policy" "release" {
  name = "run-the-release"
  role = aws_iam_role.release.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = "ssm:SendCommand"
        Resource = [aws_ssm_document.release.arn, aws_instance.server.arn]
      },
      {
        # AWS offers no narrower scope for reading a command's result.
        Effect   = "Allow"
        Action   = "ssm:GetCommandInvocation"
        Resource = "*"
      },
    ]
  })
}

resource "aws_ssm_document" "release" {
  name            = "dueflow-release"
  document_type   = "Command"
  document_format = "JSON"
  content = jsonencode({
    schemaVersion = "2.2"
    description   = "Put one DueFlow image live"
    parameters = {
      image = {
        type           = "String"
        description    = "The image, by its content address"
        allowedPattern = "^ghcr\\.io/${replace(lower(var.github_repository), ".", "\\.")}@sha256:[a-f0-9]{64}$"
      }
    }
    mainSteps = [{
      action = "aws:runShellScript"
      name   = "release"
      inputs = {
        timeoutSeconds = "1500"
        runCommand     = split("\n", trimspace(file("${path.module}/release.sh")))
      }
    }]
  })
}
