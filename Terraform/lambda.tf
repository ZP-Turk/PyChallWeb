# Each function is zipped straight from lambdas/<name>/ with no layers and no
# third-party dependencies (boto3 ships in the runtime already) - keeps
# packages tiny and cold starts fast.

data "archive_file" "generator" {
  type        = "zip"
  source_dir  = "${path.module}/../Lambdas/Generator"
  output_path = "${path.module}/build/generator.zip"
}

data "archive_file" "review" {
  type        = "zip"
  source_dir  = "${path.module}/../Lambdas/Review"
  output_path = "${path.module}/build/review.zip"
}

data "archive_file" "publisher" {
  type        = "zip"
  source_dir  = "${path.module}/../Lambdas/Publisher"
  output_path = "${path.module}/build/publisher.zip"
}

resource "aws_lambda_function" "generator" {
  function_name    = "python-challenge-site-generator"
  role              = aws_iam_role.generator.arn
  handler           = "handler.handler"
  runtime           = "python3.13"
  filename          = data.archive_file.generator.output_path
  source_code_hash  = data.archive_file.generator.output_base64sha256
  timeout           = 30 # allows time for the Claude API call
  memory_size       = 256

  environment {
    variables = merge(
      {
        CHALLENGES_TABLE    = aws_dynamodb_table.challenges.name
        ANTHROPIC_KEY_PARAM = var.anthropic_key_param_name
        COURSE_START_DATE   = var.course_start_date
        COURSE_LENGTH_DAYS  = tostring(var.course_length_days)
      },
      local.create_alerts ? { ALERT_TOPIC_ARN = aws_sns_topic.alerts[0].arn } : {}
    )
  }
}

resource "aws_lambda_function" "review" {
  function_name    = "python-challenge-site-review"
  role              = aws_iam_role.review.arn
  handler           = "handler.handler"
  runtime           = "python3.13"
  filename          = data.archive_file.review.output_path
  source_code_hash  = data.archive_file.review.output_base64sha256
  timeout           = 10
  memory_size       = 128

  environment {
    variables = {
      CHALLENGES_TABLE = aws_dynamodb_table.challenges.name
    }
  }
}

resource "aws_lambda_function" "publisher" {
  function_name    = "python-challenge-site-publisher"
  role              = aws_iam_role.publisher.arn
  handler           = "handler.handler"
  runtime           = "python3.13"
  filename          = data.archive_file.publisher.output_path
  source_code_hash  = data.archive_file.publisher.output_base64sha256
  timeout           = 10
  memory_size       = 128

  environment {
    variables = merge(
      {
        CHALLENGES_TABLE = aws_dynamodb_table.challenges.name
      },
      local.create_alerts ? { ALERT_TOPIC_ARN = aws_sns_topic.alerts[0].arn } : {}
    )
  }
}
