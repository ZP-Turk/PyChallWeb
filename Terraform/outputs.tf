output "review_api_endpoint" {
  description = "Base URL for the review API - hit /pending and /challenges/{date} here"
  value       = aws_apigatewayv2_api.review.api_endpoint
}

output "challenges_table_name" {
  value = aws_dynamodb_table.challenges.name
}

output "cognito_user_pool_id" {
  description = "Needed to create your admin user post-apply"
  value       = aws_cognito_user_pool.admin.id
}

output "cognito_client_id" {
  description = "Needed to authenticate and get a JWT for the review API"
  value       = aws_cognito_user_pool_client.review_client.id
}

output "alert_topic_arn" {
  value = local.create_alerts ? aws_sns_topic.alerts[0].arn : "none - alert_email was not set"
}

output "submissions_api_endpoint" {
  description = "Base URL for the student-facing submission API - hit /submit here"
  value       = aws_apigatewayv2_api.submissions.api_endpoint
}

output "student_user_pool_id" {
  description = "Needed by the frontend to configure student signup/login"
  value       = aws_cognito_user_pool.students.id
}

output "student_client_id" {
  description = "Needed by the frontend to configure student signup/login"
  value       = aws_cognito_user_pool_client.student_client.id
}

output "frontend_bucket_name" {
  description = "The S3 bucket where you should upload your Frontend/ files"
  value       = aws_s3_bucket.frontend.id
}

output "frontend_url" {
  description = "The URL of the CloudFront distribution"
  value       = "https://${aws_cloudfront_distribution.frontend.domain_name}"
}

