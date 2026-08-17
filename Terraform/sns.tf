# Created only if you provide an alert_email. If you leave it blank, no SNS
# topic exists and every Lambda's ALERT_TOPIC_ARN env var is simply omitted -
# the handlers already treat a missing ALERT_TOPIC_ARN as "alerts are off"
# rather than erroring, so this is safe to skip entirely.

locals {
  create_alerts = var.alert_email != ""
}

resource "aws_sns_topic" "alerts" {
  count = local.create_alerts ? 1 : 0
  name  = "python-challenge-site-alerts"
}

resource "aws_sns_topic_subscription" "alerts_email" {
  count     = local.create_alerts ? 1 : 0
  topic_arn = aws_sns_topic.alerts[0].arn
  protocol  = "email"
  endpoint  = var.alert_email
}
