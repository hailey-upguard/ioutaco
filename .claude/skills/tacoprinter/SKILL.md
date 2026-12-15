---
name: tacoprinter
description: Spend all of today's leftover tacos (plus Saturday's and Sunday's on a Friday) on a fixed list of people, round robin. Arguments are the people, as Slack user IDs, @handles or names. Use when asked to run tacoprinter or empty out leftover tacos. Pass "status" as well for a dry run that schedules nothing.
---

# tacoprinter

Whatever is left of each day's budget goes round robin to the people given as arguments, posted top-level in #celebrate. Doesn't touch IOUs; that's `/ioutaco`. To do both, run `/ioutaco` first, then `/tacoprinter`, in the same session. It misses reactions that `/tacoreactor` added in the same session and would overspend, so run `/tacoreactor` after it, not before.

Uses `../ioutaco/allocate.py` (path relative to this file).

## Steps

1. **People.** Resolve each argument (other than `status` and `tz=...`, which works as in ioutaco) to a Slack user ID with the user search tool. Keep the order given. If any can't be resolved to exactly one person, stop and say which.
2. **Channel.** Find the #celebrate channel ID with the channel search tool.
3. **Who, when, used today.** Do ioutaco's steps 1 and 4 (see `../ioutaco/SKILL.md`).
4. **Already scheduled.** If `/ioutaco` ran earlier in this session (or dry-ran, when this is a dry run too), total its `payments` tacos by the date of `post_at` (in `tz`) into `reserved`. Those messages haven't posted yet, so they aren't in today's count.
5. **Plan.** Pipe this JSON to `python3 ../ioutaco/allocate.py`:
   ```json
   {
     "me": "U...",
     "tz": "<tz>",
     "ious": [],
     "today_messages": ["..."],
     "today_reactions": [{ "author": "U...", "text": "..." }],
     "printer": ["U...", "U..."],
     "printer_channel": "C...",
     "reserved": { "YYYY-MM-DD": 0 }
   }
   ```
   Do not edit the plan.
6. If `status` was passed, print the plan and stop.
7. Schedule every entry in `payments` with the Slack schedule message tool (`channel_id`, `post_at`, `message`). Stop on the first failure and report the rest as not scheduled.
8. Report one line per payment (name, tacos, local time).

## Rules (enforced by allocate.py)

- The rest of the day's 5 goes one taco at a time round robin over the list, one message per person. The rotation starts at a different person each day.
- Fridays also fill Saturday and Sunday (10:00), 5 tacos each.
