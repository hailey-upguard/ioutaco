#!/usr/bin/env python3
"""Plan :iou-taco: repayments.

  allocate.py --dates [TZ]   print today's date and the Slack `after:` date for the lookback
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
LOOKBACK_DAYS = 14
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


def zone(data):
    return ZoneInfo(data["tz"]) if data.get("tz") else TZ


def local_date(ts, tz):
    return datetime.fromtimestamp(float(ts), tz).date()


def dates(now, tz=TZ):
    today = datetime.fromtimestamp(now, tz).date()
    # Slack's after: is exclusive, so go one day further back.
    return {"today": today.isoformat(), "after": (today - timedelta(days=LOOKBACK_DAYS + 1)).isoformat()}


def debts(data):
    me = data["me"]
    tz = zone(data)
    cutoff = date.fromisoformat(dates(data["now"], tz)["today"]) - timedelta(days=LOOKBACK_DAYS)

    # Group IOUs by (thread, recipient) so payments in a thread are credited oldest IOU first.
    groups = {}
    replies = {}
    skipped = []
    for iou in data["ious"]:
        if local_date(iou["ts"], tz) < cutoff:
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


def allowance(data):
    """Tacos per day: 5 for most people, 10 for managers."""
    return int(data.get("allowance") or ALLOWANCE)


def days(now, used_today, reserved, tz, per_day=ALLOWANCE):
    """reserved maps ISO date -> tacos already scheduled by hand for that day (the connector can't see them)."""
    local = datetime.fromtimestamp(now, tz)
    out = [{"date": local.date(), "budget": per_day - used_today, "post_at": int(now) + POST_DELAY_SECONDS}]
    if local.weekday() == 4:  # Friday: also spend Saturday's and Sunday's allowance
        for offset in (1, 2):
            d = local.date() + timedelta(days=offset)
            at = datetime(d.year, d.month, d.day, WEEKEND_POST_HOUR, tzinfo=tz)
            out.append({"date": d, "budget": per_day, "post_at": int(at.timestamp())})
    for day in out:
        day["budget"] = max(0, day["budget"] - reserved.get(day["date"].isoformat(), 0))
    return out


def last_given(data):
    """User -> ts of the latest :taco: the user gave them, from data["given"] (the user's :taco: messages)."""
    last = {}
    for msg in data.get("given", []):
        if TACO.search(msg["text"]):
            for user in mentions(msg["text"], data["me"]):
                last[user] = max(last.get(user, 0), float(msg["ts"]))
    return last


def printer(data, day, budget, last):
    """Spread what's left of a day's budget round robin over data["printer"], one message per person.

    Whoever least recently got a taco from the user goes first; never counts as least recent.
    Ties follow the list, starting where the rotation would be after full days of the allowance,
    so it still moves on daily without history. Updates `last` with what it plans.
    """
    users = [u for u in data.get("printer", []) if u != data["me"]]
    if not users or budget <= 0:
        return []
    start = day["date"].toordinal() * allowance(data)
    users = sorted(users, key=lambda u: (last.get(u, 0), (users.index(u) - start) % len(users)))
    counts = {}
    for i in range(budget):
        user = users[i % len(users)]
        counts[user] = counts.get(user, 0) + 1
        last[user] = day["post_at"] + i * 0.001  # later tacos count as more recent
    return [{
        "channel": data["printer_channel"],
        "thread_ts": None,
        "user": user,
        "tacos": n,
        "post_at": day["post_at"],
        "post_at_local": datetime.fromtimestamp(day["post_at"], zone(data)).strftime("%a %d %b %H:%M"),
        "message": "<@%s> %s" % (user, ":taco:" * n),
    } for user, n in counts.items()]


def plan(data):
    me = data["me"]
    tz = zone(data)
    used = sum(tacos_given(t, me) for t in data.get("today_messages", []))
    used += sum(1 for author in data.get("today_reactions", []) if author != me)
    pending, skipped = debts(data)
    for d in pending:
        d["blocks"] = blocks(d["owed"], allowance(data))

    last = last_given(data)
    payments = []
    for day in days(data["now"], used, data.get("reserved", {}), tz, allowance(data)):
        budget = day["budget"]
        for d in pending:
            if d["blocks"] and d["blocks"][0] <= budget:
                n = d["blocks"].pop(0)
                budget -= n
                last[d["user"]] = day["post_at"] - 1
                payments.append({
                    "channel": d["channel"],
                    "thread_ts": d["thread_ts"],
                    "user": d["user"],
                    "tacos": n,
                    "post_at": day["post_at"],
                    "post_at_local": datetime.fromtimestamp(day["post_at"], tz).strftime("%a %d %b %H:%M"),
                    "message": "<@%s> %s paying off my IOU" % (d["user"], ":taco:" * n),
                })
        payments += printer(data, day, budget, last)

    unpaid = [
        {"channel": d["channel"], "thread_ts": d["thread_ts"], "user": d["user"], "owed": sum(d["blocks"])}
        for d in pending if d["blocks"]
    ]
    return {
        "today": dates(data["now"], tz)["today"],
        "used_today": used,
        "left_today": max(0, allowance(data) - used),
        "payments": payments,
        "unpaid_after_plan": unpaid,
        "skipped": skipped,
    }


def main():
    if sys.argv[1:2] == ["--dates"]:
        tz = ZoneInfo(sys.argv[2]) if len(sys.argv) > 2 else TZ
        print(json.dumps(dates(time.time(), tz)))
        return
    data = json.load(sys.stdin)
    data.setdefault("now", time.time())
    print(json.dumps(plan(data), indent=2))


if __name__ == "__main__":
    main()
