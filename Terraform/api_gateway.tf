# HTTP API (not REST API) - about 70% cheaper per request and all we need
# here. Both routes require a valid Cognito JWT, so only you can hit this.

resource "aws_apigatewayv2_api" "review" {
  name          = "python-challenge-site-review"
  protocol_type = "HTTP"

  cors_configuration {
    allow_origins = ["*"]
    allow_methods = ["GET", "PATCH", "OPTIONS"]
    allow_headers = ["authorization", "content-type"]
  }
}

resource "aws_apigatewayv2_authorizer" "cognito" {
  api_id           = aws_apigatewayv2_api.review.id
  authorizer_type  = "JWT"
  identity_sources = ["$request.header.Authorization"]
  name             = "cognito-admin"

  jwt_configuration {
    audience = [aws_cognito_user_pool_client.review_client.id]
    issuer   = "https://cognito-idp.${data.aws_region.current.name}.amazonaws.com/${aws_cognito_user_pool.admin.id}"
  }
}

resource "aws_apigatewayv2_integration" "review_lambda" {
  api_id                 = aws_apigatewayv2_api.review.id
  integration_type       = "AWS_PROXY"
  integration_uri        = aws_lambda_function.review.invoke_arn
  payload_format_version = "2.0"
}

resource "aws_apigatewayv2_route" "get_pending" {
  api_id             = aws_apigatewayv2_api.review.id
  route_key          = "GET /pending"
  target             = "integrations/${aws_apigatewayv2_integration.review_lambda.id}"
  authorization_type = "JWT"
  authorizer_id      = aws_apigatewayv2_authorizer.cognito.id
}

resource "aws_apigatewayv2_route" "patch_challenge" {
  api_id             = aws_apigatewayv2_api.review.id
  route_key          = "PATCH /challenges/{date}"
  target             = "integrations/${aws_apigatewayv2_integration.review_lambda.id}"
  authorization_type = "JWT"
  authorizer_id      = aws_apigatewayv2_authorizer.cognito.id
}

resource "aws_apigatewayv2_stage" "default" {
  api_id      = aws_apigatewayv2_api.review.id
  name        = "$default"
  auto_deploy = true
}

resource "aws_lambda_permission" "apigw_invoke_review" {
  statement_id  = "AllowAPIGatewayInvoke"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.review.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_apigatewayv2_api.review.execution_arn}/*/*"
}