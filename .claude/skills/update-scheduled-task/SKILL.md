---
name: update-scheduled-task
description: Change the timezone, tacos per day or the tacoprinter or tacoreactor people on an existing ioutaco/tacoprinter/tacoreactor scheduled task, in place, and bring out-of-date defaults (like the 5:30pm run time) up to date. Use when asked to update the scheduled task, change the taco timezone, or add or remove people from the taco printer or reactor.
---

# update-scheduled-task

Edits the scheduled task that `/setup-ioutaco` created. Walk the user through it one step at a time. Keep messages short. Their answers are the go-ahead: don't ask again before updating the task.

1. **Find the task.** Use the `schedule` skill to list the user's scheduled tasks and find the one whose prompt runs `/ioutaco`, `/tacoprinter` or `/tacoreactor`.

   - None: tell them to run `/setup-ioutaco` instead. Stop.
   - More than one: tell them only one should spend tacos and to run `/setup-ioutaco`, which cleans that up. Stop.

2. **Read it.** From the prompt, note the commands, the `tz=` value (none means `Australia/Sydney`), the `tacos=` value (none means 5) and the `/tacoprinter` or `/tacoreactor` people. Look up each person's name with the Slack user profile tool. Show the user the current timezone, tacos per day, people and run time.

   Compare the task with what `/setup-ioutaco` would create now for the same commands, timezone and people. Each difference is an out-of-date default, for example:

   - run time isn't 5:30pm on weekdays (every day if the prompt has `/tacoreactor`)
   - cron has no `CRON_TZ=` prefix, or its zone doesn't match `tz=`
   - a command has no `tz=`

   A missing `tacos=` is not out of date; it means 5.

3. **What to change.** Ask with AskUserQuestion, both questions in one call:

   - `multiSelect: true`, "What do you want to change?"
     - **Timezone**
     - **Tacos per day**
     - **People**: only offer this if the prompt has `/tacoprinter` or `/tacoreactor`.
   - One question per out-of-date default, single select, e.g. "Your schedule is currently 4:00pm. Change to the default, 5:30pm?":

     - **Change to <default value> (Recommended)**: first, so it's the one selected by default.
     - **Keep <current value>**

     AskUserQuestion takes up to 4 questions per call; put any extra differences in a second call.

   If they pick nothing to change and every default is kept, stop.

4. **Timezone.** Read the machine's timezone as `/setup-ioutaco` does. Ask with AskUserQuestion:

   - **<machine timezone> (Recommended)**: this computer's timezone. Mark it "(current)" too if it's the current one.
   - **<current timezone> (current)**: only if different from the machine one. If it's the same, offer **Australia/Sydney** instead (or **UTC** if that's the machine one too).

   Say in the question that they can type another IANA timezone in Other, and check it as `/setup-ioutaco` does.

   **Tacos per day.** Ask as in `/setup-ioutaco` (recommend 10 if their Slack title has "manager", "vice president", "chief" or "lead", else 5), marking the current value "(current)".

5. **People.** AskUserQuestion can't pre-tick options, so ask who to **remove**; everyone not ticked stays.

   - `multiSelect: true`, question "Who should come off the taco <printer or reactor>? Type names in Other to add people." Use "printer" if the prompt runs `/tacoprinter` and "reactor" if it runs `/tacoreactor`.
   - One option per current person: label is their name, description their @handle.
   - At most 4 options per question. With more people, split them over several questions (up to 4).
   - Names typed in Other are people to add. Resolve each to exactly one Slack user with the user search tool, as in setup, and confirm the names back. If one can't be resolved to exactly one person, ask again for that one.
   - New list: the people kept, in their current order, then the added people. If it would be empty, tell them to run `/setup-ioutaco` to drop the printer or reactor. Stop.

6. **Build the new task.**

   - Prompt: the current prompt with each command's `tz=` set to the new timezone (added if missing), `tacos=` set to the new number if they changed it, and the `/tacoprinter` or `/tacoreactor` people replaced by the new list as user IDs. Keep everything else, including command order.
   - Cron: `CRON_TZ=<timezone> 30 17 * * 1-5`, or `CRON_TZ=<timezone> 30 17 * * *` (every day) if the prompt has `/tacoreactor`, unless they chose to keep the current run time; then keep its hours and days, still with the `CRON_TZ=` prefix.
   - Apply every out-of-date default they chose to change.

7. **Update.** Update the task in place with the `schedule` skill, without asking. Then show the old and new prompt and cron side by side. Report the next run time in the user's timezone and the task's link.
