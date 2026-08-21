# ============================================================
# Student auth - self-signup, unlike the admin pool in cognito.tf. Anyone
# with the link can create an account; email verification (Cognito's
# built-in code-to-email flow) is required before login works. That's the
# trust mechanism: every account maps to a real, confirmed email address -
# it does NOT verify the person is actually a classmate. If you want signup
# locked to a specific email domain, that needs a PreSignUp Lambda trigger
# added here later.
# ============================================================

resource "aws_cognito_user_pool" "students" {
  name = "python-challenge-site-students"

  username_attributes      = ["email"]
  auto_verified_attributes = ["email"]

  password_policy {
    minimum_length    = 8
    require_lowercase = true
    require_uppercase = true
    require_numbers   = true
    require_symbols   = false # lower friction than the admin pool - this is a casual class tool
  }

  admin_create_user_config {
    allow_admin_create_user_only = false # self-signup is the whole point here
  }

  verification_message_template {
    default_email_option = "CONFIRM_WITH_CODE"
  }
}

resource "aws_cognito_user_pool_client" "student_client" {
  name         = "student-client"
  user_pool_id = aws_cognito_user_pool.students.id

  explicit_auth_flows = [
    "ALLOW_USER_SRP_AUTH", # password never leaves the browser, unlike USER_PASSWORD_AUTH
    "ALLOW_REFRESH_TOKEN_AUTH",
  ]

  generate_secret = false # public client - called directly from the browser

  access_token_validity = 12
  id_token_validity     = 12
  token_validity_units {
    access_token = "hours"
    id_token     = "hours"
  }
}

# ============================================================
# Public submission API - separate from the admin review API on purpose.
# Different audience (students vs. you), different traffic pattern (this one
# is internet-facing to anyone who signs up), and separating them means you
# can throttle or monitor this one independently without touching the admin
# API.
# ============================================================

resource "aws_apigatewayv2_api" "submissions" {
  name          = "python-challenge-site-submissions"
  protocol_type = "HTTP"

  cors_configuration {
    allow_origins = ["*"] # tighten to your actual CloudFront domain once the frontend exists
    allow_methods = ["GET", "POST", "OPTIONS"]
    allow_headers = ["authorization", "content-type"]
  }
}

resource "aws_apigatewayv2_authorizer" "student_cognito" {
  api_id           = aws_apigatewayv2_api.submissions.id
  authorizer_type  = "JWT"
  identity_sources = ["$request.header.Authorization"]
  name             = "student-cognito"

  jwt_configuration {
    audience = [aws_cognito_user_pool_client.student_client.id]
    issuer   = "https://cognito-idp.${data.aws_region.current.name}.amazonaws.com/${aws_cognito_user_pool.students.id}"
  }
}

resource "aws_apigatewayv2_integration" "orchestrator" {
  api_id                 = aws_apigatewayv2_api.submissions.id
  integration_type       = "AWS_PROXY"
  integration_uri        = aws_lambda_function.orchestrator.invoke_arn
  payload_format_version = "2.0"
}

resource "aws_apigatewayv2_route" "submit" {
  api_id             = aws_apigatewayv2_api.submissions.id
  route_key          = "POST /submit"
  target             = "integrations/${aws_apigatewayv2_integration.orchestrator.id}"
  authorization_type = "JWT"
  authorizer_id      = aws_apigatewayv2_authorizer.student_cognito.id
}

# Both reuse the same integration and authorizer as /submit - one Lambda,
# one API, three routes. See orchestrator/handler.py's router.
resource "aws_apigatewayv2_route" "get_challenge" {
  api_id             = aws_apigatewayv2_api.submissions.id
  route_key          = "GET /challenge"
  target             = "integrations/${aws_apigatewayv2_integration.orchestrator.id}"
  authorization_type = "JWT"
  authorizer_id      = aws_apigatewayv2_authorizer.student_cognito.id
}

resource "aws_apigatewayv2_route" "get_leaderboard" {
  api_id             = aws_apigatewayv2_api.submissions.id
  route_key          = "GET /leaderboard"
  target             = "integrations/${aws_apigatewayv2_integration.orchestrator.id}"
  authorization_type = "JWT"
  authorizer_id      = aws_apigatewayv2_authorizer.student_cognito.id
}

resource "aws_apigatewayv2_stage" "submissions_default" {
  api_id      = aws_apigatewayv2_api.submissions.id
  name        = "$default"
  auto_deploy = true
}

resource "aws_lambda_permission" "apigw_invoke_orchestrator" {
  statement_id  = "AllowAPIGatewayInvoke"
  action        = "lambda:InvokeFunction"
  function_name = aws_lambda_function.orchestrator.function_name
  principal     = "apigateway.amazonaws.com"
  source_arn    = "${aws_apigatewayv2_api.submissions.execution_arn}/*/*"
}
