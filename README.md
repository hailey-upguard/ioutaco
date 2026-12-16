# 🌮 ioutaco 🌮

Claude Code skill that pays back your `:iou-taco:` IOUs in #celebrate. Posts as you via your Slack connector, no Slack app needed. Runs as a Claude scheduled task in Anthropic's cloud, so your laptop doesn't need to be on.

## Quick start

Needs Claude Code and the Slack connector in claude.ai (Settings → Connectors).

```sh
git clone https://github.com/hailey-upguard/ioutaco
cd ioutaco
claude
```

Then run `/setup-ioutaco`. The setup helper checks your Slack connector, picks ioutaco, tacoprinter or tacoreactor, and creates the daily scheduled task. A task with `/tacoreactor` runs every day, weekends included, so weekend tacos get spent. To change the timezone, tacos per day or the printer's or reactor's people later, run `/update-scheduled-task`.

## What it does

Weekdays at 5:30pm in your timezone (your computer's timezone at setup), it finds your IOUs from the last 2 weeks, checks what you've already paid in each thread, and replies with `:taco:` using whatever's left of today's tacos (5, or 10 for managers; setup asks). Fridays it also spends Saturday's and Sunday's tacos (10am).

- IOUs up to a day's allowance are paid in one go; bigger ones in blocks of the allowance.
- Oldest first, but a smaller IOU jumps the queue if it fits.
- Only `:taco:` replies in the IOU's thread count as paid.
- Today's count is a best guess from Slack search (your `:taco:` messages and reactions). A reaction costs one taco per person the message mentions other than you, or one for its author if it mentions nobody at all. A reaction on a message that mentions only you costs nothing. HeyTaco has no API for tacos left, so it'll sometimes be off by a taco or two. Good enough is the goal.

## tacoprinter

`/tacoprinter @alice @bob` spends the rest of the day's tacos round robin on the people you list, posted in #celebrate. Whoever you least recently gave a taco goes first. Separate from IOUs: to do both, run them in one scheduled task as `/ioutaco, then /tacoprinter @alice @bob`. Two separate tasks would overspend, since neither sees the other's scheduled messages.

## tacoreactor

`/tacoreactor @alice @bob` spends the rest of today's tacos as `:taco:` reactions to recent #celebrate messages that mention the people you list. It never reacts to your own messages, and only picks messages where everyone mentioned is on your list. People who got the fewest tacos from you in the last 5 days go first, one taco each per run. It searches for one person's messages at a time in that order and stops once the tacos are spent. Reactions can't be scheduled, so it never spends the weekend ahead. To pay IOUs as well, run `/ioutaco, then /tacoreactor @alice @bob` in one task. Always put `/tacoreactor` last: `/ioutaco` and `/tacoprinter` miss its reactions and would overspend.

## How it works

`SKILL.md` tells Claude how to pull IOUs, threads and today's tacos from Slack. `allocate.py` does the maths and returns the messages to schedule and the reactions to add. Payments post 3 minutes after the run, so the next run sees them.

## Manual setup

`/ioutaco status` (or `/tacoprinter status @alice @bob`, `/tacoreactor status @alice @bob`) is a dry run. Without `status` it schedules or reacts for real.

To automate, run `/schedule` with repo `hailey-upguard/ioutaco`, prompt `/ioutaco`, `/tacoprinter @alice @bob`, `/tacoreactor @alice @bob`, or a combination as above, and cron `CRON_TZ=Australia/Sydney 30 17 * * 1-5` (`CRON_TZ=Australia/Sydney 30 17 * * *` if it runs `/tacoreactor`, so weekends are covered). Run it once a day only. Outside Sydney, add `tz=<timezone>` to each command (e.g. `/ioutaco tz=Europe/Dublin`) and use that timezone in `CRON_TZ=`. If you get 10 tacos a day, add `tacos=10`.

<details>
<summary>Notes for Claude</summary>

- `/ioutaco`, `/tacoprinter` and `/tacoreactor` are a public API: scheduled tasks call them with fixed prompts and always run the latest `main`. Don't change their names or arguments in a breaking way; add a v2 command instead.
- Tests: `cd .claude/skills/ioutaco && python3 -m unittest test_allocate`. Stdlib only, Python 3.9.
- Allowance, lookback, weekend post hour, post delay, and the reactor's `CANDIDATE_DAYS`, `CANDIDATE_WORKDAYS` and `RECENT_DAYS` are constants in `allocate.py`.
- Input: `{"me", "ious": [{channel, ts, thread_ts, text, thread_replies: [{user, ts, text}]}], "today_messages": [text], "today_reactions": [{author, text}]}`, optional `now`, `tz` (IANA, default Australia/Sydney) and `allowance` (tacos per day, default 5), plus `printer` (user IDs), `printer_channel` and `given` (`[{ts, text}]`, your `:taco:` messages from the lookback) for tacoprinter, `reactor` (user IDs), `candidates` (`[{channel, ts, author, text, permalink}]`, permalink optional), `recent_reactions` (`[{channel, ts, author, text}]`) and `recent_messages` (`[text]`) for tacoreactor, and `reserved` (`{date: tacos}` already scheduled, by hand or by `/ioutaco` or `/tacoprinter` earlier in the session). Output has `payments` to schedule, `reactions` to add today (with `author` and `permalink`), `reactor_order` (the order to search people in), and `unspent_today`. `--dates [tz]` prints `today` and the exclusive Slack `after:` dates: `after` for IOUs and the printer's `given`, `candidates_after` and `recent_after` for tacoreactor.
- The Slack connector can't list or edit scheduled messages; `post_at` must be 2+ minutes ahead.

</details>
