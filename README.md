# PyChallWeb

A serverless website that gives students one Python challenge a day, grades their code, and tracks a class leaderboard.

## Why I built it

My classmates and I were learning Python over a three-week course, and I wanted a simple way for everyone to practice daily. It was also a chance to build a full serverless app on AWS with Terraform, including the hard part: safely running code that other people wrote.

The course has ended and the AWS environment is shut down, so there is no live demo.

## How it works

1. **Generate:** every morning at 8:00 ET, a Lambda asks Claude (through Amazon Bedrock) for the next day's challenge. Difficulty rises from easy to hard over 21 days.
2. **Review:** the challenge waits in a queue until an admin approves, edits or rejects it.
3. **Publish:** at midnight ET, the approved challenge goes live. If nothing was approved, the previous day's challenge is extended so the site is never empty.
4. **Grade:** students sign in, submit code and see their results. Solving a challenge counts toward the leaderboard, with total runtime as the tiebreaker.

## Running untrusted code

Grading is split between two Lambdas so the one that runs student code has almost nothing worth attacking.

| | Orchestrator | Executor |
|---|---|---|
| Runs student code | No | Yes |
| Database access | Yes | No |
| Network | Standard Lambda networking | Isolated VPC, no internet route, no egress rules |

The Executor also:

- checks the code's syntax tree and rejects disallowed imports, dunder access and calls such as `eval` and `open`
- runs it with a restricted set of built-ins
- stops any test case that takes longer than 3 seconds

Other security choices:

- Students and the admin have separate Cognito user pools, and API Gateway checks a JWT on every route.
- Student identity comes from the verified token, never from the request body.
- Bedrock is called through an IAM role, so there is no API key to store.
- Each Lambda has its own IAM role.
- The frontend bucket is private and served only through CloudFront.

## Stack

Python 3.13, AWS Lambda, API Gateway, DynamoDB, Cognito, EventBridge Scheduler, Amazon Bedrock, S3, CloudFront, SNS, Terraform, and plain HTML/CSS/JavaScript.

## Project layout

```
Frontend/     Student and admin pages
Lambdas/      Generator, Review, Publisher, Grader (Orchestrator + Executor)
Terraform/    All AWS infrastructure
```

## Deploying it

You need Terraform 1.7+, AWS credentials, and Bedrock access to the model set in `Terraform/variables.tf`. This creates billable AWS resources.

1. In `Terraform/`, run `terraform init`, then `terraform apply`. Set `course_start_date` to your first day.
2. Create the admin user in the admin Cognito pool. Self-signup is turned off for that pool.
3. Copy the values from `terraform output` into `Frontend/shared/config.js`.
4. Upload the contents of `Frontend/` to the bucket shown in `frontend_bucket_name`.

I built this on Windows. `Terraform/lambda.tf` uses lowercase folder paths, so on Linux you need to change them to match `Lambdas/Generator`, `Lambdas/Review` and `Lambdas/Publisher`.

## Known limitations

- The leaderboard shows student email addresses to everyone signed in. It should use display names.
- CORS allows any origin and should be limited to the site's own domain.
- `GET /challenge` uses the UTC date while publishing and grading use Eastern time, so the challenge can disappear in the evening.
- Anyone with a verified email address can sign up. There is no check that they are in the class.
- There are no automated tests yet.
