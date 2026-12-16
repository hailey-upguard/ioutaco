---
name: setup-ioutaco
description: Walk someone through setting up IOU payback, the taco printer, the taco reactor, or IOUs with one of them, as a daily Claude scheduled task. Running it again replaces the existing setup. Use when asked to set up or change ioutaco, tacoprinter, tacoreactor, the printer or reactor list, or automatic taco payback.
---

# setup-ioutaco

Walk the user through it one step at a time. Keep messages short. Their answers are the go-ahead: don't ask again before creating or updating the scheduled task.

1. **Slack connector.** Look up the user's own Slack profile with the Slack connector. If there's no Slack tool, tell them to connect Slack in claude.ai (Settings → Connectors), restart Claude Code, and run `/setup-ioutaco` again. Stop.

2. **What to set up.** Ask with AskUserQuestion, `multiSelect: true`:

   - **Setup IOUs**: pay back your `:iou-taco:` IOUs.
   - **Setup tacoprinter**: spend leftover tacos round robin on a list of people, as new messages.
   - **Setup tacoreactor**: spend leftover tacos as `:taco:` reactions to existing #celebrate messages about a list of people.

   Pick at most one of printer and reactor: both spend the same leftover tacos. If they pick both, tell them so and ask which one. If they pick none, stop. The selection gives the prompt:

   - IOUs: `/ioutaco`
   - printer: `/tacoprinter @handle ...`
   - reactor: `/tacoreactor @handle ...`
   - IOUs and printer: `/ioutaco, then /tacoprinter @handle ...` (IOUs get first call on the tacos)
   - IOUs and reactor: `/ioutaco, then /tacoreactor @handle ...`

   `/tacoreactor` always goes last in a prompt.

   **Timezone.** Take the machine's timezone as an IANA name such as `Australia/Melbourne`: on macOS `readlink /etc/localtime` (the part after `zoneinfo/`), on Linux `timedatectl show -p Timezone --value` or `cat /etc/timezone`. If none of these work, use `Australia/Sydney`. Ask with AskUserQuestion, "Which timezone should it run in? Type another IANA timezone (e.g. Europe/Dublin) in Other.":

   - **<machine timezone> (Recommended)**: description "This computer's timezone", plus its abbreviations, e.g. "AEST, AEDT in summer".
   - **Australia/Sydney**: description "The default when no timezone is set". If the machine timezone is Australia/Sydney, offer **UTC** instead.

   A name typed in Other must be a valid IANA timezone (check with `python3 -c 'import zoneinfo,sys; zoneinfo.ZoneInfo(sys.argv[1])' <name>`); if not, ask again.

   Add `tz=<timezone>` to each command in the prompt, e.g. `/ioutaco tz=Europe/Dublin, then /tacoprinter tz=Europe/Dublin @handle ...`.

   **Tacos per day.** Most people get 5; managers get 10. Look at the `Title` in their Slack profile: if it contains "manager", "vice president", "chief" or "lead" (any case), recommend 10, otherwise 5. Ask with AskUserQuestion, "How many tacos do you get per day?", the recommended one first:

   - **5 (Recommended)** / **10 (Recommended)**: description says why, e.g. "Your title is Engineering Manager".
   - the other of 5 and 10. Descriptions: 5 is "Most people", 10 is "Managers/Leads, Product Managers, VPs and C-Suite".

   A number typed in Other is fine too. Add `tacos=<n>` to each command in the prompt, e.g. `/ioutaco tz=Europe/Dublin tacos=10`.

3. **People (printer or reactor).** If they already have a scheduled task with `/tacoprinter` or `/tacoreactor`, show its list as the starting point so they can add or remove people. Otherwise ask who's on the list. Resolve each to exactly one Slack user with the user search tool and confirm the names back.

4. **How it behaves.** Tell them, briefly:

   - Runs at 5:30pm in their timezone, on weekdays, or every day if the reactor is included. Uses what's left of the day's tacos (the number they picked); Fridays also spend Saturday's and Sunday's (10am) on IOUs and the printer.
   - Reactor: runs every day at 5:30pm, weekends included, because reactions can't be scheduled ahead. It spends only that day's tacos, as `:taco:` reactions to recent #celebrate messages about people on the list, one taco each, fewest recent tacos first. It never reacts to their own messages.
   - IOUs: only reads IOUs in #celebrate from the last 2 weeks. Only `:taco:` replies in the IOU's thread count as paid.
   - It can't see scheduled Slack messages. Tacos they schedule by hand will be double-spent, so stop doing that.
   - If IOUs and the printer or reactor: they run in one scheduled task, IOUs first. Two separate tasks would overspend, since neither sees the other's scheduled messages.

5. **Clear hand-scheduled tacos.** Before scheduling anything, remind them: the tool can't see Slack scheduled messages, so any tacos they've already scheduled by hand will be double-spent. Ask (AskUserQuestion) whether they've deleted their scheduled taco messages in Slack (Drafts & sent → Scheduled). Don't continue until they say yes.

6. **Schedule it.** Use the `schedule` skill to list their scheduled tasks and find every existing one whose prompt runs `/ioutaco`, `/tacoprinter` or `/tacoreactor`. Only one task may spend tacos, so never leave an old one running next to the new one.

   - None: create a cloud scheduled task.
   - One or more: update the first in place with the new settings (and `enabled: true`), showing its old prompt next to the new one. Delete the rest. The API has no delete, so if the `schedule` skill can't delete either, turn each off with `enabled: false` and give the user its link to delete it on claude.ai.

   New settings:

   - repo: `hailey-upguard/ioutaco`
   - cron: `CRON_TZ=<timezone> 30 17 * * 1-5`, e.g. `CRON_TZ=Australia/Sydney 30 17 * * 1-5`. If the prompt includes `/tacoreactor`, use every day instead: `CRON_TZ=<timezone> 30 17 * * *`. Always include the prefix, Sydney too; without it the hours are UTC.

   - prompt: the prompt from step 2

   Do it without asking, then show what was created, replaced, deleted or turned off.

7. **Check the cloud run.** Offer a one-off cloud run of the same prompt with `status` added, to confirm the Slack connector works there.
