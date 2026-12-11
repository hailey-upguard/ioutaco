# ioutaco spec

## Purpose

Automate taco giving in Slack for people who run out of their daily tacos:

- **ioutaco** pays back `:iou-taco:` IOUs once tacos are free.
- **tacoprinter** spends leftover tacos on a chosen list of people so they aren't wasted.

The original ask was a script that replies in the IOU thread with `:taco:` the next time you have tacos, so nobody has to keep hand-scheduling messages.

## How the taco system works

- A taco bot in Slack counts `:taco:` emoji. A message that mentions people and contains N `:taco:` gives N tacos to **each** mentioned person. `@a @b :taco::taco:` costs 4.
- Most people have an allowance of 5 tacos a day; managers get 10. It applies on weekends too.
- The allowance resets daily. Assumed to be midnight in the user's timezone; not verified.
- Only exact `:taco:` counts. Lookalikes such as `:taco-wave:` or `:christmas_taco:` don't.
- `:iou-taco:` is a custom emoji and only a convention: the bot ignores it. People post `@person :iou-taco: :iou-taco:` meaning "I owe you 2 tacos". An IOU naming several people owes each of them the full count.
- Most taco and IOU traffic is in #celebrate, and both tools only post there.
- Thread replies count: a `:taco:` reply in an IOU thread that mentions the person gives them tacos. Assumed from how people use it; not verified with the bot.
- Before this tool, people repaid IOUs with new top-level messages or hand-scheduled Slack messages, not thread replies.

## Requirements

Requirements as the owner gave them:

1. **No Slack app.** Use each person's own Slack connector in Claude (claude.ai MCP) so messages post as them.
2. **Runs in Claude's cloud** as a Claude Code scheduled task (`/schedule`), so no laptop needs to be on. No GCP resources.
3. **Schedule:** once a day at 5:30pm, Monday to Friday, in the user's timezone. Setup recommends the machine's timezone and also offers Australia/Sydney, or any IANA timezone typed in. Passed to the commands as `tz=<timezone>`; without it they use Australia/Sydney.
4. **Daily budget:** at 5:30pm, spend whatever is left of that day's allowance. Passed as `tacos=<n>`; without it, 5. Setup asks, recommending 10 if the Slack profile title has "manager", "vice president", "chief" or "lead".
5. **Weekends:** the Friday run also spends Saturday's and Sunday's full allowance, scheduled for 10am.
6. **Full blocks:** an IOU to a person is paid in one message if it's no more than the allowance. Bigger ones are paid in blocks of the allowance. Never part-pay a block.
7. **Order:** oldest IOU first. A smaller later IOU may jump the queue if it fits the remaining budget.
8. **Lookback:** only IOUs from the last 2 weeks count. Older ones are ignored, paid or not. Raised from 3 days so Monday IOUs still get the Friday run's weekend tacos.
9. **Channel:** #celebrate is the only channel searched for IOUs.
10. **Already paid** means the user's own `:taco:` replies in the IOU's thread that mention that person. Fully paid IOUs are done.
11. **No double-scheduling.** Payments must not repeat what's already been scheduled.
12. **tacoprinter:** spend leftover tacos round robin, one taco at a time, over a list given up front. One top-level message per person in #celebrate. Whoever least recently got a taco from the user goes first.
13. **Separate commands:** `/ioutaco` and `/tacoprinter` are separate. They can be configured to run together in one scheduled task.
14. **Setup helper:** `/setup-ioutaco` walks a teammate through setup with a multi-select of IOUs, printer or both.
    - Rerunning it replaces the existing scheduled task, for example to add people to the printer. It never leaves an old ioutaco/tacoprinter task running: the first is updated in place, and any others are deleted, or turned off with a link to delete them if deleting isn't possible.
    - Before scheduling, Claude makes the user confirm they've deleted their hand-scheduled taco messages.
    - `/update-scheduled-task` edits the existing task in place: timezone, tacos per day, and who's on the printer (a multi-select of current people to remove, plus names typed in to add). It also asks, one question each, whether to reset anything that differs from setup's current defaults, such as the 5:30pm run time, with the reset recommended.
15. **Public repo** on the `hailey-upguard` GitHub account, so teammates can use it.
16. **No colleagues' names or Slack IDs** in the repo. Use placeholders such as `@alice @bob`.
17. **Commands are a public API.** People's scheduled tasks call `/ioutaco` and `/tacoprinter` with fixed prompts, and every run uses the latest skills from `main`. Never break a command's name or arguments. A breaking change ships as a new command (e.g. `/ioutaco-v2`), and `/setup-ioutaco` moves people over.

## Design

### Why it's mostly stateless

The Slack connector can search, read threads and channels, look up users and channels, and schedule messages. It **cannot list, edit or delete scheduled messages**, and it can't send immediately: `post_at` must be at least 2 minutes ahead and at most 120 days out. Cloud scheduled runs also don't keep local files between runs.

So each run rebuilds what's owed from Slack:

- IOUs come from a search of #celebrate.
- What's been paid comes from the user's replies in each IOU thread.
- What's been spent today comes from searching the user's `:taco:` messages for that day, anywhere in Slack, plus messages they reacted to with `:taco:` (one taco to each message's author).
- There's no HeyTaco API for tacos left today (its API only has a team leaderboard), so this is a best guess. It'll sometimes be off by a taco or two, and that's accepted.

Weekday payments are scheduled 3 minutes after the run. They've posted, and so are visible, before the next run.

### Where it can't see

- **The Friday run's weekend messages** don't post until Saturday or Sunday. The next run is Monday, by which time they've posted. Running twice on a Friday double-schedules the weekend.
- **Hand-scheduled messages** are invisible. Setup asks users to delete them. `allocate.py` takes a `reserved` input of `{date: tacos}` for anything known to be scheduled already.
- **ioutaco then tacoprinter in one session:** ioutaco's just-scheduled payments haven't posted yet. The tacoprinter skill adds them into `reserved` so they aren't counted twice.

### Round robin without state

The tacoprinter skill searches the user's `:taco:` messages from the lookback into `given`. Each day, the printer orders the list by when each person last got a `:taco:` from the user, oldest first, with people who got none first of all. IOU payments and earlier days in the same plan count too, so a Friday plan keeps rotating over the weekend.

Ties (e.g. nobody has had one) fall back to starting at index `date.toordinal() * allowance % len(list)`, the position the rotation would be at if every earlier day had spent the full allowance, so it still moves on daily.

### Components

```
.claude/skills/
  ioutaco/SKILL.md          Slack steps for IOU payback; "status" = dry run
  ioutaco/allocate.py       all counting and planning, JSON in, JSON plan out
  ioutaco/test_allocate.py  unit tests
  tacoprinter/SKILL.md      Slack steps for the printer; reuses ../ioutaco/allocate.py
  setup-ioutaco/SKILL.md    interactive setup and replace via the schedule skill
  update-scheduled-task/SKILL.md  change timezone or printer people on the existing task, in place
```

Skills live in `.claude/skills/` so a cloud scheduled task that checks out the repo picks them up with no install step.

Claude only collects Slack data and schedules messages. All the maths is in `allocate.py` (stdlib only, Python 3.9+, `zoneinfo` for the user's timezone) so it's deterministic and testable. The skills tell Claude not to edit the plan.

### allocate.py

- **`--dates`** prints `{"today", "after"}`. `after` is today minus 15 days, because Slack's `after:` is exclusive, giving a 14-day lookback.
- **Input on stdin:**
  - `me`: the user's Slack ID.
  - `ious`: a list of `{channel, ts, thread_ts, text, thread_replies: [{user, ts, text}]}`. `text` is raw Slack text with `<@U...|Name>` mentions.
  - `today_messages`: a list of the texts of today's `:taco:` messages.
  - `today_reactions`: author user IDs of messages the user reacted to with `:taco:`, from `hasmy::taco: on:<today>`. One taco each; the user's own messages don't count.
  - Optional: `now` (epoch seconds, for tests), `tz` (IANA name, default Australia/Sydney), `allowance` (tacos per day, default `ALLOWANCE`), `printer` (a list of user IDs), `printer_channel`, `reserved`, and `given` (`[{ts, text}]`, the user's `:taco:` messages from the lookback, for the printer's order).
- **Output:**
  - `payments`: a list of `{channel, thread_ts, user, tacos, post_at, post_at_local, message}`. `thread_ts` is null for printer posts.
  - Also `used_today`, `left_today`, `unpaid_after_plan` and `skipped`.
- **Constants at the top:** `ALLOWANCE = 5`, `LOOKBACK_DAYS = 14`, `WEEKEND_POST_HOUR = 10`, `POST_DELAY_SECONDS = 180`.

## Known gaps

- **Repayments outside the thread:** a top-level `:taco:` repayment isn't detected, so that IOU gets paid again.
- **Reaction dates:** Slack search filters by when a message was posted, not when it was reacted to. A taco reaction today on an older message is missed, and a reaction today on yesterday's message counts against yesterday.
- **Search lag:** search takes a few minutes to index new messages, so anything posted just before a run may be missed.
- **Unverified in the cloud:**
  - whether the claude.ai Slack connector works inside cloud scheduled runs (needs a one-off `/schedule` dry run);
  - whether the `schedule` skill can delete tasks. The trigger API has no delete, so setup turns extras off and links them for the user to delete.
- **Live use:** no live payment has been sent yet. Only dry runs against real data, and unit tests.
- **Cron and daylight saving:** schedules use a `CRON_TZ=<timezone>` prefix. The docs don't say whether it follows daylight saving; assumed yes, not verified.

## Testing

```sh
cd .claude/skills/ioutaco && python3 -m unittest test_allocate
```

To dry-run against real Slack, run `/ioutaco status` or `/tacoprinter status @a @b`. Neither schedules anything.

The tests cover:

- multi-person cost
- reaction cost
- full blocks and queue jumping
- paid and part-paid threads
- the lookback
- the allowance (10, and 5 when unset)
- weekend splitting
- other timezones
- self-mentions and lookalike emoji
- IOUs inside threads
- the printer's spend, rotation, least-recent-first order and weekend fill
- `reserved`
