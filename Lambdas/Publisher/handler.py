"""
Publisher Lambda
Trigger: EventBridge Scheduler, once daily at midnight.
Job: if today's challenge is approved, flip it to live. If nothing was approved
     in time, alert you and fall back to re-serving yesterday's challenge so the
     site never shows nothing.

Env vars required:
  CHALLENGES_TABLE - DynamoDB table name
  ALERT_TOPIC_ARN  - (optional) SNS topic for status alerts
"""

import os
from datetime import datetime, timedelta, timezone
from zoneinfo import ZoneInfo

import boto3

TABLE_NAME = os.environ["CHALLENGES_TABLE"]
ALERT_TOPIC_ARN = os.environ.get("ALERT_TOPIC_ARN")
TZ = ZoneInfo("America/New_York")

dynamodb = boto3.resource("dynamodb")
table = dynamodb.Table(TABLE_NAME)
sns = boto3.client("sns") if ALERT_TOPIC_ARN else None


def _alert(message):
    if sns:
        sns.publish(TopicArn=ALERT_TOPIC_ARN, Subject="Daily challenge bot", Message=message)


def _extend_previous(today):
    yesterday = (datetime.now(TZ).date() - timedelta(days=1)).isoformat()
    resp = table.get_item(Key={"pk": "CHALLENGE", "sk": yesterday})
    prev = resp.get("Item")

    if not prev:
        _alert(f"No challenge approved for {today}, and no previous challenge to fall back to. Site has nothing live.")
        return

    fallback = {
        **prev,
        "sk": today,
        "release_date": today,
        "status": "live",
        "extended_from": yesterday,
        "published_at": datetime.now(timezone.utc).isoformat(),
    }
    table.put_item(Item=fallback)
    _alert(f"Nothing was approved for {today} by midnight. Extended {yesterday}'s challenge ('{prev.get('title')}') to cover today.")


def handler(event, context):
    today = datetime.now(TZ).date().isoformat()
    resp = table.get_item(Key={"pk": "CHALLENGE", "sk": today})
    item = resp.get("Item")

    if not item:
        _extend_previous(today)
        return {"statusCode": 200, "body": "no challenge existed for today, fell back"}

    if item["status"] != "approved":
        _extend_previous(today)
        return {"statusCode": 200, "body": f"today's challenge was not approved (status={item['status']}), fell back"}

    table.update_item(
        Key={"pk": "CHALLENGE", "sk": today},
        UpdateExpression="SET #s = :live, published_at = :now",
        ExpressionAttributeNames={"#s": "status"},
        ExpressionAttributeValues={":live": "live", ":now": datetime.now(timezone.utc).isoformat()},
    )
    return {"statusCode": 200, "body": f"published {today}: {item.get('title')}"}