# ioutaco spec

## Purpose

Automate taco giving in Slack for people who run out of their daily tacos:

- **ioutaco** pays back `:iou-taco:` IOUs once tacos are free.
- **tacoprinter** spends leftover tacos on a chosen list of people so they aren't wasted.
- **tacoreactor** spends today's leftover tacos as `:taco:` reactions to recent #celebrate messages about a chosen list of people.

The original ask was a script that replies in the IOU thread with `:taco:` the next time you have tacos, so nobody has to keep hand-scheduling messages.

## How the taco system works

- A taco bot in Slack counts `:taco:` emoji. A message that mentions people and contains N `:taco:` gives N tacos to **each** mentioned person. `@a @b :taco::taco:` costs 4.
- A `:taco:` reaction gives one taco to each person mentioned in the reacted message, or to its author if it mentions nobody at all. The reacting user never gets one, so a reaction on a message that mentions only them gives no taco. A reaction on `@a @b well done` costs 2. Source: [How taco reactions work](https://heytaco.com/docs/article/83-how-to-taco-reactions-work).
- Most people have an allowance of 5 tacos a day; managers get 10. It applies on weekends too.
- The allowance resets daily. Assumed to be midnight in the user's timezone; not verified.
- Only exact `:taco:` counts. Lookalikes such as `:taco-wave:` or `:christmas_taco:` don't.
- `:iou-taco:` is a custom emoji and only a convention: the bot ignores it. People post `@person :iou-taco: :iou-taco:` meaning "I owe you 2 tacos". An IOU naming several people owes each of them the full count.
- Most taco and IOU traffic is in #celebrate, and the tools only post or react there.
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
13. **tacoreactor:** spend today's leftover tacos as `:taco:` reactions to #celebrate messages from today and yesterday that mention a listed person, going further back until that holds 2 weekdays. React only to messages someone else posted, where every person mentioned other than the user is on the list, and the user hasn't reacted yet. People with the fewest tacos from the user in the last 5 days go first, at most one taco each per run. Search for candidates one person at a time in that order, and stop once the budget is spent. Never plan the weekend ahead.
14. **Separate commands:** `/ioutaco`, `/tacoprinter` and `/tacoreactor` are separate. They can be configured to run together in one scheduled task.
15. **Setup helper:** `/setup-ioutaco` walks a teammate through setup with a multi-select of IOUs, printer and reactor. Printer and reactor are mutually exclusive; either can be combined with IOUs, and `/tacoreactor` goes last. A task that runs `/tacoreactor` uses a daily cron (`30 17 * * *`), because reactions can't be scheduled ahead and weekend tacos are spent only on the day.
    - Rerunning it replaces the existing scheduled task, for example to add people to the printer. It never leaves an old ioutaco/tacoprinter/tacoreactor task running: the first is updated in place, and any others are deleted, or turned off with a link to delete them if deleting isn't possible.
    - Before scheduling, Claude makes the user confirm they've deleted their hand-scheduled taco messages.
    - `/update-scheduled-task` edits the existing task in place: timezone, tacos per day, and who's on the printer or reactor (a multi-select of current people to remove, plus names typed in to add). It also asks, one question each, whether to reset anything that differs from setup's current defaults, such as the 5:30pm run time (daily for a task with `/tacoreactor`), with the reset recommended.
16. **Public repo** on the `hailey-upguard` GitHub account, so teammates can use it.
17. **No colleagues' names or Slack IDs** in the repo. Use placeholders such as `@alice @bob`.
18. **Commands are a public API.** People's scheduled tasks call `/ioutaco`, `/tacoprinter` and `/tacoreactor` with fixed prompts, and every run uses the latest skills from `main`. Never break a command's name or arguments. A breaking change ships as a new command (e.g. `/ioutaco-v2`), and `/setup-ioutaco` moves people over.

## Design

### Why it's mostly stateless

The Slack connector can search, read threads and channels, look up users and channels, and schedule messages. tacoreactor assumes it can also add reactions; not verified. It **cannot list, edit or delete scheduled messages**, and it can't send immediately: `post_at` must be at least 2 minutes ahead and at most 120 days out. Cloud scheduled runs also don't keep local files between runs.

So each run rebuilds what's owed from Slack:

- IOUs come from a search of #celebrate.
- What's been paid comes from the user's replies in each IOU thread.
- What's been spent today comes from searching the user's `:taco:` messages for that day, anywhere in Slack, plus messages they reacted to with `:taco:` (one taco to each person mentioned other than the user, or to the author if nobody is mentioned at all).
- There's no HeyTaco API for tacos left today (its API only has a team leaderboard), so this is a best guess. It'll sometimes be off by a taco or two, and that's accepted.

Weekday payments are scheduled 3 minutes after the run. They've posted, and so are visible, before the next run.

### Where it can't see

- **The Friday run's weekend messages** don't post until Saturday or Sunday. The next run is Monday, by which time they've posted. Running twice on a Friday double-schedules the weekend.
- **Hand-scheduled messages** are invisible. Setup asks users to delete them. `allocate.py` takes a `reserved` input of `{date: tacos}` for anything known to be scheduled already.
- **ioutaco then tacoprinter or tacoreactor in one session:** ioutaco's just-scheduled payments haven't posted yet. The tacoprinter and tacoreactor skills add them into `reserved` so they aren't counted twice. tacoreactor does the same for an earlier tacoprinter run.
- **tacoreactor before another command:** search misses its reactions on older messages, so a later `/ioutaco` or `/tacoprinter` would overspend. tacoreactor runs last.

### Round robin without state

The tacoprinter skill searches the user's `:taco:` messages from the lookback into `given`. Each day, the printer orders the list by when each person last got a `:taco:` from the user, oldest first, with people who got none first of all. IOU payments and earlier days in the same plan count too, so a Friday plan keeps rotating over the weekend.

Ties (e.g. nobody has had one) fall back to starting at index `date.toordinal() * allowance % len(list)`, the position the rotation would be at if every earlier day had spent the full allowance, so it still moves on daily.

### Even reactions without state

The reactor counts the tacos each listed person got from the user in the last 5 days, from `:taco:` messages and `:taco:` reactions. It walks the people from fewest to most and picks one qualifying message at random for each person not yet given a taco in this run. A message is skipped if any of its recipients already got a taco in this run, or if it costs more than what's left. The random choices are seeded by the user's ID and the date, so a `status` run and a live run on the same day give the same plan, and the choices change daily.

### Searching candidates per person

Fetching every #celebrate message in the window is too much: one Monday window held about 665 messages over 34 pages, past the search tool's 20-page cap, for a run that needs only a few. So the skill first runs `allocate.py` with no candidates to get `reactor_order` and `unspent_today`. It stops there if `unspent_today` is 0. Otherwise it searches the next `unspent_today` people in that order as one batch, with the raw mention `<@USER_ID>` as the keyword and `in:<#CHANNEL_ID> after:<candidates_after>` as the filter, and reruns `allocate.py` after each batch. It stops when `unspent_today` is 0 or no people are left. Search keywords are ANDed, so each search covers one person. The `concise` format has no Message_ts, so these searches use `detailed` with `include_context: false`.

### Components

```
.claude/skills/
  ioutaco/SKILL.md          Slack steps for IOU payback; "status" = dry run
  ioutaco/allocate.py       all counting and planning, JSON in, JSON plan out
  ioutaco/test_allocate.py  unit tests
  tacoprinter/SKILL.md      Slack steps for the printer; reuses ../ioutaco/allocate.py
  tacoreactor/SKILL.md      Slack steps for the reactor; reuses ../ioutaco/allocate.py
  setup-ioutaco/SKILL.md    interactive setup and replace via the schedule skill
  update-scheduled-task/SKILL.md  change timezone, printer/reactor people, or tacos per day on the existing task, in place
```

Skills live in `.claude/skills/` so a cloud scheduled task that checks out the repo picks them up with no install step.

Claude only collects Slack data, schedules messages and adds reactions. All the maths is in `allocate.py` (stdlib only, Python 3.9+, `zoneinfo` for the user's timezone) so it's deterministic and testable. The skills tell Claude not to edit the plan.

### allocate.py

- **`--dates`** prints `{"today", "after", "candidates_after", "recent_after"}`. Slack's `after:` is exclusive, so each is the day before its window starts:
  - `after`: today minus 15 days, giving a 14-day lookback for IOUs and the printer's `given`.
  - `candidates_after`: the reactor's window of today and yesterday, extended back until it holds 2 weekdays.
  - `recent_after`: today minus 5 days, giving the reactor's 5-day window.
- **Input on stdin:**
  - `me`: the user's Slack ID.
  - `ious`: a list of `{channel, ts, thread_ts, text, thread_replies: [{user, ts, text}]}`. `text` is raw Slack text with `<@U...|Name>` mentions.
  - `today_messages`: a list of the texts of today's `:taco:` messages.
  - `today_reactions`: `{author, text}` of messages the user reacted to with `:taco:`, from `hasmy::taco: on:<today>`. Each costs one taco per person mentioned other than the user, or one for the author if nobody is mentioned at all. A message that mentions only the user costs nothing.
  - Optional: `now` (epoch seconds, for tests), `tz` (IANA name, default Australia/Sydney), `allowance` (tacos per day, default `ALLOWANCE`), `printer` (a list of user IDs), `printer_channel`, `reserved`, and `given` (`[{ts, text}]`, the user's `:taco:` messages from the lookback, for the printer's order).
  - Optional, for the reactor:
    - `reactor`: a list of user IDs.
    - `candidates`: `{channel, ts, author, text, permalink}` of #celebrate messages since `candidates_after` that mention a listed person. `permalink` is optional.
    - `recent_messages`: the texts of the user's `:taco:` messages since `recent_after`.
    - `recent_reactions`: `{channel, ts, author, text}` of messages the user reacted to with `:taco:` since `recent_after`. They also mark which candidates already have the user's reaction.
- **Output:**
  - `payments`: a list of `{channel, thread_ts, user, tacos, post_at, post_at_local, message}`. `thread_ts` is null for printer posts.
  - `reactions`: a list of `{channel, ts, author, permalink, users, tacos, posted_local}`, today only. `permalink` is null if the candidate had none.
  - `reactor_order`: the `reactor` people other than the user, fewest recent tacos first, ties in seeded random order. The reactor walks people in this order.
  - `unspent_today`: what is left of today's budget after `reserved`, `payments` and `reactions`. With no candidates, it is the budget left for reactions.
  - Also `used_today`, `left_today`, `unpaid_after_plan` and `skipped`.
- **Constants at the top:** `ALLOWANCE = 5`, `LOOKBACK_DAYS = 14`, `WEEKEND_POST_HOUR = 10`, `POST_DELAY_SECONDS = 180`, `CANDIDATE_DAYS = 2`, `CANDIDATE_WORKDAYS = 2`, `RECENT_DAYS = 5`.

## Known gaps

- **Repayments outside the thread:** a top-level `:taco:` repayment isn't detected, so that IOU gets paid again.
- **Reaction dates:** Slack search filters by when a message was posted, not when it was reacted to. A taco reaction today on an older message is missed, and a reaction today on yesterday's message counts against yesterday.
- **tacoreactor reruns:** for the same reason, reactions the reactor adds to older messages don't count against today on a second run that day, so it can overspend.
- **tacoreactor candidates:** only messages that mention a listed person are searched. A message that mentions nobody would give its author a taco, but the reactor never finds it.
- **Search lag:** search takes a few minutes to index new messages, so anything posted just before a run may be missed.
- **Unverified in the cloud:**
  - whether the claude.ai Slack connector works inside cloud scheduled runs (needs a one-off `/schedule` dry run);
  - whether the `schedule` skill can delete tasks. The trigger API has no delete, so setup turns extras off and links them for the user to delete;
  - whether the Slack connector has an add-reaction tool (tacoreactor needs one).
- **Live use:** no live payment has been sent yet. Only dry runs against real data, and unit tests.
- **Cron and daylight saving:** schedules use a `CRON_TZ=<timezone>` prefix. The docs don't say whether it follows daylight saving; assumed yes, not verified.

## Testing

```sh
cd .claude/skills/ioutaco && python3 -m unittest test_allocate
```

To dry-run against real Slack, run `/ioutaco status`, `/tacoprinter status @a @b` or `/tacoreactor status @a @b`. None of them schedules or reacts.

The tests cover:

- multi-person cost
- reaction cost, with and without mentions, and with only the user mentioned
- full blocks and queue jumping
- paid and part-paid threads
- the lookback
- the allowance (10, and 5 when unset), including the reactor's budget
- weekend splitting
- other timezones
- self-mentions and lookalike emoji
- IOUs inside threads
- the printer's spend, rotation, least-recent-first order and weekend fill
- `reserved`
- the reactor's window for each weekday, qualifying messages, fewest-first order, one taco per person, budget cap and same-day reproducibility
- `reactor_order` matching the reactor's walk, the budget before any candidates, and author and permalink in `reactions`
