data "aws_ssm_parameter" "ubuntu" {
  name = "/aws/service/canonical/ubuntu/server/24.04/stable/current/arm64/hvm/ebs-gp3/ami-id"
}

resource "aws_instance" "server" {
  ami                     = data.aws_ssm_parameter.ubuntu.insecure_value
  instance_type           = var.instance_type
  iam_instance_profile    = aws_iam_instance_profile.server.name
  disable_api_termination = true
  depends_on              = [aws_eip.server, aws_route_table_association.public]

  primary_network_interface {
    network_interface_id = aws_network_interface.server.id
  }

  # A busy hour slows down instead of adding to the bill.
  credit_specification {
    cpu_credits = "standard"
  }

  # One hop: the server can use its role, a container on it cannot. The app fetches links people
  # give it, so it must never be able to reach the server's own credentials.
  metadata_options {
    http_tokens                 = "required"
    http_put_response_hop_limit = 1
  }

  root_block_device {
    volume_type           = "gp3"
    volume_size           = 20
    encrypted             = true
    delete_on_termination = false
  }

  user_data = templatefile("${path.module}/first-boot.yaml", {
    region         = var.region
    parameter_path = local.parameter_path
    backup_bucket  = aws_s3_bucket.backups.bucket
  })

  # A newer Ubuntu image or an edited first boot must not replace the server and its data.
  lifecycle {
    ignore_changes = [ami, user_data]
  }

  tags = { Name = "dueflow" }
}

# What the server may do: be managed by Systems Manager, read its settings, keep backups, send its
# own numbers to CloudWatch, and look after the documents. It cannot delete a backup.
resource "aws_iam_role" "server" {
  name = "dueflow-server"
  assume_role_policy = jsonencode({
    Version = "2012-10-17"
    Statement = [{
      Effect    = "Allow"
      Action    = "sts:AssumeRole"
      Principal = { Service = "ec2.amazonaws.com" }
    }]
  })
}

resource "aws_iam_role_policy_attachment" "managed" {
  role       = aws_iam_role.server.name
  policy_arn = "arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore"
}

resource "aws_iam_role_policy" "server" {
  name = "dueflow"
  role = aws_iam_role.server.id
  policy = jsonencode({
    Version = "2012-10-17"
    Statement = [
      {
        Effect   = "Allow"
        Action   = "ssm:GetParametersByPath"
        Resource = [for end in ["", "/*"] : "arn:aws:ssm:${var.region}:${data.aws_caller_identity.me.account_id}:parameter${local.parameter_path}${end}"]
      },
      {
        Effect   = "Allow"
        Action   = ["s3:PutObject", "s3:GetObject"]
        Resource = "${aws_s3_bucket.backups.arn}/*"
      },
      {
        Effect   = "Allow"
        Action   = "s3:ListBucket"
        Resource = aws_s3_bucket.backups.arn
      },
      {
        Effect    = "Allow"
        Action    = "cloudwatch:PutMetricData"
        Resource  = "*"
        Condition = { StringEquals = { "cloudwatch:namespace" = "DueFlow" } }
      },
      {
        # Move documents into the bucket and bring deleted ones back (infra/server/documents.sh).
        Effect   = "Allow"
        Action   = ["s3:PutObject", "s3:GetObject", "s3:GetObjectVersion"]
        Resource = "${aws_s3_bucket.documents.arn}/*"
      },
      {
        Effect   = "Allow"
        Action   = ["s3:ListBucket", "s3:ListBucketVersions"]
        Resource = aws_s3_bucket.documents.arn
      },
      {
        Effect   = "Allow"
        Action   = "sts:AssumeRole"
        Resource = aws_iam_role.documents.arn
      },
    ]
  })
}

resource "aws_iam_instance_profile" "server" {
  name = "dueflow-server"
  role = aws_iam_role.server.name
}
