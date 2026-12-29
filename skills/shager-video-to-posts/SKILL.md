---
name: shager-video-to-posts
description: "Turn one video, talk, podcast or article into posts for several social networks and schedule them with Shager. Use when a person has a recording, a transcript or a long text and wants posts, captions or a series made from it."
---

# Turn one video into posts with Shager

MCP server: `https://app.shager.ai/api/mcp` (OAuth sign-in; the person approves). The same tools exist over REST: `https://app.shager.ai/api/v1/openapi.json`.

## 1. Get the words

You need what is actually said. Use the transcript the person gives you, or transcribe the file with your own tools. Shager doesn't return a transcript. No transcript and no way to make one? Ask the person for it, or for the main points in their own words. Never write from the title alone.

## 2. Find the ideas

List three to seven points that stand on their own, each with the sentence it comes from (and its time in the video). Show the list and let the person choose. Skip what only makes sense inside the full video.

## 3. Write one post per idea

- Keep the speaker's words and opinion. Don't add facts, numbers or promises that aren't in the source.
- Start with the point itself, not with "In this video".
- Write for each network with `per_channel`: short on X, more context on LinkedIn, a caption that adds to the video on Instagram and TikTok. `validate_post` checks every length limit.
- Someone else's video or article: write about it in new words, name the source and link to it. Upload only media the person has the right to use.

## 4. Attach and schedule

1. The video itself: `upload_media_from_url`, or `create_media_upload` then `complete_media_upload`. Shager doesn't pick or cut highlights; if you made clips, upload each one.
2. `fit_shape` and `fit_length` make a copy in each network's shape and length. `fit_length` keeps the start of the video, so check the point isn't at the end.
3. `validate_post`, fix `issues`, and show the person every final text.
4. After a clear yes, `create_posts`. Spread the series: `schedule_at: "next_slot"` uses the workspace's posting times (`posting_times`), `"best"` uses each account's best hours.

A send to more than 10 accounts, one that starts within 60 minutes, or one that includes a Pinterest account answers `needs_confirmation` with a `confirm_url`. Give the person the link. After they approve, make the same call again with the `confirmation_token`. You cannot approve it yourself.

More: https://shager.ai/agents/quickstart.md
