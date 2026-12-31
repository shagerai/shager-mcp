---
name: shager-plan-week
description: "Plan a week (or a month) of social posts with a person and schedule them with Shager at their regular posting times. Use when a person asks to plan content, fill the calendar, prepare next week's posts, or keep a steady posting rhythm."
---

# Plan a week of posts with Shager

MCP server: `https://app.shager.ai/api/mcp` (OAuth sign-in; the person approves). The same tools exist over REST: `https://app.shager.ai/api/v1/openapi.json`.

## 1. Look before you write

- `whoami` and `list_workspaces`: pick the workspace. Its `posting_times` are the person's regular hours ("1 09:00" is Monday 09:00 on the workspace's clock, 0 is Sunday).
- `list_channels`: the accounts, and which can publish today.
- `list_posts`: what is already scheduled, so you don't repeat it.
- `get_insights`: what worked for these accounts. It needs 8 measured posts; with fewer it says so, and then you don't guess.
- `get_holidays` for the week: some days are wrong for a sales post.

## 2. Agree on the plan first

Ask what is happening in the business this week, what they want people to do, and which photos or videos exist. If there are no `posting_times`, suggest hours from `get_best_times` and save them with `update_workspace` only after the person agrees.

Then show a short table: day and hour, accounts, the idea in one line, the media needed. Change it until they say yes. Don't write full posts before that.

## 3. Write

- One idea per post. Real details from the person: a name, a number, something that happened. Never invent a customer, a result or a price.
- A different text per account with `per_channel`. A post for LinkedIn is not a post for TikTok.
- If something is missing, ask, or leave the slot empty. An empty slot is better than a filler post.

## 4. Check and schedule

1. `create_posts` with `validate_only: true` and `schedule_at: "next_slot"` on every item: each takes the next free posting time, in order. Each answer has its `schedule_at`. Fix everything in `issues`.
2. Show the person the final texts and times. Get a clear yes.
3. `create_posts` again without `validate_only`, with each item's `draft_id`, the exact `schedule_at` they saw, and an `idempotency_key`.
4. If the workspace has `approval_required`, save drafts (no `schedule_at`), then `request_approval` for each.

A send to more than 10 accounts, one that starts within 60 minutes, or one that includes a Pinterest account answers `needs_confirmation` with a `confirm_url`. Give the person the link. After they approve, make the same call again with the `confirmation_token`. You cannot approve it yourself.

## 5. Close the loop

A week later, `get_analytics` for the same days: say what did better than usual, what did worse, and what you would change in the next plan.

More: https://shager.ai/agents/quickstart.md
