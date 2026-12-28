# Mail when something needs a person. AWS mails a link first; alarms arrive only after it is opened.
resource "aws_sns_topic" "alerts" {
  name = "dueflow-alerts"
}

resource "aws_sns_topic_subscription" "email" {
  topic_arn = aws_sns_topic.alerts.arn
  protocol  = "email"
  endpoint  = var.alert_email
}

locals {
  # infra/server/heartbeat.sh, backup.sh and files-access.sh send these. Silence counts as failure, so a server that
  # is down raises the alarm as well.
  alarms = {
    site-down = {
      metric = "SiteUp", statistic = "Maximum", below = true, limit = 1, period = 300, times = 3
      says   = "The site has not answered for 15 minutes."
    }
    backup-missing = {
      metric = "BackupDone", statistic = "Sum", below = true, limit = 1, period = 21600, times = 5
      says   = "No backup has been saved for 30 hours."
    }
    documents-unreachable = {
      metric = "DocumentsUnreachable", statistic = "Maximum", below = false, limit = 0, period = 300, times = 4
      says   = "The app's access to the documents in S3 could not be renewed for 20 minutes. It runs out after an hour."
    }
    disk-filling = {
      metric = "DiskUsedPercent", statistic = "Maximum", below = false, limit = 85, period = 300, times = 3
      says   = "The server's disk is more than 85% full."
    }
  }
}

resource "aws_cloudwatch_metric_alarm" "app" {
  for_each            = local.alarms
  alarm_name          = "dueflow-${each.key}"
  alarm_description   = each.value.says
  namespace           = "DueFlow"
  metric_name         = each.value.metric
  statistic           = each.value.statistic
  comparison_operator = each.value.below ? "LessThanThreshold" : "GreaterThanThreshold"
  threshold           = each.value.limit
  period              = each.value.period
  evaluation_periods  = each.value.times
  treat_missing_data  = each.value.below ? "breaching" : "missing"
  alarm_actions       = [aws_sns_topic.alerts.arn]
  ok_actions          = [aws_sns_topic.alerts.arn]
}

# Counts what is used, not what is left after the free credit, so the warning comes before the credit ends.
resource "aws_budgets_budget" "monthly" {
  name         = "dueflow-monthly"
  budget_type  = "COST"
  limit_amount = tostring(var.monthly_budget_usd)
  limit_unit   = "USD"
  time_unit    = "MONTHLY"
  cost_types {
    include_credit = false
    include_refund = false
  }
  dynamic "notification" {
    for_each = { ACTUAL = 80, FORECASTED = 100 }
    content {
      notification_type          = notification.key
      comparison_operator        = "GREATER_THAN"
      threshold                  = notification.value
      threshold_type             = "PERCENTAGE"
      subscriber_email_addresses = [var.alert_email]
    }
  }
}
