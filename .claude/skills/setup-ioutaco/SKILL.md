---
name: setup-ioutaco
description: Walk someone through setting up ioutaco or tacoprinter as a daily Claude scheduled task. Use when asked to set up ioutaco, tacoprinter, or automatic taco payback.
---

# setup-ioutaco

Walk the user through it one step at a time. Keep messages short. Don't create anything without their OK.

1. **Slack connector.** Look up the user's own Slack profile with the Slack connector. If there's no Slack tool, tell them to connect Slack in claude.ai (Settings → Connectors), restart Claude Code, and run `/setup-ioutaco` again. Stop.

2. **Which one.** Ask (AskUserQuestion):
   - `ioutaco`: only pays back `:iou-taco:` IOUs.
   - `tacoprinter`: pays IOUs, then spends the rest of each day's tacos round robin on a list of people.

3. **People (tacoprinter only).** Ask who's on the list. Resolve each to exactly one Slack user with the user search tool and confirm the names back. Build the command as `/tacoprinter @handle @handle ...`.

4. **How it behaves.** Tell them, briefly:
   - Runs weekdays at 5pm Sydney. Uses what's left of the day's 5 tacos; Fridays also spend Saturday's and Sunday's (10am).
   - Only reads IOUs in #celebrate from the last 3 days. Only `:taco:` replies in the IOU's thread count as paid.
   - It can't see scheduled Slack messages. Tacos they schedule by hand will be double-spent, so stop doing that.
   - Schedule ioutaco or tacoprinter, never both.

5. **Dry run.** Run the chosen skill with `status` and show the plan. Nothing is scheduled.

6. **Schedule it.** Once they're happy, use the `schedule` skill to create a cloud scheduled task:
   - repo: `hailey-upguard/ioutaco`
   - cron: weekdays 5pm Australia/Sydney (UTC: `0 6 * * 1-5` in AEDT, `0 7 * * 1-5` in AEST)
   - prompt: `/ioutaco` or the `/tacoprinter ...` command from step 3

   Show the settings and get a yes before creating it.

7. **Check the cloud run.** Offer a one-off cloud run of the same prompt with `status` added, to confirm the Slack connector works there.
