"""
Review Lambda
Trigger: API Gateway HTTP API, behind a Cognito authorizer restricted to your admin group.
Routes:
  GET   /pending              -> returns the oldest pending_review challenge, if any
  PATCH /challenges/{date}    -> body: {"action": "approve"}
                                  body: {"action": "edit", "title": "...", "test_cases": [...]}
                                  body: {"action": "reject"}

Env vars required:
  CHALLENGES_TABLE - DynamoDB table name
"""

import json
import os
from datetime import datetime, timezone

import boto3
from boto3.dynamodb.conditions import Attr, Key

TABLE_NAME = os.environ["CHALLENGES_TABLE"]
EDITABLE_FIELDS = {"title", "description", "function_signature", "test_cases", "difficulty"}

dynamodb = boto3.resource("dynamodb")
table = dynamodb.Table(TABLE_NAME)


def _response(status, body):
    return {
        "statusCode": status,
        "headers": {"content-type": "application/json"},
        "body": json.dumps(body, default=str),
    }


def handler(event, context):
    method = event["requestContext"]["http"]["method"]
    path = event["rawPath"]

    if method == "GET" and path == "/pending":
        return _get_pending()

    if method == "PATCH" and path.startswith("/challenges/"):
        release_date = path.rsplit("/", 1)[-1]
        body = json.loads(event.get("body") or "{}")
        return _update_challenge(release_date, body)

    return _response(404, {"error": "not found"})


def _get_pending():
    resp = table.query(
        KeyConditionExpression=Key("pk").eq("CHALLENGE"),
        FilterExpression=Attr("status").eq("pending_review"),
    )
    items = resp.get("Items", [])
    if not items:
        return _response(200, {"pending": None})

    items.sort(key=lambda i: i["release_date"])
    return _response(200, {"pending": items[0]})


def _update_challenge(release_date, body):
    action = body.get("action")

    if action == "approve":
        try:
            table.update_item(
                Key={"pk": "CHALLENGE", "sk": release_date},
                UpdateExpression="SET #s = :approved, approved_at = :now",
                ConditionExpression="#s = :pending",
                ExpressionAttributeNames={"#s": "status"},
                ExpressionAttributeValues={
                    ":approved": "approved",
                    ":pending": "pending_review",
                    ":now": datetime.now(timezone.utc).isoformat(),
                },
            )
        except dynamodb.meta.client.exceptions.ConditionalCheckFailedException:
            return _response(409, {"error": "challenge is not in pending_review state"})
        return _response(200, {"status": "approved", "release_date": release_date})

    if action == "edit":
        editable = {k: v for k, v in body.items() if k in EDITABLE_FIELDS}
        if not editable:
            return _response(400, {"error": "no editable fields provided"})

        update_expr = "SET " + ", ".join(f"#{k} = :{k}" for k in editable)
        table.update_item(
            Key={"pk": "CHALLENGE", "sk": release_date},
            UpdateExpression=update_expr,
            ExpressionAttributeNames={f"#{k}": k for k in editable},
            ExpressionAttributeValues={f":{k}": v for k, v in editable.items()},
        )
        return _response(200, {"status": "edited", "release_date": release_date, "fields": list(editable)})

    if action == "reject":
        table.update_item(
            Key={"pk": "CHALLENGE", "sk": release_date},
            UpdateExpression="SET #s = :rejected",
            ExpressionAttributeNames={"#s": "status"},
            ExpressionAttributeValues={":rejected": "rejected"},
        )
        return _response(200, {"status": "rejected", "release_date": release_date})

    return _response(400, {"error": f"unknown action '{action}'"})