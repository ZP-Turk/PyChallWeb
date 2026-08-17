# This VPC exists for exactly one purpose: give the Executor Lambda a network
# environment with nowhere to go. No internet gateway, no NAT gateway - so
# even if untrusted code somehow gets a working socket, there's no route out.
# The security group goes one step further and allows zero egress at all,
# even within the VPC. Only the Executor Lambda attaches here; the
# Orchestrator, generator, review, and publisher Lambdas all stay outside any
# VPC, since Lambda's default (non-VPC) networking already reaches DynamoDB
# and other AWS APIs directly - putting them in a VPC would only add ENI
# overhead for no security benefit.

resource "aws_vpc" "grading" {
  cidr_block           = "10.0.0.0/24"
  enable_dns_support   = true
  enable_dns_hostnames = true

  tags = {
    Name = "python-challenge-site-grading"
  }
}

resource "aws_subnet" "grading_private" {
  vpc_id                  = aws_vpc.grading.id
  cidr_block               = "10.0.0.0/26"
  map_public_ip_on_launch = false

  tags = {
    Name = "python-challenge-site-grading-private"
  }
}

# No internet gateway, no NAT gateway, no non-local routes anywhere in this
# file - the route table only ever gets the implicit local route AWS creates
# automatically. That absence is the point.
resource "aws_route_table" "grading" {
  vpc_id = aws_vpc.grading.id

  tags = {
    Name = "python-challenge-site-grading"
  }
}

resource "aws_route_table_association" "grading_private" {
  subnet_id      = aws_subnet.grading_private.id
  route_table_id = aws_route_table.grading.id
}

resource "aws_security_group" "grading_executor" {
  name        = "python-challenge-site-executor"
  description = "Zero egress - the executor has no legitimate reason to make any outbound connection"
  vpc_id      = aws_vpc.grading.id

  # Deliberately no ingress or egress blocks at all. Lambda's VPC networking
  # model (the Hyperplane ENI, since 2019) doesn't require outbound access
  # for invocation or CloudWatch Logs delivery to work - both happen over an
  # AWS-managed path outside this security group's rules. So a fully empty
  # security group is not just safe here, it's the most locked-down option
  # available, not a compromise.
}
