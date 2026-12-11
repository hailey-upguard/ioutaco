# 🌮 ioutaco 🌮

Claude Code skill that pays back your `:iou-taco:` IOUs in #celebrate. Posts as you via your Slack connector, no Slack app needed. Runs as a Claude scheduled task in Anthropic's cloud, so your laptop doesn't need to be on.

## Quick start

Needs Claude Code and the Slack connector in claude.ai (Settings → Connectors).

```sh
git clone https://github.com/hailey-upguard/ioutaco
cd ioutaco
claude
```

Then run `/setup-ioutaco`. The setup helper checks your Slack connector, picks ioutaco or tacoprinter, does a dry run, and creates the daily scheduled task. To change the timezone, tacos per day or the printer's people later, run `/update-scheduled-task`.

## What it does

Weekdays at 5:30pm in your timezone (your computer's timezone at setup), it finds your IOUs from the last 2 weeks, checks what you've already paid in each thread, and replies with `:taco:` using whatever's left of today's tacos (5, or 10 for managers; setup asks). Fridays it also spends Saturday's and Sunday's tacos (10am).

- IOUs up to a day's allowance are paid in one go; bigger ones in blocks of the allowance.
- Oldest first, but a smaller IOU jumps the queue if it fits.
- Only `:taco:` replies in the IOU's thread count as paid.
- Today's count is a best guess from Slack search (your `:taco:` messages and reactions). HeyTaco has no API for tacos left, so it'll sometimes be off by a taco or two. Good enough is the goal.

## tacoprinter

`/tacoprinter @alice @bob` spends the rest of the day's tacos round robin on the people you list, posted in #celebrate. Whoever you least recently gave a taco goes first. Separate from IOUs: to do both, run them in one scheduled task as `/ioutaco, then /tacoprinter @alice @bob`. Two separate tasks would overspend, since neither sees the other's scheduled messages.

## How it works

`SKILL.md` tells Claude how to pull IOUs, threads and today's tacos from Slack. `allocate.py` does the maths and returns the messages to schedule. Payments post 3 minutes after the run, so the next run sees them.

## Manual setup

`/ioutaco status` (or `/tacoprinter status @alice @bob`) is a dry run. Without `status` it schedules for real.

To automate, run `/schedule` with repo `hailey-upguard/ioutaco`, prompt `/ioutaco`, `/tacoprinter @alice @bob`, or both as above, and cron `CRON_TZ=Australia/Sydney 30 17 * * 1-5`. Run it once a day only. Outside Sydney, add `tz=<timezone>` to each command (e.g. `/ioutaco tz=Europe/Dublin`) and use that timezone in `CRON_TZ=`. If you get 10 tacos a day, add `tacos=10`.

<details>
<summary>Notes for Claude</summary>

- `/ioutaco` and `/tacoprinter` are a public API: scheduled tasks call them with fixed prompts and always run the latest `main`. Don't change their names or arguments in a breaking way; add a v2 command instead.
- Tests: `cd .claude/skills/ioutaco && python3 -m unittest test_allocate`. Stdlib only, Python 3.9.
- Allowance, lookback, weekend post hour and post delay are constants in `allocate.py`.
- Input: `{"me", "ious": [{channel, ts, thread_ts, text, thread_replies: [{user, ts, text}]}], "today_messages": [text], "today_reactions": [author user ID]}`, optional `now`, `tz` (IANA, default Australia/Sydney) and `allowance` (tacos per day, default 5), plus `printer` (user IDs), `printer_channel` and `given` (`[{ts, text}]`, your `:taco:` messages from the lookback) for tacoprinter, and `reserved` (`{date: tacos}` already scheduled, by hand or by `/ioutaco` earlier in the session). `--dates [tz]` prints `today` and the exclusive Slack `after:` date.
- The Slack connector can't list or edit scheduled messages; `post_at` must be 2+ minutes ahead.

</details>
