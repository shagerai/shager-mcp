# Shager add-on for agent-video-toolkit

Send a video rendered with [agent-video-toolkit](https://github.com/digitalsamba/agent-video-toolkit) to
[Shager](https://shager.ai) as a draft post for several social accounts at once.

It adds one Claude Code command, `/shager`. The command picks up the render and the scene text from
`project.json`, drafts a caption per account, checks each network's limits, uploads the file and saves a draft.
You review it and choose when it goes out.

Made by the team behind Shager. Shager is a hosted service, not open source; this add-on is MIT.

## Networks

Open to every account: YouTube, TikTok, X, LinkedIn personal profiles, Pinterest business accounts, Bluesky,
Telegram channels, Mastodon and Tumblr.

Early access, by invitation: Facebook, Instagram and Threads. Not open for connecting yet: Google Business Profile.

## Install

You need Node 18 or newer, which the toolkit already uses for Remotion. From the root of your toolkit checkout:

```bash
curl -fsSL https://raw.githubusercontent.com/shagerai/shager-mcp/main/integrations/agent-video-toolkit/.claude/commands/shager.md \
  -o .claude/commands/shager.md
```

That is the whole add-on: one new file, nothing overwritten.

## Set up

1. Create an account at https://app.shager.ai and connect your social accounts there.
2. Sign in from the terminal: `npx @shagerai/cli@1 login`. It shows a code that you approve in the browser.
   In CI, set `SHAGER_API_KEY` instead.

Shager is free during its launch period. Current limits and later prices: https://shager.ai/llms.txt

## Use

```
/shager my-project
```

## What it won't do

- **Publish by itself.** It saves drafts. It schedules only when you ask, and repeats the accounts and time first.
- **Send your file anywhere else.** The video goes to Shager's storage. A video that never goes on a post is
  deleted after 14 days, and one that was posted 30 days after the post's time.
- **Duplicate a post after a timeout.** Saving carries an idempotency key, valid for 24 hours.

Problems or ideas: open an issue in this repository.
