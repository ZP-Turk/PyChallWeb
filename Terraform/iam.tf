# One role per Lambda, each scoped to exactly what that function touches.
# Generator needs to read the API key and write challenges. Review and
# publisher never touch SSM at all - they don't call Claude, so they have no
# reason to be able to read that secret.

data "aws_iam_policy_document" "lambda_assume" {
  statement {
    actions = ["sts:AssumeRole"]
    principals {
      type        = "Service"
      identifiers = ["lambda.amazonaws.com"]
    }
  }
}

# ---------- Generator ----------

resource "aws_iam_role" "generator" {
  name               = "python-challenge-site-generator"
  assume_role_policy = data.aws_iam_policy_document.lambda_assume.json
}

resource "aws_iam_role_policy_attachment" "generator_logs" {
  role       = aws_iam_role.generator.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

data "aws_iam_policy_document" "generator" {
  statement {
    sid       = "ReadAnthropicKey"
    actions   = ["ssm:GetParameter"]
    resources = ["arn:aws:ssm:${data.aws_region.current.name}:${data.aws_caller_identity.current.account_id}:parameter${var.anthropic_key_param_name}"]
  }

  statement {
    sid       = "WriteChallenges"
    actions   = ["dynamodb:PutItem", "dynamodb:Query"]
    resources = [aws_dynamodb_table.challenges.arn]
  }

  dynamic "statement" {
    for_each = local.create_alerts ? [1] : []
    content {
      sid       = "PublishAlerts"
      actions   = ["sns:Publish"]
      resources = [aws_sns_topic.alerts[0].arn]
    }
  }
}

resource "aws_iam_role_policy" "generator" {
  name   = "generator-policy"
  role   = aws_iam_role.generator.id
  policy = data.aws_iam_policy_document.generator.json
}

# ---------- Review ----------

resource "aws_iam_role" "review" {
  name               = "python-challenge-site-review"
  assume_role_policy = data.aws_iam_policy_document.lambda_assume.json
}

resource "aws_iam_role_policy_attachment" "review_logs" {
  role       = aws_iam_role.review.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

data "aws_iam_policy_document" "review" {
  statement {
    sid       = "ReadWriteChallenges"
    actions   = ["dynamodb:Query", "dynamodb:UpdateItem"]
    resources = [aws_dynamodb_table.challenges.arn]
  }
}

resource "aws_iam_role_policy" "review" {
  name   = "review-policy"
  role   = aws_iam_role.review.id
  policy = data.aws_iam_policy_document.review.json
}

# ---------- Publisher ----------

resource "aws_iam_role" "publisher" {
  name               = "python-challenge-site-publisher"
  assume_role_policy = data.aws_iam_policy_document.lambda_assume.json
}

resource "aws_iam_role_policy_attachment" "publisher_logs" {
  role       = aws_iam_role.publisher.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

data "aws_iam_policy_document" "publisher" {
  statement {
    sid       = "ReadWriteChallenges"
    actions   = ["dynamodb:GetItem", "dynamodb:PutItem", "dynamodb:UpdateItem"]
    resources = [aws_dynamodb_table.challenges.arn]
  }

  dynamic "statement" {
    for_each = local.create_alerts ? [1] : []
    content {
      sid       = "PublishAlerts"
      actions   = ["sns:Publish"]
      resources = [aws_sns_topic.alerts[0].arn]
    }
  }
}

resource "aws_iam_role_policy" "publisher" {
  name   = "publisher-policy"
  role   = aws_iam_role.publisher.id
  policy = data.aws_iam_policy_document.publisher.json
}
