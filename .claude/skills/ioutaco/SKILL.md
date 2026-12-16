---
name: ioutaco
description: Pay back :iou-taco: IOUs from #celebrate with :taco: thread replies, using whatever is left of today's tacos (plus Saturday's and Sunday's when run on a Friday). Use when asked to pay taco IOUs, run ioutaco, or check what tacos are owed. Pass "status" for a dry run that schedules nothing.
---

# ioutaco

Runs as the user through their Slack connector. Meant to run once at 5:30pm in the user's timezone, Monday to Friday, or every day when the same task also runs `/tacoreactor`.
`allocate.py` (next to this file) does all the counting; you only collect Slack data and schedule messages.

Arguments, in any order:

- `status`: do steps 1-5 and print the plan. Do not schedule anything.
- `tz=<IANA timezone>`, e.g. `tz=Europe/Dublin`: the user's timezone. Default `Australia/Sydney`.
- `tacos=<n>`, e.g. `tacos=10`: how many tacos the user gets per day. Default 5.

## Steps

1. **Who and when.** Get the user's Slack ID (the search tool's description states it; otherwise read the user's own profile). Run `python3 <this dir>/allocate.py --dates <tz>` for `today` and `after`.

2. **IOUs.** Search with `keywords: [":iou-taco:"]`, `filters: "from:<@ME> in:#celebrate after:<after>"`, the detailed format, `include_context: false`, every page. For each result keep:

   - `channel`: the channel ID
   - `ts`: the Message_ts
   - `thread_ts`: the `thread_ts=` value in the permalink if there is one (the IOU is itself a thread reply), else null
   - `text`: the message text exactly as returned, `<@U...|Name>` mentions included

3. **Threads.** For each distinct (channel, thread_ts or ts), read the thread with the detailed format and every page. Attach every message in it to each of that thread's IOUs as `thread_replies: [{user, ts, text}]` (user ID, not name).

4. **Used today.** Search with `keywords: [":taco:"]`, `filters: "from:<@ME> on:<today>"` across all channels, detailed, `include_context: false`, every page. Collect the texts as `today_messages`. Then search with no keywords and `filters: "hasmy::taco: on:<today>"` the same way and collect each result as `{author, text}` (author user ID, text exactly as returned) in `today_reactions`.

5. **Plan.** Pipe this JSON to `python3 <this dir>/allocate.py`:

   ```json
   {"me": "U...", "tz": "<tz>", "allowance": <tacos>, "ious": [...], "today_messages": ["..."], "today_reactions": [{"author": "U...", "text": "..."}]}
   ```

   Do not edit the plan.

6. **Schedule.** For each entry in `payments`, call the Slack schedule message tool with `channel_id` = `channel`, `thread_ts` = `thread_ts`, `post_at` = `post_at`, `message` = `message`. Don't broadcast to the channel. If a call fails, stop and report the rest as not scheduled.

7. **Report.** One line per scheduled payment (recipient name, tacos, local time), then `unpaid_after_plan` and `skipped` if not empty. Keep it short.

## Rules (enforced by allocate.py)

- Only IOUs from the last 2 weeks count. Older ones are ignored, paid or not.
- What's been paid comes from the user's own `:taco:` replies in the IOU thread. Tacos given elsewhere don't count.
- The daily allowance is `tacos` (default 5). Debts up to the allowance are paid in one message, or wait. Bigger ones go in blocks of the allowance. Oldest first; a smaller debt jumps the queue if it fits.
- Today's budget is the allowance minus the tacos already given today (each `:taco:` times the number of people mentioned, plus one per person other than the user mentioned in each message the user reacted to with `:taco:`, or one for its author if it mentions nobody at all, counted on the day the reacted message was posted). On Fridays it also plans Saturday and Sunday at 10:00, a full allowance each.
- Today's payments post 3 minutes after the run, so they show up in the thread before the next run. Running twice on a Friday would double the weekend payments.
