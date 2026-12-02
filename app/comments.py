from __future__ import annotations

import re
from typing import Any

MAX_COMMENTS = 4
MAX_COMMENT_CHARS = 240
SENTENCE_END = (".", "!", "?", "…")
DEFAULT_AUTHOR = "netizen_vn"


def trim_comment(text: str, limit: int = MAX_COMMENT_CHARS) -> str:
    compact = re.sub(r"\s+", " ", text or "").strip()
    if len(compact) <= limit:
        return compact
    cut = compact[:limit]
    boundary = cut.rfind(" ")
    if boundary > limit * 0.6:
        cut = cut[:boundary]
    return cut.rstrip(" ,;:-") + "…"


def normalize_comments(data: dict[str, Any]) -> list[dict[str, str]]:
    result: list[dict[str, str]] = []
    for item in data.get("comments") or []:
        if not isinstance(item, dict):
            continue
        text = trim_comment(str(item.get("text") or ""))
        if not text:
            continue
        name = str(item.get("username") or item.get("name") or "").strip().lstrip("@")
        result.append({"name": name or DEFAULT_AUTHOR, "text": text})
    if not result:
        reply_text = trim_comment(str(data.get("reply_text") or ""))
        if reply_text:
            reply_name = str(data.get("reply_name") or "").strip().lstrip("@")
            result.append({"name": reply_name or DEFAULT_AUTHOR, "text": reply_text})
    return result[:MAX_COMMENTS]


def join_narration(parts: list[str]) -> str:
    pieces: list[str] = []
    for part in parts:
        cleaned = (part or "").strip()
        if not cleaned:
            continue
        if not cleaned.endswith(SENTENCE_END):
            cleaned += "."
        pieces.append(cleaned)
    return " ".join(pieces)
