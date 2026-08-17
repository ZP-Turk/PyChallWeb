# Without this, Lambda auto-creates a log group on first invoke with
# never-expire retention - logs accumulate indefinitely at small but nonzero
# cost. Declaring them here with a short retention keeps that bounded, which
# matters more the longer any environment stays up after your 3 weeks end.

resource "aws_cloudwatch_log_group" "generator" {
  name              = "/aws/lambda/${aws_lambda_function.generator.function_name}"
  retention_in_days = 7
}

resource "aws_cloudwatch_log_group" "review" {
  name              = "/aws/lambda/${aws_lambda_function.review.function_name}"
  retention_in_days = 7
}

resource "aws_cloudwatch_log_group" "publisher" {
  name              = "/aws/lambda/${aws_lambda_function.publisher.function_name}"
  retention_in_days = 7
}
