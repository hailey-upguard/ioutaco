---
name: tacoreactor
description: Spend today's leftover tacos by reacting with :taco: to recent #celebrate messages about a fixed list of people, one taco per person, fewest recent tacos first. Arguments are the people, as Slack user IDs, @handles or names. Use when asked to run tacoreactor or react with leftover tacos. Pass "status" as well for a dry run that reacts to nothing.
---

# tacoreactor

Spends what is left of today's budget on `:taco:` reactions to existing #celebrate messages about the people given as arguments. It posts nothing. Doesn't touch IOUs; that's `/ioutaco`. To do both, run `/ioutaco` first, then `/tacoreactor`, in the same session. Always run `/tacoreactor` last, because the other commands miss its reactions and would overspend.

Uses `../ioutaco/allocate.py` (path relative to this file).

## Steps

1. **People.** Resolve each argument (other than `status`, `tz=...` and `tacos=...`, which work as in ioutaco) to a Slack user ID with the user search tool. If any can't be resolved to exactly one person, stop and say which.
2. **Channel.** Find the #celebrate channel ID with the channel search tool.
3. **Who, when, used today.** Do ioutaco's steps 1 and 4 (see `../ioutaco/SKILL.md`). Keep `candidates_after` and `recent_after` from the `--dates` output too.
4. **Already scheduled.** If `/ioutaco` or `/tacoprinter` ran earlier in this session (or dry-ran, when this is a dry run too), total their `payments` tacos by the date of `post_at` (in `tz`) into `reserved`. Those messages haven't posted yet, so they aren't in today's count.
5. **Recent tacos.** Search with `keywords: [":taco:"]`, `filters: "from:<@ME> after:<recent_after>"` across all channels, detailed, `include_context: false`, every page. Collect the texts as `recent_messages`. Then search with no keywords and `filters: "hasmy::taco: after:<recent_after>"` across all channels the same way, and keep each result as `{channel, ts, author, text}` in `recent_reactions`.
6. **Budget and order.** Pipe this JSON, with `candidates` empty, to `python3 ../ioutaco/allocate.py`:
   ```json
   {
     "me": "U...",
     "tz": "<tz>",
     "allowance": <tacos>,
     "ious": [],
     "today_messages": ["..."],
     "today_reactions": [{ "author": "U...", "text": "..." }],
     "reactor": ["U...", "U..."],
     "candidates": [],
     "recent_messages": ["..."],
     "recent_reactions": [{ "channel": "C...", "ts": "...", "author": "U...", "text": "..." }],
     "reserved": { "YYYY-MM-DD": 0 }
   }
   ```
   If `unspent_today` is 0, report that no tacos are left today and stop. Otherwise keep `reactor_order`.
7. **Candidates.** Take the next `unspent_today` people from `reactor_order`. For each, search with `keywords: ["<@USER_ID>"]`, `filters: "in:<#CHANNEL_ID> after:<candidates_after>"`, the detailed format, `include_context: false`, every page. Add each result to `candidates` as `{channel, ts, author, text, permalink}`:

   - `channel`: the channel ID
   - `ts`: the Message_ts
   - `author`: the user ID in the `From: … (ID: U…)` line
   - `text`: the message text exactly as returned
   - `permalink`: the URL in the `[link](…)`

   Thread replies count as candidates. A message can mention several listed people, so skip results already in `candidates`. Pipe the JSON to `allocate.py` again. Repeat until `unspent_today` is 0 or no people are left. Use the last plan and do not edit it.
8. If `status` was passed, print the plan and stop.
9. For each entry in `reactions`, call the Slack add reaction tool on the message with `channel` and `ts`, emoji `taco`. Stop on the first failure and report the rest as not done.
10. Report one line per reaction (names of `users`, `tacos`, the name of `author`, and `permalink`, or `posted_local` if there is no permalink), then `unspent_today` if it is not 0. Look up the display names for `users` and `author` with the Slack user profile tool. If a lookup fails, print the user ID.

## Rules (enforced by allocate.py)

- A `:taco:` reaction gives one taco to each person mentioned in the message. The user never counts as a recipient, so a message that mentions only the user gives no taco.
- Only today's budget is spent: what is left of the daily allowance (`tacos`, default 5). Reactions can't be scheduled, so Fridays don't fill the weekend.
- The candidate window is today and yesterday. If that holds fewer than 2 weekdays, it goes back further until it holds 2. `allocate.py` gives its start as `candidates_after`.
- The per-person searches in step 7 only find messages that mention a listed person. A message that mentions nobody is never a candidate, though `allocate.py` would accept one.
- A message qualifies when someone other than the user posted it, every person it mentions other than the user is on the list, and the user hasn't reacted to it with `:taco:` yet.
- People with the fewest tacos from the user in the last 5 days go first. `reactor_order` is that order, so searches stop once the budget is spent. Each person gets at most one taco per run. A message that would give someone a second taco, or costs more than what's left, is skipped.
- Ties and message choice are random, seeded by the user and the day, so a `status` run and a live run on the same day give the same plan.
- Running twice on the same day can overspend: a reaction to an older message doesn't show in today's count.
