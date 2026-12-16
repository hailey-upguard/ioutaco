#!/usr/bin/env python3
"""Plan :iou-taco: repayments, tacoprinter messages and tacoreactor reactions.

  allocate.py --dates [TZ]   print today's date and the Slack `after:` dates for each search window
  allocate.py           read the collected Slack data as JSON on stdin, print a plan
"""
import json
import random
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
CANDIDATE_DAYS = 2
CANDIDATE_WORKDAYS = 2
RECENT_DAYS = 5

MENTION = re.compile(r"<@([UW][A-Z0-9]+)(?:\|[^>]*)?>")
TACO = re.compile(r":taco:")
IOU_TACO = re.compile(r":iou-taco:")


def mentions(text, me):
    out = []
    for user in MENTION.findall(text):
        if user != me and user not in out:
            out.append(user)
    return out


def message_tacos(text, me):
    """Return the tacos a message gives each mentioned user: one per :taco: in it."""
    count = len(TACO.findall(text))
    return {user: count for user in mentions(text, me)}


def reaction_recipients(message, me):
    """Return the users a :taco: reaction on message gives one taco each.

    That is everyone it mentions except me, or its author if it mentions nobody at all. A message that mentions only
    me gives nobody a taco.
    """
    if MENTION.search(message["text"]):
        return mentions(message["text"], me)
    return [message["author"]] if message["author"] != me else []


def used_today(data):
    """Tacos already given today, from today's :taco: messages and :taco: reactions."""
    me = data["me"]
    from_messages = sum(sum(message_tacos(text, me).values()) for text in data.get("today_messages", []))
    from_reactions = sum(len(reaction_recipients(message, me)) for message in data.get("today_reactions", []))
    return from_messages + from_reactions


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


def slack_after(first_day):
    """Return the Slack after: date for a window that starts on first_day.

    Slack's after: is exclusive, so go one day further back.
    """
    return (first_day - timedelta(days=1)).isoformat()


def workdays(start, end):
    """Count the days from Monday to Friday between start and end, both included."""
    return sum(1 for offset in range((end - start).days + 1) if (start + timedelta(days=offset)).weekday() < 5)


def candidate_start(today):
    """First day of the tacoreactor window: CANDIDATE_DAYS back, further while it has fewer than CANDIDATE_WORKDAYS."""
    start = today - timedelta(days=CANDIDATE_DAYS - 1)
    while workdays(start, today) < CANDIDATE_WORKDAYS:
        start -= timedelta(days=1)
    return start


def dates(now, tz=TZ):
    """Return today's date and the Slack after: dates for the IOU, candidate and recent windows."""
    today = datetime.fromtimestamp(now, tz).date()
    return {
        "today": today.isoformat(),
        "after": slack_after(today - timedelta(days=LOOKBACK_DAYS)),
        "candidates_after": slack_after(candidate_start(today)),
        "recent_after": slack_after(today - timedelta(days=RECENT_DAYS - 1)),
    }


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


def days(now, used, reserved, tz, per_day=ALLOWANCE):
    """reserved maps ISO date -> tacos already scheduled by hand for that day (the connector can't see them)."""
    local = datetime.fromtimestamp(now, tz)
    out = [{"date": local.date(), "budget": per_day - used, "post_at": int(now) + POST_DELAY_SECONDS}]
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


def printer(data, day, last):
    """Spread what's left of a day's budget round robin over data["printer"], one message per person.

    Whoever least recently got a taco from the user goes first; never counts as least recent.
    Ties follow the list, starting where the rotation would be after full days of the allowance,
    so it still moves on daily without history. Updates `last` with what it plans.
    """
    users = [u for u in data.get("printer", []) if u != data["me"]]
    if not users or day["budget"] <= 0:
        return []
    start = day["date"].toordinal() * allowance(data)
    users = sorted(users, key=lambda u: (last.get(u, 0), (users.index(u) - start) % len(users)))
    counts = {}
    for i in range(day["budget"]):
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


def recent_tacos(data):
    """Count the tacos each user got from my recent :taco: messages and :taco: reactions."""
    me = data["me"]
    counts = {}
    for text in data.get("recent_messages", []):
        for user, tacos in message_tacos(text, me).items():
            counts[user] = counts.get(user, 0) + tacos
    for message in data.get("recent_reactions", []):
        for user in reaction_recipients(message, me):
            counts[user] = counts.get(user, 0) + 1
    return counts


def eligible_messages(data):
    """Return others' candidates whose reaction recipients are all on data["reactor"] and that I haven't reacted to.

    Each comes with its recipients. Sorted by (channel, ts) and deduplicated, so Slack's result order doesn't matter.
    """
    me = data["me"]
    people = set(data.get("reactor", []))
    reacted = {(message["channel"], message["ts"]) for message in data.get("recent_reactions", [])}
    by_key = {}
    for message in data.get("candidates", []):
        key = (message["channel"], message["ts"])
        recipients = reaction_recipients(message, me)
        if message["author"] != me and recipients and set(recipients) <= people and key not in reacted:
            by_key[key] = dict(message, recipients=recipients)
    return [by_key[key] for key in sorted(by_key, key=lambda key: (key[0], float(key[1])))]


def walk_order(data, seeded_random):
    """Return the data["reactor"] people other than me, fewest recent tacos first, ties in seeded random order."""
    people = sorted({user for user in data.get("reactor", []) if user != data["me"]})
    recent_counts = recent_tacos(data)
    # A stable sort after a shuffle puts people with equal counts in random order.
    seeded_random.shuffle(people)
    people.sort(key=lambda user: recent_counts.get(user, 0))
    return people


def reactor(data, day, people, seeded_random):
    """Pick :taco: reactions within day["budget"], walking people in order, at most one taco per person.

    seeded_random is the generator walk_order used for people, so the message choices follow on from the same seed.
    """
    messages = eligible_messages(data)
    budget = day["budget"]
    given_this_run = set()
    reactions = []
    for person in people:
        if budget <= 0:
            break
        if person in given_this_run:
            continue
        options = [
            message for message in messages
            if person in message["recipients"] and not given_this_run & set(message["recipients"])
            and len(message["recipients"]) <= budget
        ]
        if not options:
            continue
        picked = seeded_random.choice(options)
        given_this_run.update(picked["recipients"])
        budget -= len(picked["recipients"])
        reactions.append({
            "channel": picked["channel"],
            "ts": picked["ts"],
            "author": picked["author"],
            "permalink": picked.get("permalink"),
            "users": picked["recipients"],
            "tacos": len(picked["recipients"]),
            "posted_local": datetime.fromtimestamp(float(picked["ts"]), zone(data)).strftime("%a %d %b %H:%M"),
        })
    return reactions


def plan(data):
    """Plan IOU payments, printer messages and today's reactions from the collected Slack data."""
    tz = zone(data)
    used = used_today(data)
    pending, skipped = debts(data)
    for d in pending:
        d["blocks"] = blocks(d["owed"], allowance(data))

    last = last_given(data)
    payments = []
    schedule = days(data["now"], used, data.get("reserved", {}), tz, allowance(data))
    for day in schedule:
        for d in pending:
            if d["blocks"] and d["blocks"][0] <= day["budget"]:
                n = d["blocks"].pop(0)
                day["budget"] -= n
                last[d["user"]] = day["post_at"] - 1
                payments.append({
                    "channel": d["channel"],
                    "thread_ts": d["thread_ts"],
                    "user": d["user"],
                    "tacos": n,
                    "post_at": day["post_at"],
                    "post_at_local": datetime.fromtimestamp(day["post_at"], tz).strftime("%a %d %b %H:%M"),
                    "message": "<@%s> %s" % (d["user"], ":taco:" * n),
                })
        printed = printer(data, day, last)
        day["budget"] -= sum(payment["tacos"] for payment in printed)
        payments += printed

    # Reactions can't be scheduled, so only today's budget goes to them.
    today = schedule[0]
    # Seeded by the user and the day, so reruns on the same day give the same order and choices.
    seeded_random = random.Random("%s:%s" % (data["me"], today["date"].isoformat()))
    reactor_order = walk_order(data, seeded_random)
    reactions = reactor(data, today, reactor_order, seeded_random)

    unpaid = [
        {"channel": d["channel"], "thread_ts": d["thread_ts"], "user": d["user"], "owed": sum(d["blocks"])}
        for d in pending if d["blocks"]
    ]
    return {
        "today": dates(data["now"], tz)["today"],
        "used_today": used,
        "left_today": max(0, allowance(data) - used),
        "payments": payments,
        "reactions": reactions,
        "reactor_order": reactor_order,
        "unspent_today": today["budget"] - sum(reaction["tacos"] for reaction in reactions),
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
