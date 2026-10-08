// Fill these in from `terraform output` after `terraform apply`.
// One shared source of truth - every page pulls from here instead of
// hardcoding values in multiple places.
window.CONFIG = {
  region: "us-east-1", 

  student: {
    userPoolId: "us-east-1_",
    clientId: "00000000000000000000000",
    apiEndpoint: "https://.execute-api.us-east-1.amazonaws.com", // no trailing slash
  },

  admin: {
    userPoolId: "us-east-1_",
    clientId: "000000000000000000000000",
    apiEndpoint: "https://.execute-api.us-east-1.amazonaws.com", // no trailing slash
  },
};
