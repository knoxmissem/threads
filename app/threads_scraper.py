from __future__ import annotations

import asyncio
import re
import uuid
from pathlib import Path
from typing import Any

import httpx

from app.threads_browser import USER_AGENT, collect_payloads_sync
from app.threads_parser import (
    extract_handle,
    extract_payloads,
    extract_post_code,
    format_count,
    is_threads_url,
    normalize_threads_url,
    parse_open_graph,
    parse_thread,
)

DEFAULT_LIKES = "12.4K"
DEFAULT_REPLIES = "486"
DEFAULT_REPOSTS = "1.8K"
BLOCKED_STATUS = (401, 403, 429)


async def _download_image(client: httpx.AsyncClient, url: str, dest_dir: Path, prefix: str) -> str:
    if not url:
        return ""
    try:
        resp = await client.get(url, timeout=12.0, follow_redirects=True)
        if resp.status_code != 200 or not resp.content:
            return ""
        content_type = resp.headers.get("content-type", "").lower()
        extension = ".jpg"
        if "png" in content_type:
            extension = ".png"
        elif "webp" in content_type:
            extension = ".webp"
        out_path = dest_dir / f"{prefix}_{uuid.uuid4().hex[:8]}{extension}"
        out_path.write_bytes(resp.content)
        return str(out_path)
    except Exception:
        return ""


def _og_fallback(og: dict[str, str], handle_hint: str) -> tuple[str, str, str]:
    username = handle_hint
    display_name = ""
    text = ""
    title = og.get("title", "")
    description = og.get("description", "")

    full = re.match(r"^(.*?)\s*\(@([A-Za-z0-9_.]+)\)\s+on Threads", title)
    if full:
        display_name = full.group(1).strip()
        username = username or full.group(2).strip()
    else:
        short = re.match(r"^@?([A-Za-z0-9_.]+)\s+on Threads", title)
        if short:
            username = username or short.group(1).strip()
            display_name = username

    if description:
        quoted = re.search(r'on Threads:\s*["“](.*)["”]\s*$', description, re.DOTALL)
        text = quoted.group(1).strip() if quoted else description
    return username, display_name, text


def _blocked_response(username: str, display_name: str, message: str) -> dict[str, Any]:
    return {
        "ok": False,
        "blocked": True,
        "username": username,
        "display_name": display_name or username,
        "comments": [],
        "message": message,
    }


async def fetch_threads_post(
    url: str,
    uploads_dir: Path,
    deep: bool = True,
    comment_limit: int = 30,
) -> dict[str, Any]:
    normalized = normalize_threads_url(url)
    if not normalized or not is_threads_url(normalized):
        return {
            "ok": False,
            "blocked": False,
            "comments": [],
            "message": "Link không hợp lệ. Hãy dán link bài viết dạng https://www.threads.net/@username/post/...",
        }

    handle_hint = extract_handle(normalized)
    target_code = extract_post_code(normalized)
    headers = {
        "User-Agent": USER_AGENT,
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
        "Accept-Language": "vi-VN,vi;q=0.9,en-US;q=0.8,en;q=0.7",
        "Sec-Fetch-Mode": "navigate",
        "Sec-Fetch-Site": "none",
    }

    notes: list[str] = []
    payloads: list[Any] = []
    og: dict[str, str] = {}
    http_status = 0

    try:
        async with httpx.AsyncClient(headers=headers, follow_redirects=True, timeout=15.0) as client:
            try:
                resp = await client.get(normalized)
                http_status = resp.status_code
                if http_status not in BLOCKED_STATUS:
                    payloads.extend(extract_payloads(resp.text))
                    og = parse_open_graph(resp.text)
            except httpx.HTTPError as exc:
                notes.append(f"Kết nối trực tiếp thất bại: {exc}")

            parsed = parse_thread(payloads, target_code, comment_limit)
            if deep or not parsed["post"]:
                browser_payloads, browser_note = await asyncio.to_thread(collect_payloads_sync, normalized)
                if browser_note:
                    notes.append(browser_note)
                payloads.extend(browser_payloads)
                parsed = parse_thread(payloads, target_code, comment_limit)

            post = parsed["post"]
            comments = parsed["comments"]

            username = (post or {}).get("username") or handle_hint
            display_name = (post or {}).get("display_name") or ""
            text = (post or {}).get("text") or ""

            if not text:
                og_username, og_display, og_text = _og_fallback(og, handle_hint)
                username = username or og_username
                display_name = display_name or og_display
                text = og_text

            if not text or "log in" in og.get("title", "").lower() or text.lower().strip() == "threads":
                reason = f" (HTTP {http_status})" if http_status in BLOCKED_STATUS else ""
                suffix = f" {' '.join(notes)}" if notes else ""
                return _blocked_response(
                    username,
                    display_name,
                    f"Threads yêu cầu đăng nhập hoặc chặn truy cập tự động{reason}. "
                    f"Hãy dán nội dung bài viết vào khung bên dưới.{suffix}",
                )

            uploads_dir.mkdir(parents=True, exist_ok=True)
            avatar_url = (post or {}).get("avatar_url") or ""
            post_image_url = (post or {}).get("image_url") or ""
            if not avatar_url and og.get("image") and not post_image_url:
                avatar_url = og["image"]

            avatar_local = await _download_image(client, avatar_url, uploads_dir, "avatar")
            post_image_local = await _download_image(client, post_image_url, uploads_dir, "postimg")
    except Exception as exc:
        return _blocked_response(
            handle_hint,
            "",
            f"Không thể kết nối tới Threads ({exc}). Bạn vẫn có thể nhập hoặc dán nội dung trực tiếp bên dưới.",
        )

    if comments:
        message = f"Đã lấy bài viết và {len(comments)} bình luận."
    else:
        message = "Đã lấy bài viết nhưng chưa quét được bình luận nào."
        if notes:
            message += " " + " ".join(notes)

    return {
        "ok": True,
        "blocked": False,
        "username": username or "threads_user",
        "display_name": display_name or username or "Threads Creator",
        "text": text,
        "verified": bool((post or {}).get("verified", False)),
        "likes": format_count((post or {}).get("likes"), DEFAULT_LIKES),
        "replies": format_count((post or {}).get("replies"), DEFAULT_REPLIES),
        "reposts": format_count((post or {}).get("reposts"), DEFAULT_REPOSTS),
        "avatar_path": avatar_local,
        "post_image_path": post_image_local,
        "comments": comments,
        "notes": notes,
        "message": message,
    }
