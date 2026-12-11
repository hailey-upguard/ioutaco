---
name: setup-ioutaco
description: Walk someone through setting up IOU payback, the taco printer, or both, as a daily Claude scheduled task. Running it again replaces the existing setup. Use when asked to set up or change ioutaco, tacoprinter, the printer list, or automatic taco payback.
---

# setup-ioutaco

Walk the user through it one step at a time. Keep messages short. Their answers are the go-ahead: don't ask again before creating or updating the scheduled task.

1. **Slack connector.** Look up the user's own Slack profile with the Slack connector. If there's no Slack tool, tell them to connect Slack in claude.ai (Settings → Connectors), restart Claude Code, and run `/setup-ioutaco` again. Stop.

2. **What to set up.** Ask with AskUserQuestion, `multiSelect: true`:

   - **Setup IOUs**: pay back your `:iou-taco:` IOUs.
   - **Setup printer**: spend leftover tacos round robin on a list of people.

   If they pick neither, stop. The selection gives the prompt:

   - IOUs: `/ioutaco`
   - printer: `/tacoprinter @handle ...`
   - both: `/ioutaco, then /tacoprinter @handle ...` (IOUs get first call on the tacos)

   **Timezone.** Take the timezone from the Slack profile read in step 1 (an IANA name such as `Australia/Canberra`). If it has none, use `Australia/Sydney`. Ask with AskUserQuestion:

   - **<profile timezone> (Recommended)**: from their Slack profile.
   - **Australia**: then ask **Australia/Sydney**, **Australia/Brisbane** or **Australia/Adelaide**.
   - **Europe**: then ask **Europe/Zurich** or **Europe/Dublin**.

   Add `tz=<timezone>` to each command in the prompt, e.g. `/ioutaco tz=Europe/Dublin, then /tacoprinter tz=Europe/Dublin @handle ...`.

3. **People (printer).** If they already have a scheduled task with `/tacoprinter`, show its list as the starting point so they can add or remove people. Otherwise ask who's on the list. Resolve each to exactly one Slack user with the user search tool and confirm the names back.

4. **How it behaves.** Tell them, briefly:

   - Runs weekdays at 5:30pm in their timezone. Uses what's left of the day's 5 tacos; Fridays also spend Saturday's and Sunday's (10am).
   - IOUs: only reads IOUs in #celebrate from the last 2 weeks. Only `:taco:` replies in the IOU's thread count as paid.
   - It can't see scheduled Slack messages. Tacos they schedule by hand will be double-spent, so stop doing that.
   - If both: they run in one scheduled task, IOUs first. Two separate tasks would overspend, since neither sees the other's scheduled messages.

5. **Dry run.** Run the prompt from step 2 with `status` added to each command and show the plan. Nothing is scheduled.

6. **Clear hand-scheduled tacos.** Before scheduling anything, remind them: the tool can't see Slack scheduled messages, so any tacos they've already scheduled by hand will be double-spent. Ask (AskUserQuestion) whether they've deleted their scheduled taco messages in Slack (Drafts & sent → Scheduled). Don't continue until they say yes.

7. **Schedule it.** Use the `schedule` skill to list their scheduled tasks and find any whose prompt runs `/ioutaco` or `/tacoprinter`.

   - None: create a cloud scheduled task.
   - One: show its current prompt next to the new one and replace it: update it in place, or delete it and create the new one if updating isn't possible.
   - More than one: replace the first and delete the rest, so only one task spends tacos.

   New settings:

   - repo: `hailey-upguard/ioutaco`
   - cron: `CRON_TZ=<timezone> 30 17 * * 1-5`, e.g. `CRON_TZ=Australia/Sydney 30 17 * * 1-5`. Always include the prefix, Sydney too; without it the hours are UTC.

   - prompt: the prompt from step 2

   Do it without asking, then show what was created, replaced or deleted. If a delete isn't possible from here, tell them which task to remove in the scheduled tasks page on claude.ai.

8. **Check the cloud run.** Offer a one-off cloud run of the same prompt with `status` added, to confirm the Slack connector works there.
