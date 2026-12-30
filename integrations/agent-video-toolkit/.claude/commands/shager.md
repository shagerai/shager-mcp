---
description: Send a finished video to Shager as a draft post for your social accounts
---

# Send to Shager

Upload a rendered project to [Shager](https://shager.ai) and save it as a **draft** post for the accounts the
user picks. Uses Shager's CLI (`npx @shagerai/cli`, Node 18+), so there is nothing to add to the toolkit's
Python environment.

```
check sign-in → project.json + rendered MP4 → accounts → captions → user approves the text
→ upload → validate → save draft → write back postId
```

**The result is a draft. Nothing is published by this command** unless the user asks for a time in Step 7.

### Step 1: Check the sign-in

```bash
npx --yes @shagerai/cli@1 whoami
```

- `unauthorized`: ask the user to run `! npx @shagerai/cli@1 login` and approve the code in the browser, or to put
  `SHAGER_API_KEY` in their environment. The CLI does not read the toolkit's `.env`. Stop until this works.
- `can_publish: false` is fine. Drafts work without it.

Never ask for a social network password, and never print the key.

### Step 2: Find the project and its video

If the user named a project, use it. Otherwise list `projects/*/project.json` and ask.

1. `render.file` in `project.json` if present, relative to the project folder.
2. Else the most recent `out/*.mp4`.

Confirm the file exists, isn't empty, and is under 2 GB. If `phase` isn't `complete`, say so and ask whether to
go on. Tell the user which file you picked: a project can hold several cuts.

If `project.json` has a `shager.postId`, this project was sent before. Look at it first
(`get_post --workspace-id WS --post-id ID`) and ask: change that draft, or make a new one?

### Step 3: Pick the accounts

```bash
npx --yes @shagerai/cli@1 get_structure
npx --yes @shagerai/cli@1 list_channels --workspace-id WS
```

Show the workspace and its `ACTIVE` accounts, and let the user choose. Don't choose all of them for the user.
`list_channels` also gives each account's rules: caption limit, TikTok `privacy_options`, Pinterest boards.
No accounts yet? The user connects them at https://app.shager.ai.

If `/publish` already put this video on YouTube (`publish.videoId` in `project.json`), leave YouTube out unless the
user wants a second copy there.

### Step 4: Write the captions

Draft from the scene narration and titles: one main caption, and a different one per account in `per_channel`
where the network's length or tone calls for it. Then lint them:

```bash
uv run tools/copy_lint.py --text "CAPTION"
```

Some fields are the user's decision, so ask rather than guess:

| Account | Field | Ask |
|---------|-------|-----|
| YouTube | `youtube_made_for_kids` | Is the video made for children? Required |
| YouTube | `youtube_title`, `youtube_privacy` | Title up to 100 characters. Suggest `private` for a first upload |
| YouTube | `per_channel[].format` | Don't ask, set it: `VIDEO` for a landscape render or one over 3 minutes, `SHORT` for a vertical or square one. Left out, Shager assumes a Short |
| TikTok | `per_channel[].tiktok_privacy` | One of that account's `privacy_options`. Required, no default |
| Pinterest | `per_channel[].pinterest_board_id` | Which of the account's boards. Required |
| All | `ai_generated` | Set `true` when the video shows realistic AI-made people, places or voices |

**Show the accounts, captions and settings, and wait for the user's OK before uploading.**

### Step 5: Upload

```bash
npx --yes @shagerai/cli@1 upload "projects/NAME/out/video.mp4" --workspace-id WS
```

Keep the media id from the answer for `media_ids`. A thumbnail (PNG, JPEG or WebP) uploads the same way and goes in `cover_media_id`.

### Step 6: Validate, then save the draft

Write the post to `projects/NAME/out/shager-post.json`, so long captions never go through the shell:

```json
{
  "workspace_id": "WS",
  "channel_ids": ["YOUTUBE_ID", "TIKTOK_ID"],
  "media_ids": ["MEDIA_ID"],
  "label": "PROJECT NAME",
  "caption": "Main caption",
  "youtube_title": "Title",
  "youtube_privacy": "private",
  "youtube_made_for_kids": false,
  "per_channel": [
    { "channel_id": "YOUTUBE_ID", "format": "VIDEO" },
    { "channel_id": "TIKTOK_ID", "caption": "Shorter caption", "tiktok_privacy": "SELF_ONLY" }
  ]
}
```

```bash
npx --yes @shagerai/cli@1 validate_post --file projects/NAME/out/shager-post.json
```

Fix every item in `issues`. If a network refuses the video's shape or length, offer two ways: the toolkit's own
`uv run tools/cutdown.py`, which reframes it properly, or Shager's `fit_shape` (`pad` or `crop`) and `fit_length`.
Ask first, because `fit_length` cuts the end off.

When the post is valid, `next_step` explains how to publish it. Don't follow that here: this command saves a draft.

Add the `draft_id` that `validate_post` returned and an `idempotency_key` you make up once for this post, and
save it. There must be **no `schedule_at`** in the file:

```bash
npx --yes @shagerai/cli@1 create_post --file projects/NAME/out/shager-post.json
```

The answer's `id` is the post id, and `status` must be `DRAFT`.

If the call times out, run the same file again. The same `idempotency_key` returns the first post instead of
making a second one.

### Step 7: Write back and report

Add to `project.json`, in its own block so `/publish` keeps `publish` for YouTube:

```json
"shager": { "workspaceId": "WS", "postId": "ID", "status": "DRAFT", "savedAt": "YYYY-MM-DD" }
```

Append a `sessions[]` entry, then tell the user the draft is saved, for which accounts, and that they can review
and schedule it in Shager.

**Only if the user asks to schedule it**, repeat the accounts and the exact time with its time zone, wait for a yes,
then:

```bash
npx --yes @shagerai/cli@1 schedule_post --workspace-id WS --post-id ID --schedule-at 2027-03-01T09:00:00+00:00
```

`needs_confirmation` means a person has to approve on the `confirm_url` page. Give the user the link. After they
approve, repeat the call with `--confirmation-token`. Never try to approve it yourself.

## Errors

Errors come back as JSON on stderr with `error.code` and `error.message`.

| Code | What to do |
|------|------------|
| `unauthorized` | Sign in again (Step 1) |
| `upload_failed` | Run the upload again. Nothing was posted |
| `cli` with `No file at` | The path is wrong. Go back to Step 2 |
| `cli` with `fetch failed` | No connection to Shager. Check the network, then repeat the same step |
| Anything else | Show the message to the user. It says what to change |
