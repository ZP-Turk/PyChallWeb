# ============================================================
# Executor - runs untrusted student code. Near-zero IAM permissions,
# isolated VPC (see vpc.tf). This is deliberately the most locked-down
# component in the whole system.
# ============================================================

resource "aws_iam_role" "executor" {
  name               = "python-challenge-site-executor"
  assume_role_policy = data.aws_iam_policy_document.lambda_assume.json
}

resource "aws_iam_role_policy_attachment" "executor_vpc" {
  role = aws_iam_role.executor.name
  # Includes basic CloudWatch Logs permissions AND the ec2:CreateNetworkInterface
  # family needed to attach to the isolated subnet - one managed policy covers both.
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaVPCAccessExecutionRole"
}

data "archive_file" "executor" {
  type        = "zip"
  source_dir  = "${path.module}/../Lambdas/Grader/Executor"
  output_path = "${path.module}/build/executor.zip"
}

resource "aws_lambda_function" "executor" {
  function_name    = "python-challenge-site-executor"
  role             = aws_iam_role.executor.arn
  handler          = "handler.handler"
  runtime          = "python3.13"
  filename         = data.archive_file.executor.output_path
  source_code_hash = data.archive_file.executor.output_base64sha256
  timeout          = 20 # comfortably above the sum of per-test-case timeouts
  memory_size      = 256

  vpc_config {
    subnet_ids         = [aws_subnet.grading_private.id]
    security_group_ids = [aws_security_group.grading_executor.id]
  }
}

resource "aws_cloudwatch_log_group" "executor" {
  name              = "/aws/lambda/${aws_lambda_function.executor.function_name}"
  retention_in_days = 7
}

# ============================================================
# Orchestrator - holds every real permission in the grading pipeline
# (DynamoDB read/write, invoking the Executor). Never runs untrusted code
# itself, so it's not VPC-attached - Lambda's default networking already
# reaches DynamoDB directly without needing network isolation.
# ============================================================

resource "aws_iam_role" "orchestrator" {
  name               = "python-challenge-site-orchestrator"
  assume_role_policy = data.aws_iam_policy_document.lambda_assume.json
}

resource "aws_iam_role_policy_attachment" "orchestrator_logs" {
  role       = aws_iam_role.orchestrator.name
  policy_arn = "arn:aws:iam::aws:policy/service-role/AWSLambdaBasicExecutionRole"
}

data "aws_iam_policy_document" "orchestrator" {
  statement {
    sid       = "ReadChallengesWriteSubmissions"
    actions   = ["dynamodb:GetItem", "dynamodb:PutItem", "dynamodb:UpdateItem", "dynamodb:Query"]
    resources = [aws_dynamodb_table.challenges.arn]
  }

  statement {
    sid       = "InvokeExecutorOnly"
    actions   = ["lambda:InvokeFunction"]
    resources = [aws_lambda_function.executor.arn]
  }
}

resource "aws_iam_role_policy" "orchestrator" {
  name   = "orchestrator-policy"
  role   = aws_iam_role.orchestrator.id
  policy = data.aws_iam_policy_document.orchestrator.json
}

# No resource-based Lambda permission is added on the Executor for
# Orchestrator-to-Executor calls. Lambda resource policies are purely
# additive grants, not an allow-list - adding one here wouldn't actually
# restrict anything further. The real (and sufficient) control is that the
# orchestrator's identity-based policy above is the ONLY policy in this
# config granting lambda:InvokeFunction on the executor's ARN.

data "archive_file" "orchestrator" {
  type        = "zip"
  source_dir  = "${path.module}/../lambdas/grader/orchestrator"
  output_path = "${path.module}/build/orchestrator.zip"
}

resource "aws_lambda_function" "orchestrator" {
  function_name    = "python-challenge-site-orchestrator"
  role             = aws_iam_role.orchestrator.arn
  handler          = "handler.handler"
  runtime          = "python3.13"
  filename         = data.archive_file.orchestrator.output_path
  source_code_hash = data.archive_file.orchestrator.output_base64sha256
  timeout          = 30 # covers the synchronous invoke of the executor plus DynamoDB writes
  memory_size      = 128

  environment {
    variables = {
      CHALLENGES_TABLE       = aws_dynamodb_table.challenges.name
      EXECUTOR_FUNCTION_NAME = aws_lambda_function.executor.function_name
    }
  }
}

resource "aws_cloudwatch_log_group" "orchestrator" {
  name              = "/aws/lambda/${aws_lambda_function.orchestrator.function_name}"
  retention_in_days = 7
}
