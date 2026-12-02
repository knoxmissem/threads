from __future__ import annotations

import json
import re
from typing import Any, Iterator
from urllib.parse import urlparse

from bs4 import BeautifulSoup

EMOJI_PATTERN = re.compile(
    "["
    "\U0001F000-\U0001FAFF"
    "\U00002600-\U000027BF"
    "\U00002B00-\U00002BFF"
    "\U0000FE00-\U0000FE0F"
    "\U0000200D"
    "\U000020E3"
    "\U0000E000-\U0000F8FF"
    "]+"
)
URL_PATTERN = re.compile(r"https?://\S+")
JSON_GUARD_PREFIX = "for (;;);"
POST_CODE_PATTERN = re.compile(r"/post/([A-Za-z0-9_-]+)")
HANDLE_PATTERN = re.compile(r"/@([A-Za-z0-9_.]+)")


def normalize_threads_url(url: str) -> str:
    url = (url or "").strip()
    if not url:
        return ""
    if not url.startswith(("http://", "https://")):
        url = "https://" + url
    parsed = urlparse(url)
    if "threads.com" in parsed.netloc.lower():
        parsed = parsed._replace(netloc="www.threads.net")
    return parsed.geturl()


def is_threads_url(url: str) -> bool:
    host = urlparse(url).netloc.lower()
    return "threads.net" in host or "threads.com" in host


def extract_handle(url: str) -> str:
    match = HANDLE_PATTERN.search(url)
    return match.group(1) if match else ""


def extract_post_code(url: str) -> str:
    match = POST_CODE_PATTERN.search(urlparse(url).path)
    return match.group(1) if match else ""


def clean_comment_text(value: str) -> str:
    text = EMOJI_PATTERN.sub("", value or "")
    text = URL_PATTERN.sub("", text)
    text = re.sub(r"[ \t]+", " ", text)
    text = re.sub(r"\n{3,}", "\n\n", text)
    return text.strip()


def format_count(value: Any, default: str = "") -> str:
    if value is None or value == "":
        return default
    try:
        number = int(value)
    except (TypeError, ValueError):
        return str(value)
    if number >= 1_000_000:
        return f"{number / 1_000_000:.1f}M".replace(".0M", "M")
    if number >= 1_000:
        return f"{number / 1_000:.1f}K".replace(".0K", "K")
    return str(number)


def parse_json_text(raw: str) -> Any | None:
    body = (raw or "").strip()
    if body.startswith(JSON_GUARD_PREFIX):
        body = body[len(JSON_GUARD_PREFIX):]
    if not body or body[0] not in "{[":
        return None
    try:
        return json.loads(body)
    except ValueError:
        return None


def extract_payloads(html: str) -> list[Any]:
    soup = BeautifulSoup(html or "", "html.parser")
    payloads: list[Any] = []
    for script in soup.find_all("script", attrs={"type": "application/json"}):
        raw = script.string or script.get_text() or ""
        if "thread_items" not in raw and "text_post_app_info" not in raw and "caption" not in raw:
            continue
        payload = parse_json_text(raw)
        if payload is not None:
            payloads.append(payload)
    return payloads


def parse_open_graph(html: str) -> dict[str, str]:
    soup = BeautifulSoup(html or "", "html.parser")
    result = {"title": "", "description": "", "image": ""}
    for meta in soup.find_all("meta"):
        prop = (meta.get("property") or meta.get("name") or "").lower()
        content = (meta.get("content") or "").strip()
        if not content:
            continue
        if prop == "og:title":
            result["title"] = content
        elif prop in ("og:description", "description") and not result["description"]:
            result["description"] = content
        elif prop == "og:image":
            result["image"] = content
    return result


def _iter_nodes(root: Any) -> Iterator[dict[str, Any]]:
    stack: list[Any] = [root]
    while stack:
        current = stack.pop()
        if isinstance(current, dict):
            yield current
            stack.extend(reversed(list(current.values())))
        elif isinstance(current, list):
            stack.extend(reversed(current))


def _post_from_item(item: Any) -> dict[str, Any] | None:
    if not isinstance(item, dict):
        return None
    post = item.get("post") if isinstance(item.get("post"), dict) else item
    user = post.get("user")
    if not isinstance(user, dict) or not user.get("username"):
        return None
    caption = post.get("caption")
    if isinstance(caption, dict):
        text = caption.get("text") or ""
    elif isinstance(caption, str):
        text = caption
    else:
        text = ""
    info = post.get("text_post_app_info")
    if not isinstance(info, dict):
        info = {}
    if not text and not info and "caption" not in post:
        return None
    candidates = (post.get("image_versions2") or {}).get("candidates") or []
    image_url = ""
    if isinstance(candidates, list) and candidates and isinstance(candidates[0], dict):
        image_url = candidates[0].get("url") or ""
    reply_to = info.get("reply_to_author")
    reply_to_username = reply_to.get("username", "") if isinstance(reply_to, dict) else ""
    is_reply: bool | None = None
    if "is_reply" in info:
        is_reply = bool(info.get("is_reply"))
    elif reply_to_username:
        is_reply = True
    username = str(user.get("username"))
    return {
        "key": str(post.get("pk") or post.get("id") or post.get("code") or f"{username}:{text[:48]}"),
        "code": str(post.get("code") or ""),
        "username": username,
        "display_name": user.get("full_name") or username,
        "avatar_url": user.get("profile_pic_url") or "",
        "verified": bool(user.get("is_verified", False)),
        "text": text,
        "likes": post.get("like_count"),
        "replies": info.get("direct_reply_count"),
        "reposts": info.get("repost_count"),
        "image_url": image_url,
        "is_reply": is_reply,
        "reply_to": reply_to_username,
    }


def _thread_groups(payloads: list[Any]) -> list[list[dict[str, Any]]]:
    groups: list[list[dict[str, Any]]] = []
    seen: set[tuple[str, ...]] = set()
    for payload in payloads:
        for node in _iter_nodes(payload):
            items = node.get("thread_items")
            if not isinstance(items, list) or not items:
                continue
            posts = [post for post in (_post_from_item(i) for i in items) if post]
            if not posts:
                continue
            signature = tuple(p["key"] for p in posts)
            if signature in seen:
                continue
            seen.add(signature)
            groups.append(posts)
    return groups


def _first_standalone_post(payloads: list[Any]) -> dict[str, Any] | None:
    for payload in payloads:
        for node in _iter_nodes(payload):
            post = _post_from_item(node)
            if post and post["text"]:
                return post
    return None


def _likes_value(post: dict[str, Any]) -> int:
    try:
        return int(post.get("likes") or 0)
    except (TypeError, ValueError):
        return 0


def _as_comment(post: dict[str, Any], main_username: str) -> dict[str, Any]:
    likes = _likes_value(post)
    return {
        "id": post["key"],
        "username": post["username"],
        "display_name": post["display_name"],
        "text": clean_comment_text(post["text"]),
        "likes": format_count(likes, "0"),
        "likes_count": likes,
        "is_author": post["username"].lower() == main_username.lower(),
    }


def parse_thread(payloads: list[Any], target_code: str, comment_limit: int = 30) -> dict[str, Any]:
    groups = _thread_groups(payloads)
    main_group: list[dict[str, Any]] | None = None
    main_post: dict[str, Any] | None = None

    for group in groups:
        for post in group:
            if target_code and post["code"] == target_code:
                main_group, main_post = group, post
                break
        if main_post:
            break

    if main_post is None and groups:
        main_group = groups[0]
        main_post = main_group[0]

    if main_post is None:
        return {"post": _first_standalone_post(payloads), "comments": []}

    comments: list[dict[str, Any]] = []
    seen_keys = {main_post["key"]}
    for group in groups:
        if group is main_group:
            continue
        candidate = next((p for p in group if p["key"] != main_post["key"] and p["code"] != main_post["code"]), None)
        if candidate is None or candidate["key"] in seen_keys:
            continue
        if candidate["is_reply"] is False:
            continue
        if candidate["reply_to"] and candidate["reply_to"].lower() != main_post["username"].lower():
            continue
        comment = _as_comment(candidate, main_post["username"])
        if not comment["text"]:
            continue
        seen_keys.add(candidate["key"])
        comments.append(comment)

    comments.sort(key=lambda c: c["likes_count"], reverse=True)
    return {"post": main_post, "comments": comments[: max(0, comment_limit)]}
