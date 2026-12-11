---
name: update-scheduled-task
description: Change the timezone or the tacoprinter people on an existing ioutaco/tacoprinter scheduled task, in place. Use when asked to update the scheduled task, change the taco timezone, or add or remove people from the taco printer.
---

# update-scheduled-task

Edits the scheduled task that `/setup-ioutaco` created. Walk the user through it one step at a time. Keep messages short. Don't change anything without their OK.

1. **Find the task.** Use the `schedule` skill to list the user's scheduled tasks and find the one whose prompt runs `/ioutaco` or `/tacoprinter`.

   - None: tell them to run `/setup-ioutaco` instead. Stop.
   - More than one: tell them only one should spend tacos and to run `/setup-ioutaco`, which cleans that up. Stop.

2. **Read it.** From the prompt, note the commands, the `tz=` value (none means `Australia/Sydney`) and the `/tacoprinter` people. Look up each person's name with the Slack user profile tool. Show the user the current timezone, people and run time.

3. **What to change.** Ask with AskUserQuestion, `multiSelect: true`:

   - **Timezone**
   - **People**: only offer this if the prompt has `/tacoprinter`.

   If they pick neither, stop.

4. **Timezone.** Read the user's Slack profile timezone. Ask with AskUserQuestion:

   - **<profile timezone> (Recommended)**: from their Slack profile. Mark it "(current)" too if it's the current one.
   - **<current timezone> (current)**: only if different from the profile one.
   - **Australia**: then ask **Australia/Sydney**, **Australia/Brisbane** or **Australia/Adelaide**.
   - **Europe**: then ask **Europe/Zurich** or **Europe/Dublin**.

5. **People.** AskUserQuestion can't pre-tick options, so ask who to **remove**; everyone not ticked stays.

   - `multiSelect: true`, question "Who should come off the taco printer? Type names in Other to add people."
   - One option per current person: label is their name, description their @handle.
   - At most 4 options per question. With more people, split them over several questions (up to 4).
   - Names typed in Other are people to add. Resolve each to exactly one Slack user with the user search tool, as in setup, and confirm the names back. If one can't be resolved to exactly one person, ask again for that one.
   - New list: the people kept, in their current order, then the added people. If it would be empty, tell them to run `/setup-ioutaco` to drop the printer. Stop.

6. **Build the new task.**

   - Prompt: the current prompt with each command's `tz=` set to the new timezone (added if missing) and the `/tacoprinter` people replaced by the new list as user IDs. Keep everything else, including command order.
   - Cron: if the timezone changed, set the `CRON_TZ=` prefix to it and keep the rest. If the cron has no `CRON_TZ=` prefix (old UTC schedule), use `CRON_TZ=<timezone> 30 17 * * 1-5`.

7. **Confirm and update.** Show the current and new prompt and cron side by side and get a yes. Then update the task in place with the `schedule` skill. Report the next run time in the user's timezone and the task's link.
