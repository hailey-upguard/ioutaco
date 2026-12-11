#!/usr/bin/env python3
"""Plan :iou-taco: repayments.

  allocate.py --dates   print today's date and the Slack `after:` date for the lookback
  allocate.py           read the collected Slack data as JSON on stdin, print a payment plan
"""
import json
import re
import sys
import time
from datetime import date, datetime, timedelta
from zoneinfo import ZoneInfo

TZ = ZoneInfo("Australia/Sydney")
ALLOWANCE = 5
LOOKBACK_DAYS = 3
WEEKEND_POST_HOUR = 10
POST_DELAY_SECONDS = 180

MENTION = re.compile(r"<@([UW][A-Z0-9]+)(?:\|[^>]*)?>")
TACO = re.compile(r":taco:")
IOU_TACO = re.compile(r":iou-taco:")


def mentions(text, me):
    out = []
    for user in MENTION.findall(text):
        if user != me and user not in out:
            out.append(user)
    return out


def tacos_given(text, me):
    """Tacos HeyTaco takes from the daily allowance: each :taco: goes to every mentioned user."""
    return len(TACO.findall(text)) * len(mentions(text, me))


def blocks(owed, size):
    out = []
    while owed > 0:
        out.append(min(size, owed))
        owed -= out[-1]
    return out


def local_date(ts):
    return datetime.fromtimestamp(float(ts), TZ).date()


def dates(now):
    today = datetime.fromtimestamp(now, TZ).date()
    # Slack's after: is exclusive, so go one day further back.
    return {"today": today.isoformat(), "after": (today - timedelta(days=LOOKBACK_DAYS + 1)).isoformat()}


def debts(data):
    me = data["me"]
    cutoff = date.fromisoformat(dates(data["now"])["today"]) - timedelta(days=LOOKBACK_DAYS)

    # Group IOUs by (thread, recipient) so payments in a thread are credited oldest IOU first.
    groups = {}
    replies = {}
    skipped = []
    for iou in data["ious"]:
        if local_date(iou["ts"]) < cutoff:
            continue
        count = len(IOU_TACO.findall(iou["text"]))
        recipients = mentions(iou["text"], me)
        if not count or not recipients:
            skipped.append({"channel": iou["channel"], "ts": iou["ts"], "reason": "no recipients or no :iou-taco:"})
            continue
        thread = (iou["channel"], iou.get("thread_ts") or iou["ts"])
        for r in iou.get("thread_replies", []):
            replies.setdefault(thread, {})[r["ts"]] = r
        for user in recipients:
            groups.setdefault(thread + (user,), []).append({"ts": iou["ts"], "owed": count})

    iou_ts = {iou["ts"] for iou in data["ious"]}
    out = []
    for (channel, thread_ts, user), items in groups.items():
        paid = 0
        for r in replies.get((channel, thread_ts), {}).values():
            if r["user"] == me and r["ts"] not in iou_ts and user in mentions(r["text"], me):
                paid += len(TACO.findall(r["text"]))
        for item in sorted(items, key=lambda i: float(i["ts"])):
            applied = min(paid, item["owed"])
            paid -= applied
            owed = item["owed"] - applied
            if owed:
                out.append({"channel": channel, "thread_ts": thread_ts, "iou_ts": item["ts"], "user": user, "owed": owed})
    out.sort(key=lambda d: (float(d["iou_ts"]), d["user"]))
    return out, skipped


def days(now, used_today, reserved):
    """reserved maps ISO date -> tacos already scheduled by hand for that day (the connector can't see them)."""
    local = datetime.fromtimestamp(now, TZ)
    out = [{"date": local.date(), "budget": ALLOWANCE - used_today, "post_at": int(now) + POST_DELAY_SECONDS}]
    if local.weekday() == 4:  # Friday: also spend Saturday's and Sunday's allowance
        for offset in (1, 2):
            d = local.date() + timedelta(days=offset)
            at = datetime(d.year, d.month, d.day, WEEKEND_POST_HOUR, tzinfo=TZ)
            out.append({"date": d, "budget": ALLOWANCE, "post_at": int(at.timestamp())})
    for day in out:
        day["budget"] = max(0, day["budget"] - reserved.get(day["date"].isoformat(), 0))
    return out


def printer(data, day, budget):
    """Spread what's left of a day's budget round robin over data["printer"], one message per person.

    Each day starts where the rotation would be after full days of ALLOWANCE, so it moves on daily without state.
    """
    users = [u for u in data.get("printer", []) if u != data["me"]]
    if not users or budget <= 0:
        return []
    start = day["date"].toordinal() * ALLOWANCE
    counts = {}
    for i in range(budget):
        user = users[(start + i) % len(users)]
        counts[user] = counts.get(user, 0) + 1
    return [{
        "channel": data["printer_channel"],
        "thread_ts": None,
        "user": user,
        "tacos": n,
        "post_at": day["post_at"],
        "post_at_local": datetime.fromtimestamp(day["post_at"], TZ).strftime("%a %d %b %H:%M"),
        "message": "<@%s> %s" % (user, ":taco:" * n),
    } for user, n in counts.items()]


def plan(data):
    me = data["me"]
    used = sum(tacos_given(t, me) for t in data.get("today_messages", []))
    used += sum(1 for author in data.get("today_reactions", []) if author != me)
    pending, skipped = debts(data)
    for d in pending:
        d["blocks"] = blocks(d["owed"], ALLOWANCE)

    payments = []
    for day in days(data["now"], used, data.get("reserved", {})):
        budget = day["budget"]
        for d in pending:
            if d["blocks"] and d["blocks"][0] <= budget:
                n = d["blocks"].pop(0)
                budget -= n
                payments.append({
                    "channel": d["channel"],
                    "thread_ts": d["thread_ts"],
                    "user": d["user"],
                    "tacos": n,
                    "post_at": day["post_at"],
                    "post_at_local": datetime.fromtimestamp(day["post_at"], TZ).strftime("%a %d %b %H:%M"),
                    "message": "<@%s> %s paying off my IOU" % (d["user"], ":taco:" * n),
                })
        payments += printer(data, day, budget)

    unpaid = [
        {"channel": d["channel"], "thread_ts": d["thread_ts"], "user": d["user"], "owed": sum(d["blocks"])}
        for d in pending if d["blocks"]
    ]
    return {
        "today": dates(data["now"])["today"],
        "used_today": used,
        "left_today": max(0, ALLOWANCE - used),
        "payments": payments,
        "unpaid_after_plan": unpaid,
        "skipped": skipped,
    }


def main():
    if sys.argv[1:] == ["--dates"]:
        print(json.dumps(dates(time.time())))
        return
    data = json.load(sys.stdin)
    data.setdefault("now", time.time())
    print(json.dumps(plan(data), indent=2))


if __name__ == "__main__":
    main()
