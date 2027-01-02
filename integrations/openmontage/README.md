# Shager add-on for OpenMontage

Send a video rendered with [OpenMontage](https://github.com/calesthio/OpenMontage) to [Shager](https://shager.ai)
as a draft post for several social accounts at once.

It adds one tool, `shager_draft`, under OpenMontage's `publish` capability. It uploads the render, saves a draft
with a caption per account, and returns a `publish_log` with `status: "draft"`. You review the draft in Shager and
choose when it goes out. The tool has no way to publish or schedule.

Made by the team behind Shager. Shager is a hosted service, not open source; this add-on is MIT.

## Networks

Open to every account: YouTube, TikTok, X, LinkedIn personal profiles, Pinterest business accounts, Bluesky,
Telegram channels, Mastodon and Tumblr.

Early access, by invitation: Facebook, Instagram and Threads. Not open for connecting yet: Google Business Profile.

## Install

From the root of your OpenMontage checkout:

```bash
curl -fsSL https://raw.githubusercontent.com/shagerai/shager-mcp/main/integrations/openmontage/shager_draft.py \
  -o tools/publishers/shager_draft.py
```

OpenMontage finds the tool by itself. Nothing is overwritten and there are no new dependencies.

## Set up

1. Create an account at https://app.shager.ai and connect your social accounts there.
2. Create an API key at https://app.shager.ai/dashboard/agents. It doesn't need permission to publish.
3. Add `SHAGER_API_KEY=` with your key to OpenMontage's `.env`.

Shager is free during its launch period. Current limits and later prices: https://shager.ai/llms.txt

## Use

At the publish stage, ask your agent:

> Save this video as a Shager draft for my YouTube and TikTok accounts. Do a dry run first and show me the captions.

## What it won't do

- **Publish or schedule.** It refuses any input that sets a time.
- **Send your API key to storage.** The video goes to a signed upload address without the key.
- **Save two drafts when an answer is lost.** It repeats the request with the same idempotency key.

A video that never goes on a post is deleted from Shager after 14 days, and one that was posted 30 days after the
post's time.

Problems or ideas: open an issue in this repository.
