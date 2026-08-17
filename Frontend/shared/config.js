// Fill these in from `terraform output` after `terraform apply`.
// One shared source of truth - every page pulls from here instead of
// hardcoding values in multiple places.
window.CONFIG = {
  region: "us-east-1", // matches var.aws_region in terraform/variables.tf

  student: {
    userPoolId: "PASTE terraform output student_user_pool_id",
    clientId: "PASTE terraform output student_client_id",
    apiEndpoint: "PASTE terraform output submissions_api_endpoint", // no trailing slash
  },

  admin: {
    userPoolId: "PASTE terraform output cognito_user_pool_id",
    clientId: "PASTE terraform output cognito_client_id",
    apiEndpoint: "PASTE terraform output review_api_endpoint", // no trailing slash
  },
};
