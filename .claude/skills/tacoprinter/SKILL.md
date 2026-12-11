---
name: tacoprinter
description: Spend all of today's leftover tacos (plus Saturday's and Sunday's on a Friday) on a fixed list of people, round robin, after paying :iou-taco: IOUs first. Arguments are the people, as Slack user IDs, @handles or names. Use when asked to run tacoprinter or empty out leftover tacos. Pass "status" as well for a dry run that schedules nothing.
---

# tacoprinter

Same as ioutaco, then whatever is left of each day's budget goes round robin to the people given as arguments, posted top-level in #celebrate. Run this instead of ioutaco, not as well: both scheduled at once would overspend, since neither can see the other's scheduled messages.

Uses `../ioutaco/allocate.py` (path relative to this file).

## Steps

1. **People.** Resolve each argument (other than `status`) to a Slack user ID with the user search tool. Keep the order given. If any can't be resolved to exactly one person, stop and say which.
2. **Channel.** Find the #celebrate channel ID with the channel search tool.
3. Do ioutaco's steps 1-4 (see `../ioutaco/SKILL.md`), then pipe this JSON to `python3 ../ioutaco/allocate.py`:
   ```json
   {"me": "U...", "ious": [...], "today_messages": ["..."], "printer": ["U...", "U..."], "printer_channel": "C..."}
   ```
   Do not edit the plan.
4. If `status` was passed, print the plan and stop.
5. Schedule every entry in `payments` with the Slack schedule message tool: `channel_id`, `post_at`, `message`, and `thread_ts` only when it isn't null. Stop on the first failure and report the rest as not scheduled.
6. Report one line per payment (name, tacos, local time, IOU or printer).

## Rules (enforced by allocate.py)

- IOUs are paid first, under ioutaco's rules.
- The rest of the day's 5 goes one taco at a time round robin over the list, one message per person. The rotation starts at a different person each day.
- Fridays also fill Saturday and Sunday (10:00), 5 tacos each.
