from __future__ import annotations

import uuid
from pathlib import Path
from typing import Any

from fastapi import FastAPI, File, HTTPException, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, Field

from app.card_renderer import render_threads_card
from app.presets import SAMPLE_POSTS
from app.threads_scraper import fetch_threads_post
from app.tts_engine import AVAILABLE_VOICES
from app.video_composer import BUILTIN_BACKGROUNDS, compose_threads_video

BASE_DIR = Path(__file__).resolve().parent
STATIC_DIR = BASE_DIR / "static"
WORKSPACE_DIR = BASE_DIR / "workspace"
UPLOADS_DIR = WORKSPACE_DIR / "uploads"
OUTPUTS_DIR = WORKSPACE_DIR / "outputs"
TEMP_DIR = WORKSPACE_DIR / "temp"

for d in (STATIC_DIR, UPLOADS_DIR, OUTPUTS_DIR, TEMP_DIR):
    d.mkdir(parents=True, exist_ok=True)

DIRS = {
    "uploads": UPLOADS_DIR,
    "outputs": OUTPUTS_DIR,
    "temp": TEMP_DIR,
}

app = FastAPI(title="Threads TikTok Studio", version="1.0.0")
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)


class FetchThreadsReq(BaseModel):
    url: str
    deep: bool = True
    comment_limit: int = Field(default=30, ge=1, le=100)


class CommentIn(BaseModel):
    username: str = ""
    text: str = ""


class RenderReq(BaseModel):
    display_name: str = "Minh Anh Daily"
    username: str = "minhanh.writes"
    verified: bool = True
    timestamp: str = "2h"
    part_label: str = ""
    text: str
    tts_text: str = ""
    likes: str = "12.4K"
    replies: str = "486"
    reposts: str = "1.8K"
    reply_name: str = ""
    reply_text: str = ""
    comments: list[CommentIn] = Field(default_factory=list)
    read_reply: bool = True
    theme: str = "light"
    avatar_path: str = ""
    post_image_path: str = ""
    bg_preset: str = "aurora"
    bg_video_path: str = ""
    bg_dim: float = 0.15
    bg_blur: float = 0.0
    bgm_path: str = ""
    bgm_volume: float = 0.16
    voice: str = "vi-VN-HoaiMyNeural"
    rate_pct: int = 8
    subtitle_style: str = "karaoke"
    accent_color: str = "#FFE600"
    subtitle_margin_v: int = 330
    card_position: str = "upper"
    card_mode: str = "full"
    card_intro_sec: float = 4.5
    card_width: int = 940


@app.get("/")
async def index() -> FileResponse:
    return FileResponse(STATIC_DIR / "index.html")


@app.get("/api/config")
async def get_config() -> dict[str, Any]:
    outputs = sorted(OUTPUTS_DIR.glob("*.mp4"), key=lambda p: p.stat().st_mtime, reverse=True)
    return {
        "voices": AVAILABLE_VOICES,
        "backgrounds": BUILTIN_BACKGROUNDS,
        "samples": SAMPLE_POSTS,
        "recent_outputs": [
            {
                "name": p.name,
                "url": f"/outputs/{p.name}",
                "size_mb": round(p.stat().st_size / (1024 * 1024), 2),
            }
            for p in outputs[:12]
        ],
    }


@app.post("/api/fetch-threads")
async def api_fetch_threads(req: FetchThreadsReq) -> dict[str, Any]:
    return await fetch_threads_post(req.url, UPLOADS_DIR, deep=req.deep, comment_limit=req.comment_limit)


@app.post("/api/upload")
async def api_upload(kind: str = "misc", file: UploadFile = File(...)) -> dict[str, Any]:
    suffix = Path(file.filename or "").suffix.lower() or ".bin"
    safe_kind = "".join(c for c in kind if c.isalnum() or c in ("-", "_")) or "misc"
    filename = f"{safe_kind}_{uuid.uuid4().hex[:8]}{suffix}"
    dest = UPLOADS_DIR / filename
    content = await file.read()
    dest.write_bytes(content)
    return {
        "ok": True,
        "path": str(dest),
        "url": f"/uploads/{filename}",
        "filename": file.filename,
        "size_mb": round(len(content) / (1024 * 1024), 2),
    }


@app.post("/api/preview-card")
async def api_preview_card(req: RenderReq) -> dict[str, Any]:
    preview_id = f"preview_{uuid.uuid4().hex[:8]}"
    out_png = TEMP_DIR / f"{preview_id}.png"
    render_threads_card(req.model_dump(), out_png, target_width=req.card_width)
    return {"ok": True, "url": f"/temp/{out_png.name}"}


@app.post("/api/render")
async def api_render(req: RenderReq) -> dict[str, Any]:
    if not req.text.strip():
        raise HTTPException(status_code=400, detail="Nội dung bài viết không được để trống.")
    payload = req.model_dump()
    payload["job_id"] = uuid.uuid4().hex[:10]
    try:
        result = await compose_threads_video(payload, DIRS)
        return {"ok": True, **result}
    except Exception as exc:
        raise HTTPException(status_code=500, detail=str(exc)) from exc


app.mount("/static", StaticFiles(directory=str(STATIC_DIR)), name="static")
app.mount("/uploads", StaticFiles(directory=str(UPLOADS_DIR)), name="uploads")
app.mount("/outputs", StaticFiles(directory=str(OUTPUTS_DIR)), name="outputs")
app.mount("/temp", StaticFiles(directory=str(TEMP_DIR)), name="temp")
