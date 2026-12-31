"""Shager drafts: a networked PUBLISH-tier provider that never publishes.

Uploads one finished render to Shager (https://shager.ai) and saves it as a
draft post for the social accounts the user picked. The user reviews the draft
in Shager and decides there when it goes out.

The draft-only scope is deliberate. The publish stage gates on human approval,
and this tool cannot get past that gate: it has no scheduling input, never sends
a schedule time, and refuses fields it does not know. An API key without publish
permission is enough.

REST reference: https://app.shager.ai/api/v1/openapi.json
"""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import time
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Optional
from urllib.parse import quote

from tools.base_tool import (
    BaseTool,
    Determinism,
    ExecutionMode,
    ResourceProfile,
    RetryPolicy,
    ToolResult,
    ToolRuntime,
    ToolStability,
    ToolTier,
)

API_BASE = "https://app.shager.ai/api/v1"
API_KEY_ENV = "SHAGER_API_KEY"
WORKSPACE_ENV = "SHAGER_WORKSPACE_ID"

MAX_BYTES = 2 * 1024**3
# Longest YouTube Short. A longer or landscape render has to go up as a regular video.
SHORT_MAX_SECONDS = 180
API_TIMEOUT = (15, 60)
UPLOAD_TIMEOUT = (30, 900)
# Issues that appear only because the video has not been uploaded yet.
NO_MEDIA_CODES = {"needsMedia", "needsVideo"}
VIDEO_TYPES = {".mp4": "video/mp4", ".m4v": "video/mp4", ".mov": "video/quicktime", ".webm": "video/webm"}
IMAGE_TYPES = {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"}
# Per-account fields passed through to Shager. Timing fields are left out on purpose.
ACCOUNT_FIELDS = {
    "channel_id",
    "caption",
    "first_comment",
    "format",
    "fit_shape",
    "fit_length",
    "ai_generated",
    "tiktok_privacy",
    "tiktok_allow_comment",
    "tiktok_allow_duet",
    "tiktok_allow_stitch",
    "tiktok_commercial",
    "tiktok_brand_organic",
    "tiktok_brand_content",
    "youtube_title",
    "youtube_privacy",
    "youtube_made_for_kids",
    "youtube_tags",
    "youtube_playlist_id",
    "pinterest_board_id",
    "pinterest_title",
    "video_title",
}


class ShagerError(Exception):
    def __init__(self, message: str, unclear: bool = False):
        super().__init__(message)
        # True when the server may have acted on the request although no clear answer arrived.
        self.unclear = unclear


class ShagerDraft(BaseTool):
    name = "shager_draft"
    version = "0.1.0"
    tier = ToolTier.PUBLISH
    capability = "publish"
    provider = "shager"
    stability = ToolStability.EXPERIMENTAL
    execution_mode = ExecutionMode.SYNC
    determinism = Determinism.STOCHASTIC
    runtime = ToolRuntime.API

    dependencies = [f"env:{API_KEY_ENV}", "python:requests"]
    install_instructions = (
        "Create an account at https://app.shager.ai, connect your social accounts there, and create an API key "
        f"on https://app.shager.ai/dashboard/agents. Set {API_KEY_ENV} in .env. The key does not need publish "
        f"permission. Optional: {WORKSPACE_ENV} for a default workspace."
    )

    agent_skills = []

    capabilities = ["social_draft", "write_publish_log"]
    supports = {
        "uploads": True,
        "multi_platform": True,
        "video": True,
        "drafts": True,
        "publishes": False,
        "scheduling": False,
        "local_offline": False,
    }
    best_for = [
        "handing a finished render to a person who reviews and schedules it for several social accounts",
        "one video with a different caption per account (YouTube, TikTok, X, LinkedIn, Pinterest, Bluesky, "
        "Telegram, Mastodon, Tumblr)",
    ]
    not_good_for = [
        "publishing without a person: this tool only saves drafts",
        "offline hand-off without an account (use export_bundle)",
        "Facebook, Instagram and Threads without early access: Shager is waiting for Meta's approval",
    ]

    input_schema = {
        "type": "object",
        "additionalProperties": False,
        "properties": {
            "action": {
                "type": "string",
                "enum": ["list_accounts", "save_draft"],
                "default": "save_draft",
                "description": "list_accounts shows workspaces, accounts and each account's own rules. Call it first.",
            },
            "video_path": {
                "type": "string",
                "description": "Final render (render_report.outputs[].path). Required for save_draft.",
            },
            "title": {
                "type": "string",
                "maxLength": 100,
                "description": "YouTube title and the draft's name in Shager. Required for save_draft.",
            },
            "description": {
                "type": "string",
                "description": "Caption for every account that has none of its own. Defaults to the title.",
            },
            "hashtags": {
                "type": "array",
                "items": {"type": "string"},
                "description": "Added to the end of the shared caption.",
            },
            "tags": {"type": "array", "items": {"type": "string"}, "description": "YouTube tags."},
            "thumbnail_path": {"type": "string", "description": "Cover image: JPEG, PNG or WebP."},
            "workspace_id": {
                "type": "string",
                "description": f"Defaults to ${WORKSPACE_ENV}, or to the only workspace there is.",
            },
            "accounts": {
                "type": "array",
                "minItems": 1,
                "description": (
                    "The accounts the user picked, required for save_draft: [{channel_id, ...}]. TikTok needs "
                    "tiktok_privacy, one of the account's privacy_options. Pinterest needs pinterest_board_id."
                ),
                "items": {
                    "type": "object",
                    "required": ["channel_id"],
                    "additionalProperties": False,
                    "properties": {name: {} for name in sorted(ACCOUNT_FIELDS)},
                },
            },
            "visibility": {
                "type": "string",
                "enum": ["public", "private", "unlisted"],
                "default": "private",
                "description": "YouTube only.",
            },
            "made_for_kids": {
                "type": "boolean",
                "description": "YouTube requires this declaration. Ask the user, don't guess.",
            },
            "ai_generated": {
                "type": "boolean",
                "description": (
                    "Sets each network's own AI label. Ask the user when the render shows realistic AI-made "
                    "people, places or voices."
                ),
            },
            "media_id": {
                "type": "string",
                "description": "Reuse the video uploaded by an earlier call that stopped on issues.",
            },
            "dry_run": {
                "type": "boolean",
                "description": "Check the accounts, text and settings. Uploads and saves nothing.",
            },
        },
    }
    output_schema = {
        "type": "object",
        "properties": {
            "publish_log": {"type": "object"},
            "post_id": {"type": "string"},
            "media_id": {"type": "string"},
            "issues": {"type": "array", "items": {"type": "object"}},
            "preview": {"type": "array", "items": {"type": "object"}},
            "workspaces": {"type": "array", "items": {"type": "object"}},
        },
    }

    resource_profile = ResourceProfile(cpu_cores=1, ram_mb=256, vram_mb=0, disk_mb=0, network_required=True)
    # The tool repeats a request itself only where that cannot save a second draft.
    retry_policy = RetryPolicy(max_retries=0)
    side_effects = [
        "uploads the video, and the thumbnail if given, to Shager's storage",
        "saves a draft post in the user's Shager workspace; nothing is published",
    ]
    user_visible_verification = [
        "Open the draft in Shager and check the video, the accounts and each caption before scheduling it",
    ]

    # ---- Estimates ----

    def estimate_cost(self, inputs: dict[str, Any]) -> float:
        # No charge per call. Plans and limits: https://shager.ai/llms.txt
        return 0.0

    def estimate_runtime(self, inputs: dict[str, Any]) -> float:
        return 5.0 if inputs.get("dry_run") or inputs.get("action") == "list_accounts" else 60.0

    # ---- HTTP ----

    @staticmethod
    def _call(method: str, path: str, body: Optional[dict] = None, key: Optional[str] = None) -> Any:
        import requests

        headers = {"Authorization": f"Bearer {os.environ.get(API_KEY_ENV, '').strip()}"}
        if key:
            headers["Idempotency-Key"] = key
        try:
            resp = requests.request(method, f"{API_BASE}{path}", json=body, headers=headers, timeout=API_TIMEOUT)
        except requests.RequestException as exc:
            raise ShagerError(f"No answer from Shager ({type(exc).__name__})", unclear=True) from exc
        try:
            payload = resp.json()
        except ValueError:
            payload = None
        if resp.status_code < 400 and isinstance(payload, dict) and "data" in payload:
            return payload["data"]
        error = payload.get("error") if isinstance(payload, dict) else None
        error = error if isinstance(error, dict) else {}
        raise ShagerError(
            str(error.get("message") or f"Shager answered HTTP {resp.status_code}"),
            unclear=not 400 <= resp.status_code < 500 or error.get("code") == "idempotency_in_progress",
        )

    def _rows(self, path: str) -> list[dict[str, Any]]:
        data = self._call("GET", path)
        return data["items"] if isinstance(data, dict) else data

    def _upload(self, workspace: str, path: Path, mime: str) -> str:
        """Reserve space, send the bytes straight to storage, and finish. Returns the media id."""
        import requests

        slot = self._call(
            "POST",
            f"{workspace}/media/uploads",
            {"file_name": path.name[-200:], "mime_type": mime, "size_bytes": path.stat().st_size},
        )
        try:
            with open(path, "rb") as fh:
                # A signed address, not Shager's API: the API key must not go there.
                resp = requests.put(
                    slot["upload_url"], data=fh, headers=slot["headers"], timeout=UPLOAD_TIMEOUT, allow_redirects=False
                )
        except requests.RequestException as exc:
            raise ShagerError(f"The upload of {path.name} was cut off ({type(exc).__name__}). Run it again.") from exc
        if not 200 <= resp.status_code < 300:
            raise ShagerError(f"Storage answered HTTP {resp.status_code} to {path.name}. Run it again.")
        self._call("POST", f"{workspace}/media/uploads/{quote(slot['media_id'], safe='')}/complete", {})
        return slot["media_id"]

    def _save(self, workspace: str, body: dict[str, Any]) -> dict[str, Any]:
        """Create the draft. An unclear failure repeats the same key and body, which cannot save a second one."""
        key = "openmontage-" + hashlib.sha256(json.dumps(body, sort_keys=True).encode("utf-8")).hexdigest()
        for wait in (2, 5):
            try:
                return self._call("POST", f"{workspace}/posts", body, key=key)
            except ShagerError as exc:
                if not exc.unclear:
                    raise
                time.sleep(wait)
        return self._call("POST", f"{workspace}/posts", body, key=key)

    # ---- Planning ----

    @staticmethod
    def _youtube_format(video: Path) -> Optional[str]:
        """SHORT or VIDEO from the render itself; None when it can't be measured, so Shager decides."""
        command = [
            "ffprobe", "-v", "error", "-select_streams", "v:0",
            "-show_entries", "stream=width,height:stream_side_data=rotation:format=duration",
            "-of", "json", str(video),
        ]  # fmt: skip
        try:
            out = subprocess.run(command, capture_output=True, text=True, encoding="utf-8", timeout=60, check=True)
            probe = json.loads(out.stdout)
            stream = probe["streams"][0]
            width, height = int(stream["width"]), int(stream["height"])
            if any(abs(int(d.get("rotation", 0))) % 180 == 90 for d in stream.get("side_data_list", [])):
                width, height = height, width
            seconds = float(probe["format"]["duration"])
        except (OSError, subprocess.SubprocessError, ValueError, KeyError, IndexError, TypeError):
            return None
        return "VIDEO" if width > height or seconds > SHORT_MAX_SECONDS else "SHORT"

    def _workspace_id(self, inputs: dict[str, Any]) -> str:
        chosen = inputs.get("workspace_id") or os.environ.get(WORKSPACE_ENV, "").strip()
        if chosen:
            return chosen
        workspaces = self._rows("/workspaces")
        if len(workspaces) == 1:
            return workspaces[0]["id"]
        names = ", ".join(f"{w.get('name')} ({w['id']})" for w in workspaces) or "none"
        raise ShagerError(f"Pick a workspace with workspace_id. Available: {names}")

    @staticmethod
    def _input_problem(inputs: dict[str, Any]) -> Optional[str]:
        for field in ("video_path", "title", "accounts"):
            if not inputs.get(field):
                return f"{field} is required for save_draft"
        if len(inputs["title"]) > 100:
            return f"title has {len(inputs['title'])} characters; YouTube takes up to 100"
        ids = []
        for account in inputs["accounts"]:
            if not isinstance(account, dict) or not account.get("channel_id"):
                return "every entry in accounts needs a channel_id"
            extra = sorted(set(account) - ACCOUNT_FIELDS)
            if extra:
                return f"accounts: unsupported field(s) {', '.join(extra)}"
            ids.append(account["channel_id"])
        if len(set(ids)) != len(ids):
            return "accounts lists the same channel_id twice"
        for field, types in (("video_path", VIDEO_TYPES), ("thumbnail_path", IMAGE_TYPES)):
            if not inputs.get(field):
                continue
            path = Path(inputs[field]).expanduser()
            if not path.is_file():
                return f"{field} not found: {path}"
            if path.suffix.lower() not in types:
                return f"{field} must be one of {', '.join(types)}"
            if not 0 < path.stat().st_size <= MAX_BYTES:
                return f"{field} is empty or over 2 GB: {path}"
        return None

    def _body(self, inputs: dict[str, Any], channels: dict[str, dict], video: Path) -> dict[str, Any]:
        hashtags = " ".join("#" + tag.strip("# ") for tag in inputs.get("hashtags") or [] if tag.strip("# "))
        body: dict[str, Any] = {
            "channel_ids": list(channels),
            "caption": "\n\n".join(part for part in (inputs.get("description") or inputs["title"], hashtags) if part),
            "label": inputs["title"],
        }
        if inputs.get("ai_generated") is not None:
            body["ai_generated"] = inputs["ai_generated"]
        youtube_format = None
        if any(c["network"] == "YOUTUBE" for c in channels.values()):
            youtube_format = self._youtube_format(video)
            body["youtube_title"] = inputs["title"]
            body["youtube_privacy"] = inputs.get("visibility") or "private"
            if inputs.get("made_for_kids") is not None:
                body["youtube_made_for_kids"] = inputs["made_for_kids"]
            if inputs.get("tags"):
                body["youtube_tags"] = inputs["tags"]
        per_channel = []
        for account in inputs["accounts"]:
            entry = dict(account)
            # Shager treats a YouTube post as a Short unless told otherwise.
            if youtube_format and channels[account["channel_id"]]["network"] == "YOUTUBE":
                entry.setdefault("format", youtube_format)
            if len(entry) > 1:
                per_channel.append(entry)
        if per_channel:
            body["per_channel"] = per_channel
        return body

    @staticmethod
    def _preview(body: dict[str, Any], channels: dict[str, dict]) -> list[dict[str, Any]]:
        own = {entry["channel_id"]: entry for entry in body.get("per_channel", [])}
        rows = []
        for channel_id, channel in channels.items():
            entry = own.get(channel_id, {})
            row = {
                "platform": channel["network"].lower(),
                "account": channel.get("handle") or channel.get("name"),
                "caption": entry.get("caption") or body["caption"],
            }
            if channel["network"] == "YOUTUBE":
                row["title"] = entry.get("youtube_title") or body["youtube_title"]
                row["visibility"] = entry.get("youtube_privacy") or body["youtube_privacy"]
            if entry.get("format"):
                row["format"] = entry["format"]
            rows.append(row)
        return rows

    # ---- Execution ----

    def execute(self, inputs: dict[str, Any]) -> ToolResult:
        started = time.time()
        unknown = sorted(set(inputs) - set(self.input_schema["properties"]))
        if unknown:
            return ToolResult(
                success=False,
                error=f"Unsupported input(s): {', '.join(unknown)}. This tool only saves drafts; the user schedules them in Shager.",
            )
        if not os.environ.get(API_KEY_ENV, "").strip():
            return ToolResult(success=False, error=f"{API_KEY_ENV} is not set. {self.install_instructions}")
        actions = {"list_accounts": self._list_accounts, "save_draft": self._save_draft}
        action = inputs.get("action", "save_draft")
        if action not in actions:
            return ToolResult(success=False, error=f"Unknown action: {action}")
        # Filled as the work goes on, so a failure still reports what was already uploaded.
        data: dict[str, Any] = {}
        try:
            error = actions[action](inputs, data)
        except ShagerError as exc:
            error = str(exc)
        return ToolResult(
            success=error is None, data=data, error=error, duration_seconds=round(time.time() - started, 2)
        )

    def _list_accounts(self, inputs: dict[str, Any], data: dict[str, Any]) -> Optional[str]:
        workspaces = self._rows("/workspaces")
        chosen = inputs.get("workspace_id") or os.environ.get(WORKSPACE_ENV, "").strip()
        if chosen:
            workspaces = [w for w in workspaces if w["id"] == chosen]
            if not workspaces:
                return f"No workspace {chosen} for this API key"
        data["workspaces"] = [
            {
                "id": w["id"],
                "name": w.get("name"),
                "accounts": self._rows(f"/workspaces/{quote(w['id'], safe='')}/channels"),
            }
            for w in workspaces
        ]
        return None

    def _save_draft(self, inputs: dict[str, Any], data: dict[str, Any]) -> Optional[str]:
        problem = self._input_problem(inputs)
        if problem:
            return problem
        video = Path(inputs["video_path"]).expanduser()
        workspace_id = self._workspace_id(inputs)
        workspace = f"/workspaces/{quote(workspace_id, safe='')}"

        available = {c["id"]: c for c in self._rows(f"{workspace}/channels")}
        channels = {}
        for account in inputs["accounts"]:
            channel = available.get(account["channel_id"])
            if channel is None:
                return f"No account {account['channel_id']} in workspace {workspace_id}"
            if channel.get("status") != "ACTIVE":
                return (
                    f"{channel['network']} account {channel.get('name')} is {channel.get('status')}. "
                    "The user has to reconnect or resume it in Shager."
                )
            channels[channel["id"]] = channel

        body = self._body(inputs, channels, video)
        data["preview"] = self._preview(body, channels)

        # Checked before the upload, so a wrong setting doesn't cost the user a long wait.
        report = self._call("POST", f"{workspace}/posts/validate", body)
        issues = [i for i in report.get("issues", []) if i.get("code") not in NO_MEDIA_CODES]
        if not issues and not inputs.get("dry_run"):
            data["media_id"] = inputs.get("media_id") or self._upload(
                workspace, video, VIDEO_TYPES[video.suffix.lower()]
            )
            body["media_ids"] = [data["media_id"]]
            if inputs.get("thumbnail_path"):
                cover = Path(inputs["thumbnail_path"]).expanduser()
                body["cover_media_id"] = self._upload(workspace, cover, IMAGE_TYPES[cover.suffix.lower()])
            report = self._call("POST", f"{workspace}/posts/validate", body)
            issues = report.get("issues", [])
        data["issues"] = issues
        data["warnings"] = report.get("warnings", [])
        if issues:
            messages = "; ".join(str(i.get("message") or i.get("code")) for i in issues)
            return f"No draft was saved. Fix and run again: {messages}"
        if inputs.get("dry_run"):
            return None

        post = self._save(workspace, body)
        data["post_id"] = post["id"]
        if post.get("status") != "DRAFT":
            return f"Expected a draft, but Shager reports {post.get('status')}. Check post {post['id']} in Shager."
        data["publish_log"] = self._publish_log(inputs, data, workspace_id)
        return None

    @staticmethod
    def _publish_log(inputs: dict[str, Any], data: dict[str, Any], workspace_id: str) -> dict[str, Any]:
        from schemas.artifacts import validate_artifact

        now = datetime.now(timezone.utc).isoformat()
        entries = []
        for row in data["preview"]:
            entry: dict[str, Any] = {
                "platform": row["platform"],
                "status": "draft",
                "timestamp": now,
                "metadata_used": {
                    "title": row.get("title") or inputs["title"],
                    "description": row["caption"],
                    "hashtags": list(inputs.get("hashtags") or []),
                },
            }
            if row.get("visibility"):
                entry["visibility"] = row["visibility"]
            entries.append(entry)
        log = {
            "version": "1.0",
            "entries": entries,
            "metadata": {
                "provider": "shager",
                "workspace_id": workspace_id,
                "post_id": data["post_id"],
                "accounts": [row["account"] for row in data["preview"]],
            },
        }
        validate_artifact("publish_log", log)
        return log
