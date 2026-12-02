from __future__ import annotations

import asyncio
import subprocess
from pathlib import Path
from typing import Any

import imageio_ffmpeg

from app.card_renderer import render_threads_card
from app.comments import join_narration, normalize_comments
from app.tts_engine import synthesize_tts_and_subtitles

BUILTIN_BACKGROUNDS = [
    {"id": "aurora", "label": "Aurora Neon (Tím - Xanh cực quang)"},
    {"id": "midnight", "label": "Midnight Flow (Tối sang trọng)"},
    {"id": "sunset", "label": "Warm Sunset (Hoàng hôn chill)"},
]


def get_ffmpeg_bin() -> str:
    return imageio_ffmpeg.get_ffmpeg_exe()


def _run_ffmpeg(args: list[str], cwd: Path | None = None) -> None:
    ffmpeg = get_ffmpeg_bin()
    cmd = [ffmpeg, "-y", "-hide_banner", "-loglevel", "error", *args]
    proc = subprocess.run(
        cmd,
        cwd=str(cwd) if cwd else None,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
        text=True,
        encoding="utf-8",
        errors="replace",
    )
    if proc.returncode != 0:
        raise RuntimeError(f"FFmpeg lỗi ({proc.returncode}): {proc.stderr.strip()}")


def ensure_builtin_background(preset_id: str, cache_dir: Path) -> Path:
    cache_dir.mkdir(parents=True, exist_ok=True)
    out_mp4 = cache_dir / f"builtin_bg_{preset_id}.mp4"
    if out_mp4.exists() and out_mp4.stat().st_size > 10_000:
        return out_mp4

    if preset_id == "midnight":
        expr = (
            "r='22+12*sin(T*1.047+X/130)*cos(Y/170)':"
            "g='24+14*sin(T*1.047+Y/150)':"
            "b='54+32*cos(T*1.047-X/140+Y/190)'"
        )
    elif preset_id == "sunset":
        expr = (
            "r='125+55*sin(T*1.047+Y/190)':"
            "g='52+28*cos(T*1.047+X/150+Y/210)':"
            "b='82+42*sin(T*1.047-X/160)'"
        )
    else:
        expr = (
            "r='58+38*sin(T*1.047+X/130+Y/190)':"
            "g='56+42*cos(T*1.047-Y/170+X/150)':"
            "b='128+64*sin(T*1.047+Y/150)'"
        )

    _run_ffmpeg([
        "-f", "lavfi",
        "-i", f"color=c=black:s=360x640:r=30:d=6,geq={expr}",
        "-vf", "scale=1080:1920:flags=bicubic,gblur=sigma=18",
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-preset", "veryfast",
        "-crf", "21",
        str(out_mp4),
    ])
    return out_mp4


async def compose_threads_video(payload: dict[str, Any], dirs: dict[str, Path]) -> dict[str, Any]:
    job_id = payload["job_id"]
    job_dir = dirs["temp"] / job_id
    job_dir.mkdir(parents=True, exist_ok=True)

    narration = (payload.get("tts_text") or payload.get("text") or "").strip()
    comments = normalize_comments(payload)
    if comments and payload.get("read_reply", True):
        narration = join_narration([narration, *[item["text"] for item in comments]])

    margin_v = int(payload.get("subtitle_margin_v", 330))
    tts_res = await synthesize_tts_and_subtitles(
        text=narration,
        voice=payload.get("voice", "vi-VN-HoaiMyNeural"),
        rate_pct=int(payload.get("rate_pct", 8)),
        job_dir=job_dir,
        subtitle_style=payload.get("subtitle_style", "karaoke"),
        accent_hex=payload.get("accent_color", "#FFE600"),
        margin_v=margin_v,
    )

    duration_s = max(3.5, tts_res["duration_ms"] / 1000.0 + 0.4)

    card_width = int(payload.get("card_width", 940))
    card_png = await asyncio.to_thread(
        render_threads_card,
        payload,
        job_dir / "card.png",
        card_width,
    )

    bg_video_path = payload.get("bg_video_path") or ""
    if bg_video_path and Path(bg_video_path).exists():
        bg_src = Path(bg_video_path)
    else:
        preset = payload.get("bg_preset", "aurora")
        bg_src = await asyncio.to_thread(ensure_builtin_background, preset, dirs["temp"])

    bgm_path = payload.get("bgm_path") or ""
    has_bgm = bool(bgm_path and Path(bgm_path).exists())
    has_voice = bool(tts_res["has_voice"] and tts_res["audio_path"])
    bgm_vol = max(0.0, min(1.0, float(payload.get("bgm_volume", 0.16))))

    out_mp4 = dirs["outputs"] / f"threads_tiktok_{job_id}.mp4"
    out_mp4.parent.mkdir(parents=True, exist_ok=True)

    dim = float(payload.get("bg_dim", 0.15))
    blur = float(payload.get("bg_blur", 0.0))
    bg_filters = [
        "scale=1080:1920:force_original_aspect_ratio=increase",
        "crop=1080:1920",
        "fps=30",
        "setsar=1",
    ]
    if dim > 0.01:
        bg_filters.append(f"eq=brightness={-min(0.55, dim):.2f}")
    if blur > 0.2:
        bg_filters.append(f"gblur=sigma={min(25.0, blur):.1f}")

    card_pos = payload.get("card_position", "upper")
    if card_pos == "center":
        y_expr = "(H-h)/2-90"
    elif card_pos == "top":
        y_expr = "120"
    else:
        y_expr = "230"

    card_mode = payload.get("card_mode", "full")
    card_intro_sec = float(payload.get("card_intro_sec", 4.5))
    if card_mode == "intro":
        fade_out_start = max(1.5, min(duration_s - 0.6, card_intro_sec))
        card_fx = (
            f"format=rgba,"
            f"fade=t=in:st=0:d=0.35:alpha=1,"
            f"fade=t=out:st={fade_out_start:.2f}:d=0.45:alpha=1"
        )
    else:
        card_fx = "format=rgba,fade=t=in:st=0:d=0.35:alpha=1"

    inputs: list[str] = [
        "-stream_loop", "-1", "-i", str(bg_src),
        "-loop", "1", "-i", str(card_png),
    ]

    voice_idx = None
    bgm_idx = None
    if has_voice:
        voice_idx = 2
        inputs.extend(["-i", str(tts_res["audio_path"])])
    if has_bgm:
        bgm_idx = 3 if has_voice else 2
        inputs.extend(["-stream_loop", "-1", "-i", str(Path(bgm_path))])

    filter_parts = [
        f"[0:v]{','.join(bg_filters)}[bg]",
        f"[1:v]{card_fx}[card]",
        f"[bg][card]overlay=(W-w)/2:{y_expr}:shortest=0[withcard]",
        "[withcard]ass=sub.ass[vout]",
    ]

    fade_audio_st = max(0.5, duration_s - 0.8)
    if has_voice and has_bgm:
        filter_parts.append(f"[{voice_idx}:a]apad,atrim=0:{duration_s:.3f}[va]")
        filter_parts.append(
            f"[{bgm_idx}:a]volume={bgm_vol:.2f},atrim=0:{duration_s:.3f},"
            f"afade=t=out:st={fade_audio_st:.2f}:d=0.8[ba]"
        )
        filter_parts.append("[va][ba]amix=inputs=2:duration=first:dropout_transition=2,dynaudnorm=f=150:g=15[aout]")
        audio_map = "[aout]"
    elif has_voice:
        filter_parts.append(f"[{voice_idx}:a]apad,atrim=0:{duration_s:.3f}[aout]")
        audio_map = "[aout]"
    elif has_bgm:
        filter_parts.append(
            f"[{bgm_idx}:a]volume={max(0.35, bgm_vol):.2f},atrim=0:{duration_s:.3f},"
            f"afade=t=out:st={fade_audio_st:.2f}:d=0.8[aout]"
        )
        audio_map = "[aout]"
    else:
        inputs.extend(["-f", "lavfi", "-i", "anullsrc=channel_layout=stereo:sample_rate=44100"])
        null_idx = 2
        filter_parts.append(f"[{null_idx}:a]atrim=0:{duration_s:.3f}[aout]")
        audio_map = "[aout]"

    ffmpeg_args = [
        *inputs,
        "-filter_complex", ";".join(filter_parts),
        "-map", "[vout]",
        "-map", audio_map,
        "-t", f"{duration_s:.3f}",
        "-c:v", "libx264",
        "-pix_fmt", "yuv420p",
        "-preset", "veryfast",
        "-crf", "20",
        "-c:a", "aac",
        "-b:a", "192k",
        "-movflags", "+faststart",
        str(out_mp4),
    ]

    await asyncio.to_thread(_run_ffmpeg, ffmpeg_args, job_dir)

    return {
        "job_id": job_id,
        "output_path": str(out_mp4),
        "output_url": f"/outputs/{out_mp4.name}",
        "card_preview_url": f"/temp/{job_id}/card.png",
        "duration_sec": round(duration_s, 2),
        "word_count": tts_res["word_count"],
    }
