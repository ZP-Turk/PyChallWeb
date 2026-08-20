# Single-admin auth for the review endpoint. No self-signup, no hosted UI -
# you (or your admin review page) authenticate directly against this pool to
# get a JWT, then send that JWT as a Bearer token to the review API.
#
# The admin user itself is NOT created here on purpose - creating a Cognito
# user via Terraform means the password either sits in state or gets
# generated and emailed. Instead you create your own user after apply with
# the AWS CLI, same reasoning as keeping the Anthropic key out of state.

resource "aws_cognito_user_pool" "admin" {
  name = "python-challenge-site-admin"

  password_policy {
    minimum_length    = 12
    require_lowercase = true
    require_uppercase = true
    require_numbers   = true
    require_symbols   = true
  }

  admin_create_user_config {
    allow_admin_create_user_only = true # no self-signup
  }
}

resource "aws_cognito_user_pool_client" "review_client" {
  name         = "review-client"
  user_pool_id = aws_cognito_user_pool.admin.id

  explicit_auth_flows = [
    "ALLOW_USER_SRP_AUTH",
    "ALLOW_USER_PASSWORD_AUTH",
    "ALLOW_REFRESH_TOKEN_AUTH",
  ]

  generate_secret = false # public client - called directly from your admin page or CLI

  access_token_validity = 1
  id_token_validity     = 1
  token_validity_units {
    access_token = "hours"
    id_token     = "hours"
  }
}
