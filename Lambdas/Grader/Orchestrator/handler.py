"""
Orchestrator Lambda
Trigger: API Gateway (POST /submit), behind the student Cognito JWT authorizer
(see student_api.tf). Student identity comes from the verified 'sub' claim on
the JWT - never from the request body, which proves nothing about who's
actually calling.

This Lambda holds every real permission in the grading pipeline: reading
today's challenge, invoking the Executor, writing submission results and
leaderboard entries. It never executes untrusted code itself - that's the
Executor's job, and only the Executor's.

Env vars required:
  CHALLENGES_TABLE       - DynamoDB table name (challenges + submissions + leaderboard)
  EXECUTOR_FUNCTION_NAME - name of the Executor Lambda to invoke
"""

import json
import os
import re
import time
from datetime import datetime, timezone
from decimal import Decimal
from zoneinfo import ZoneInfo

import boto3
from boto3.dynamodb.conditions import Key

TABLE_NAME = os.environ["CHALLENGES_TABLE"]
EXECUTOR_FUNCTION_NAME = os.environ["EXECUTOR_FUNCTION_NAME"]
FUNCTION_NAME_RE = re.compile(r"^def\s+([a-zA-Z_][a-zA-Z0-9_]*)\s*\(")
TZ = ZoneInfo("America/New_York")

dynamodb = boto3.resource("dynamodb")
table = dynamodb.Table(TABLE_NAME)
lambda_client = boto3.client("lambda")


def _response(status, body):
    return {"statusCode": status, "headers": {"content-type": "application/json"}, "body": json.dumps(body, default=str)}


def _extract_function_name(function_signature):
    match = FUNCTION_NAME_RE.match(function_signature.strip())
    if not match:
        raise ValueError(f"Could not parse function name from signature: {function_signature}")
    return match.group(1)


def _decimal_to_native(obj):
    """DynamoDB returns numbers as Decimal, which json.dumps can't serialize.
    Convert whole-number Decimals to int, everything else to float, recursively."""
    if isinstance(obj, Decimal):
        return int(obj) if obj == obj.to_integral_value() else float(obj)
    if isinstance(obj, list):
        return [_decimal_to_native(v) for v in obj]
    if isinstance(obj, dict):
        return {k: _decimal_to_native(v) for k, v in obj.items()}
    return obj


def _native_to_decimal(obj):
    """Reverse direction - DynamoDB's boto3 resource rejects native Python
    floats outright, so anything we write back needs floats converted first."""
    if isinstance(obj, float):
        return Decimal(str(obj))
    if isinstance(obj, list):
        return [_native_to_decimal(v) for v in obj]
    if isinstance(obj, dict):
        return {k: _native_to_decimal(v) for k, v in obj.items()}
    return obj


def _student_identity(event):
    """
    API Gateway's JWT authorizer verifies the Cognito token before this
    Lambda ever runs, then attaches the decoded claims here. 'sub' is the
    stable, unique Cognito user ID - that's the actual student_id. Email
    comes along for display purposes (e.g. on the leaderboard).

    This is deliberately NOT read from the request body. A value in the
    body is just something the client typed - it proves nothing. A claim
    here already passed signature verification against the student Cognito
    pool, which is the entire reason the authorizer exists.
    """
    claims = event["requestContext"]["authorizer"]["jwt"]["claims"]
    return claims["sub"], claims.get("email")


def handler(event, context):
    method = event["requestContext"]["http"]["method"]
    path = event["rawPath"]

    try:
        student_id, student_email = _student_identity(event)
    except KeyError:
        return _response(401, {"error": "no verified identity on this request"})

    if method == "GET" and path == "/challenge":
        return _handle_get_challenge()
    if method == "GET" and path == "/leaderboard":
        return _handle_get_leaderboard()
    if method == "POST" and path == "/submit":
        body = json.loads(event.get("body") or "{}")
        return _handle_submit(student_id, student_email, body.get("code"))

    return _response(404, {"error": "not found"})


def _handle_get_challenge():
    """
    Returns today's live challenge for display - but only the first 2 test
    cases, as visible examples. The rest stay server-side, used only inside
    _handle_submit for grading. Showing every test case up front would let
    students hardcode expected outputs instead of solving the problem.
    """
    today = datetime.now(timezone.utc).date().isoformat()
    challenge_resp = table.get_item(Key={"pk": "CHALLENGE", "sk": today})
    challenge = challenge_resp.get("Item")

    if not challenge or challenge.get("status") != "live":
        return _response(404, {"error": "no live challenge today"})

    example_cases = _decimal_to_native(challenge.get("test_cases", [])[:2])

    return _response(200, {
        "release_date": challenge["release_date"],
        "title": challenge["title"],
        "description": challenge["description"],
        "function_signature": challenge["function_signature"],
        "difficulty": challenge["difficulty"],
        "day_number": _decimal_to_native(challenge.get("day_number")),
        "total_days": _decimal_to_native(challenge.get("total_days")),
        "example_test_cases": example_cases,
    })


def _handle_get_leaderboard():
    """Overall leaderboard, tracking total challenges solved and cumulative runtime.
    Sorted by challenges solved DESC, then total runtime ASC."""
    resp = table.query(
        KeyConditionExpression=Key("pk").eq("LEADERBOARD#TOTAL")
    )
    entries = _decimal_to_native(resp.get("Items", []))
    # Sort by challenges_solved DESC, then total_runtime_seconds ASC
    entries.sort(key=lambda e: (-e.get("challenges_solved", 0), e.get("total_runtime_seconds", 0)))

    return _response(200, {
        "leaderboard": [
            {
                "student_email": e.get("student_email"),
                "challenges_solved": e.get("challenges_solved", 0),
                "total_runtime_seconds": e.get("total_runtime_seconds", 0)
            }
            for e in entries
        ],
    })


def _handle_submit(student_id, student_email, code):
    if not code:
        return _response(400, {"error": "code is required"})

    today = datetime.now(TZ).date().isoformat()
    challenge_resp = table.get_item(Key={"pk": "CHALLENGE", "sk": today})
    challenge = challenge_resp.get("Item")

    if not challenge or challenge.get("status") != "live":
        return _response(404, {"error": "no live challenge today"})

    try:
        function_name = _extract_function_name(challenge["function_signature"])
    except ValueError as e:
        return _response(500, {"error": str(e)})

    invoke_payload = {
        "code": code,
        "test_cases": _decimal_to_native(challenge["test_cases"]),
        "function_name": function_name,
        "per_case_timeout_seconds": 3,
    }

    invoke_resp = lambda_client.invoke(
        FunctionName=EXECUTOR_FUNCTION_NAME,
        InvocationType="RequestResponse",
        Payload=json.dumps(invoke_payload).encode("utf-8"),
    )
    payload = json.loads(invoke_resp["Payload"].read())

    if invoke_resp.get("FunctionError"):
        return _response(500, {"error": "executor crashed", "detail": payload})

    if not payload.get("accepted"):
        return _response(422, {"error": "submission rejected", "reason": payload.get("rejection_reason")})

    results = payload["results"]
    passed_count = sum(1 for r in results if r["passed"])
    total_count = len(results)
    all_passed = passed_count == total_count
    total_runtime = sum(r["elapsed_seconds"] for r in results)

    submission_id = f"{student_id}#{int(time.time() * 1000)}"
    table.put_item(
        Item=_native_to_decimal({
            "pk": f"SUBMISSION#{today}",
            "sk": submission_id,
            "student_id": student_id,
            "student_email": student_email,
            "release_date": today,
            "passed_count": passed_count,
            "total_count": total_count,
            "all_passed": all_passed,
            "total_runtime_seconds": total_runtime,
            "submitted_at": datetime.now(timezone.utc).isoformat(),
        })
    )

    if all_passed:
        _update_leaderboard(today, student_id, student_email, total_runtime)

    return _response(200, {
        "passed_count": passed_count,
        "total_count": total_count,
        "all_passed": all_passed,
        "total_runtime_seconds": total_runtime,
        "results": results,
    })


def _update_leaderboard(release_date, student_id, student_email, total_runtime):
    """
    Updates the student's aggregate score and checks if they improved their
    time for the specific challenge.
    """
    new_time = Decimal(str(round(total_runtime, 6)))
    now = datetime.now(timezone.utc).isoformat()

    # 1. Update/Create the per-challenge record to see if this is a first-time solve
    try:
        table.update_item(
            Key={"pk": f"CHALLENGE_SOLVE#{release_date}", "sk": student_id},
            UpdateExpression="SET best_runtime_seconds = :new, student_email = :email, updated_at = :now",
            ConditionExpression="attribute_not_exists(best_runtime_seconds)",
            ExpressionAttributeValues={
                ":new": new_time,
                ":email": student_email,
                ":now": now,
            },
        )
        # If we get here, it's the FIRST time they've solved this challenge.
        # Increment their total challenges_solved.
        table.update_item(
            Key={"pk": "LEADERBOARD#TOTAL", "sk": student_id},
            UpdateExpression="ADD challenges_solved :one, total_runtime_seconds :new SET student_email = :email, updated_at = :now",
            ExpressionAttributeValues={
                ":one": Decimal("1"),
                ":new": new_time,
                ":email": student_email,
                ":now": now,
            }
        )
    except dynamodb.meta.client.exceptions.ConditionalCheckFailedException:
        # They've solved it before. Check if this run is faster.
        resp = table.get_item(Key={"pk": f"CHALLENGE_SOLVE#{release_date}", "sk": student_id})
        old_best = resp.get("Item", {}).get("best_runtime_seconds", Decimal("999999"))

        if new_time < old_best:
            diff = old_best - new_time
            # Update per-challenge best
            table.update_item(
                Key={"pk": f"CHALLENGE_SOLVE#{release_date}", "sk": student_id},
                UpdateExpression="SET best_runtime_seconds = :new, updated_at = :now",
                ExpressionAttributeValues={":new": new_time, ":now": now}
            )
            # Update total runtime (subtract the improvement)
            table.update_item(
                Key={"pk": "LEADERBOARD#TOTAL", "sk": student_id},
                UpdateExpression="SET total_runtime_seconds = total_runtime_seconds - :diff, updated_at = :now",
                ExpressionAttributeValues={":diff": diff, ":now": now}
            )
