---
name: shager-schedule-posts
description: "Prepare one post for many social accounts with Shager and schedule it, each network at its own hour. Use when a person asks to post, schedule or plan content (a video, photos or text) to their Instagram, TikTok, YouTube, LinkedIn, X, Facebook or other accounts."
---

# Schedule a post with Shager

Shager's MCP server is `https://app.shager.ai/api/mcp` (OAuth sign-in; the person approves). The same tools exist over REST: `https://app.shager.ai/api/v1/openapi.json`.

## Steps

1. `whoami`: the plan, whether this connection `can_publish`, and why not when it can't.
2. `get_structure` (or `list_workspaces`), then `list_channels` for the workspace. No accounts yet? `create_connect_link` and give the link to the account owner. Never ask for their network password.
3. Media: `upload_media_from_url`, or `create_media_upload` then `complete_media_upload` for a local file. Shager measures a video's size and length itself.
4. `validate_post` with the whole post and `schedule_at`. Fix everything in `issues`. Read the final text, first comment and link placement it returns for each account.
5. `create_post` (a draft). Pass the `draft_id` that `validate_post` returned.
6. If the workspace has `approval_required`: `request_approval`, then `get_approval`.
7. `schedule_post`. Then `get_post` for delivery state.

## Doing it well

- Write a different caption per account with `per_channel`. The same text on many accounts looks like spam.
- A different hour per network in one post: `schedule_at` is the earliest send and `per_channel.delay_minutes` moves an account later (Instagram 9:00, LinkedIn 12:00 means 180 on LinkedIn).
- Don't know when to post? `get_best_times` returns each account's best hours and `next_times` ready for `schedule_at`.
- The workspace has regular `posting_times`? `schedule_at: "next_slot"` takes the next free one.
- A week or a month at once: `create_posts` takes up to 25 posts. `validate_only` checks them all first.
- One file for every network: `fit_shape` and `fit_length` make a copy in each network's shape and length. The original is untouched.
- TikTok needs `per_channel.tiktok_privacy` (from `list_channels`). YouTube needs `youtube_made_for_kids`.
- Send `idempotency_key` on creating calls you might retry.

## What waits for the person

Never schedule without the person's intent. A send to more than 10 accounts, one that starts within 60 minutes, or one that includes a Pinterest account answers `needs_confirmation` with a `confirm_url`. Give the person the link. After they approve, make the same call again with the `confirmation_token`. You cannot approve it yourself.

More: https://shager.ai/agents/quickstart.md
