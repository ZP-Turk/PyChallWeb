// Fill these in from `terraform output` after `terraform apply`.
// One shared source of truth - every page pulls from here instead of
// hardcoding values in multiple places.
window.CONFIG = {
  region: "us-east-1", 

  student: {
    userPoolId: "us-east-1_sXTkudaeR",
    clientId: "4kn99rnlsukrc0cr3cohla7g3",
    apiEndpoint: "https://ofmhg90bd3.execute-api.us-east-1.amazonaws.com", // no trailing slash
  },

  admin: {
    userPoolId: "us-east-1_NOB9FExQM",
    clientId: "2kcjdgt9utgm2aeki2ng0m7foj",
    apiEndpoint: "https://65pak75lf5.execute-api.us-east-1.amazonaws.com", // no trailing slash
  },
};
