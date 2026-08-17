"""
Generator Lambda
Trigger: EventBridge Scheduler, once daily (e.g. 8:00 AM ET)
Job: ask Claude for a coding challenge, validate it, store it as pending_review
      for tomorrow's release_date.

Env vars required:
  CHALLENGES_TABLE    - DynamoDB table name
  ANTHROPIC_KEY_PARAM - SSM parameter name holding the Anthropic API key (SecureString)
  COURSE_START_DATE   - ISO date (YYYY-MM-DD) the challenge series begins, e.g. "2026-08-24"
  ALERT_TOPIC_ARN     - (optional) SNS topic for status alerts
  MODEL               - (optional) defaults to Haiku for cost
  COURSE_LENGTH_DAYS  - (optional) defaults to 21
"""

import json
import os
import urllib.request
from datetime import date, datetime, timedelta, timezone

import boto3
from boto3.dynamodb.conditions import Key

TABLE_NAME = os.environ["CHALLENGES_TABLE"]
KEY_PARAM = os.environ["ANTHROPIC_KEY_PARAM"]
MODEL = os.environ.get("MODEL", "claude-haiku-4-5-20251001")
ALERT_TOPIC_ARN = os.environ.get("ALERT_TOPIC_ARN")
COURSE_START_DATE = date.fromisoformat(os.environ["COURSE_START_DATE"])
COURSE_LENGTH_DAYS = int(os.environ.get("COURSE_LENGTH_DAYS", "21"))
REQUIRED_FIELDS = {"title", "description", "function_signature", "test_cases", "difficulty"}

# Each tier covers roughly a third of the course. Topic guidance ramps the *kind*
# of problem, not just a difficulty label, so "medium" on day 8 doesn't feel
# identical to "medium" on day 14.
DIFFICULTY_TIERS = [
    {
        "difficulty": "easy",
        "topics": (
            "single-concept problems using variables, conditionals, basic loops, string "
            "methods, or list indexing. One clear operation, no nested logic."
        ),
    },
    {
        "difficulty": "medium",
        "topics": (
            "problems combining 2-3 concepts: functions with multiple parameters, "
            "dictionaries, nested loops, basic recursion, or simple algorithms like "
            "searching/sorting a small list."
        ),
    },
    {
        "difficulty": "hard",
        "topics": (
            "problems requiring a real algorithmic approach: multiple data structures "
            "working together, recursion with a base case that isn't trivial, "
            "efficiency tradeoffs (e.g. an O(n^2) approach that should be optimized), "
            "or classic patterns like two-pointer, sliding window, or basic dynamic "
            "programming."
        ),
    },
]

dynamodb = boto3.resource("dynamodb")
table = dynamodb.Table(TABLE_NAME)
ssm = boto3.client("ssm")
sns = boto3.client("sns") if ALERT_TOPIC_ARN else None

# Cached across warm invocations so we don't call SSM every time
_api_key_cache = None

SYSTEM_PROMPT = (
    "You are generating a daily Python coding challenge for a class of career-transitioner "
    "cybersecurity/cloud students who are intermediate Python learners. Output ONLY valid JSON, "
    "no markdown fences, no commentary. The JSON object must have exactly these keys: "
    "title (string), description (string, the problem statement), function_signature "
    "(string, e.g. 'def two_sum(nums: list[int], target: int) -> list[int]:'), "
    "test_cases (list of objects, each with 'input' (list of args) and 'expected' (the return value)), "
    "difficulty (one of 'easy', 'medium', 'hard'). Include at least 5 test cases covering normal "
    "cases and edge cases. Do not include a solution."
)


def _get_api_key():
    global _api_key_cache
    if _api_key_cache is None:
        resp = ssm.get_parameter(Name=KEY_PARAM, WithDecryption=True)
        _api_key_cache = resp["Parameter"]["Value"]
    return _api_key_cache


def _tier_for_release_date(release_date_str):
    """
    Maps a release date onto the 21-day (default) progression. Day 1 = COURSE_START_DATE.
    Dates before day 1 or after the course length clamp to the first/last tier, so a
    manual re-run or early test invoke never crashes on an out-of-range day.
    """
    release_date = date.fromisoformat(release_date_str)
    day_number = (release_date - COURSE_START_DATE).days + 1
    day_number = max(1, min(day_number, COURSE_LENGTH_DAYS))

    tier_size = COURSE_LENGTH_DAYS / len(DIFFICULTY_TIERS)
    tier_index = min(int((day_number - 1) // tier_size), len(DIFFICULTY_TIERS) - 1)
    position_in_tier = ((day_number - 1) % tier_size) / tier_size  # 0.0 (start) -> ~1.0 (end)

    return {
        "day_number": day_number,
        "total_days": COURSE_LENGTH_DAYS,
        "tier": DIFFICULTY_TIERS[tier_index],
        "position_in_tier": position_in_tier,
    }


def _build_user_prompt(tier_info, avoid_titles):
    difficulty = tier_info["tier"]["difficulty"]
    topics = tier_info["tier"]["topics"]
    day_number = tier_info["day_number"]
    total_days = tier_info["total_days"]

    if tier_info["position_in_tier"] < 0.4:
        lean = "Lean toward the simpler end of this tier since it's early in this difficulty band."
    elif tier_info["position_in_tier"] > 0.7:
        lean = "Lean toward the more challenging end of this tier since it's late in this difficulty band."
    else:
        lean = "Aim for the middle of this tier's range."

    avoid_clause = ""
    if avoid_titles:
        avoid_clause = (
            " Avoid repeating the theme or title of these recent challenges: "
            + ", ".join(avoid_titles)
            + "."
        )

    return (
        f"This is day {day_number} of {total_days} in a daily challenge series for students "
        f"learning Python. Today's difficulty tier is '{difficulty}': {topics} {lean} "
        f"Generate one challenge for today, with the 'difficulty' field set to '{difficulty}'."
        f"{avoid_clause} Return only the JSON object."
    )


def _call_claude(prompt):
    body = json.dumps(
        {
            "model": MODEL,
            "max_tokens": 1500,
            "system": SYSTEM_PROMPT,
            "messages": [{"role": "user", "content": prompt}],
        }
    ).encode("utf-8")

    req = urllib.request.Request(
        "https://api.anthropic.com/v1/messages",
        data=body,
        method="POST",
        headers={
            "content-type": "application/json",
            "x-api-key": _get_api_key(),
            "anthropic-version": "2023-06-01",
        },
    )
    with urllib.request.urlopen(req, timeout=25) as resp:
        payload = json.loads(resp.read())

    text_blocks = [b["text"] for b in payload.get("content", []) if b.get("type") == "text"]
    if not text_blocks:
        raise ValueError(f"No text content in Claude response: {payload}")
    return "".join(text_blocks)


def _parse_challenge(raw_text):
    cleaned = raw_text.strip()
    if cleaned.startswith("```"):
        cleaned = cleaned.strip("`")
        if cleaned.lower().startswith("json"):
            cleaned = cleaned[4:]
    cleaned = cleaned.strip()

    challenge = json.loads(cleaned)  # raises if not valid JSON

    missing = REQUIRED_FIELDS - challenge.keys()
    if missing:
        raise ValueError(f"Generated challenge missing fields: {missing}")

    if not isinstance(challenge["test_cases"], list) or len(challenge["test_cases"]) < 3:
        raise ValueError("Generated challenge needs at least 3 test cases")

    if challenge["difficulty"] not in {"easy", "medium", "hard"}:
        raise ValueError(f"Invalid difficulty: {challenge['difficulty']}")

    return challenge


def _recent_titles(limit=7):
    """Pull recent titles so we can ask the model to avoid repeats. Best-effort only."""
    try:
        resp = table.query(
            KeyConditionExpression=Key("pk").eq("CHALLENGE"),
            ScanIndexForward=False,
            Limit=limit,
        )
        return [item["title"] for item in resp.get("Items", []) if "title" in item]
    except Exception:
        return []


def _alert(message):
    if sns:
        sns.publish(TopicArn=ALERT_TOPIC_ARN, Subject="Daily challenge bot", Message=message)


def handler(event, context):
    release_date = event.get("release_date") or (
        datetime.now(timezone.utc).date() + timedelta(days=1)
    ).isoformat()
    tier_info = _tier_for_release_date(release_date)

    try:
        prompt = _build_user_prompt(tier_info, _recent_titles())
        raw = _call_claude(prompt)
        challenge = _parse_challenge(raw)
    except Exception as exc:
        _alert(f"Challenge generation FAILED for {release_date}: {exc}")
        raise

    item = {
        "pk": "CHALLENGE",
        "sk": release_date,
        "release_date": release_date,
        "status": "pending_review",
        "created_at": datetime.now(timezone.utc).isoformat(),
        "day_number": tier_info["day_number"],
        "total_days": tier_info["total_days"],
        **challenge,
    }

    # Don't clobber a challenge that's already been reviewed/approved for this date
    table.put_item(
        Item=item,
        ConditionExpression="attribute_not_exists(sk) OR #s = :pending",
        ExpressionAttributeNames={"#s": "status"},
        ExpressionAttributeValues={":pending": "pending_review"},
    )

    _alert(f"New challenge ready for review: '{challenge['title']}' (release {release_date}). Review by 1:30pm.")
    return {"statusCode": 200, "body": json.dumps({"release_date": release_date, "title": challenge["title"]})}