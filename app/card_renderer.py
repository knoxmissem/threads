from __future__ import annotations

import math
from pathlib import Path
from typing import Any

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

from app.comments import normalize_comments

FONT_DIR = Path("C:/Windows/Fonts")


def _load_font(candidates: list[str], size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    for name in candidates:
        p = FONT_DIR / name
        if p.exists():
            try:
                return ImageFont.truetype(str(p), size=size)
            except Exception:
                continue
    return ImageFont.load_default()


def _wrap_text(draw: ImageDraw.ImageDraw, text: str, font: ImageFont.ImageFont, max_width: int) -> list[str]:
    lines: list[str] = []
    for paragraph in text.splitlines():
        para = paragraph.strip()
        if not para:
            lines.append("")
            continue
        words = para.split(" ")
        current = ""
        for word in words:
            candidate = f"{current} {word}".strip()
            bbox = draw.textbbox((0, 0), candidate, font=font)
            if bbox[2] - bbox[0] <= max_width:
                current = candidate
            else:
                if current:
                    lines.append(current)
                    current = word
                else:
                    chunk = ""
                    for ch in word:
                        cb = draw.textbbox((0, 0), chunk + ch, font=font)
                        if cb[2] - cb[0] <= max_width or not chunk:
                            chunk += ch
                        else:
                            lines.append(chunk)
                            chunk = ch
                    current = chunk
        if current:
            lines.append(current)
    return lines or [""]


def _make_avatar(avatar_path: str | None, display_name: str, size: int, dark: bool) -> Image.Image:
    if avatar_path and Path(avatar_path).exists():
        try:
            img = Image.open(avatar_path).convert("RGBA")
            img = ImageOps.fit(img, (size, size), method=Image.Resampling.LANCZOS)
            mask = Image.new("L", (size, size), 0)
            ImageDraw.Draw(mask).ellipse((0, 0, size - 1, size - 1), fill=255)
            out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
            out.paste(img, (0, 0), mask)
            return out
        except Exception:
            pass

    out = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    grad = Image.new("RGBA", (size, size))
    gdraw = ImageDraw.Draw(grad)
    c1 = (255, 64, 129) if dark else (28, 28, 34)
    c2 = (124, 77, 255) if dark else (90, 95, 115)
    for y in range(size):
        t = y / max(1, size - 1)
        r = int(c1[0] * (1 - t) + c2[0] * t)
        g = int(c1[1] * (1 - t) + c2[1] * t)
        b = int(c1[2] * (1 - t) + c2[2] * t)
        gdraw.line([(0, y), (size, y)], fill=(r, g, b, 255))

    mask = Image.new("L", (size, size), 0)
    ImageDraw.Draw(mask).ellipse((0, 0, size - 1, size - 1), fill=255)
    out.paste(grad, (0, 0), mask)

    letter = (display_name.strip()[:1] or "T").upper()
    font = _load_font(["segoeuib.ttf", "arialbd.ttf"], int(size * 0.46))
    d = ImageDraw.Draw(out)
    bb = d.textbbox((0, 0), letter, font=font)
    tw, th = bb[2] - bb[0], bb[3] - bb[1]
    d.text(((size - tw) / 2 - bb[0], (size - th) / 2 - bb[1]), letter, font=font, fill=(255, 255, 255, 255))
    return out


def _draw_verified_badge(draw: ImageDraw.ImageDraw, cx: int, cy: int, radius: int) -> None:
    pts = []
    lobes = 8
    for i in range(lobes * 4):
        ang = (i / (lobes * 4)) * 2 * math.pi
        r = radius * (1.0 + 0.14 * math.cos(lobes * ang))
        pts.append((cx + r * math.cos(ang), cy + r * math.sin(ang)))
    draw.polygon(pts, fill=(0, 149, 246, 255))
    w = max(2, int(radius * 0.22))
    p1 = (cx - radius * 0.42, cy + radius * 0.04)
    p2 = (cx - radius * 0.10, cy + radius * 0.34)
    p3 = (cx + radius * 0.46, cy - radius * 0.30)
    draw.line([p1, p2, p3], fill=(255, 255, 255, 255), width=w, joint="curve")


def _draw_engagement_icons(
    draw: ImageDraw.ImageDraw,
    x: int,
    y: int,
    icon_color: tuple[int, int, int, int],
    sub_color: tuple[int, int, int, int],
    font_meta: ImageFont.ImageFont,
    likes: str,
    replies: str,
    reposts: str,
    scale: int,
) -> None:
    s = scale
    stroke = max(2, int(2.6 * s))
    cur_x = x

    hr = 10 * s
    hx, hy = cur_x + hr, y + 11 * s
    heart_pts = []
    for deg in range(0, 360, 12):
        t = math.radians(deg)
        px = 16 * (math.sin(t) ** 3)
        py = -(13 * math.cos(t) - 5 * math.cos(2 * t) - 2 * math.cos(3 * t) - math.cos(4 * t))
        heart_pts.append((hx + px * (0.72 * s), hy + py * (0.72 * s)))
    draw.polygon(heart_pts, outline=icon_color, width=stroke)
    cur_x += 28 * s
    if likes:
        draw.text((cur_x, y + 1 * s), likes, font=font_meta, fill=sub_color)
        bb = draw.textbbox((0, 0), likes, font=font_meta)
        cur_x += (bb[2] - bb[0]) + 26 * s
    else:
        cur_x += 18 * s

    cr = 10 * s
    draw.ellipse((cur_x, y + 2 * s, cur_x + 2 * cr, y + 2 * cr), outline=icon_color, width=stroke)
    cur_x += 28 * s
    if replies:
        draw.text((cur_x, y + 1 * s), replies, font=font_meta, fill=sub_color)
        bb = draw.textbbox((0, 0), replies, font=font_meta)
        cur_x += (bb[2] - bb[0]) + 26 * s
    else:
        cur_x += 18 * s

    rx, ry = cur_x, y + 4 * s
    rw, rh = 20 * s, 14 * s
    draw.rounded_rectangle((rx, ry, rx + rw, ry + rh), radius=5 * s, outline=icon_color, width=stroke)
    cur_x += 28 * s
    if reposts:
        draw.text((cur_x, y + 1 * s), reposts, font=font_meta, fill=sub_color)
        bb = draw.textbbox((0, 0), reposts, font=font_meta)
        cur_x += (bb[2] - bb[0]) + 26 * s

    sx, sy = cur_x, y + 3 * s
    draw.polygon(
        [(sx, sy + 7 * s), (sx + 20 * s, sy), (sx + 10 * s, sy + 18 * s), (sx + 8 * s, sy + 10 * s)],
        outline=icon_color,
        width=stroke,
    )


def render_threads_card(data: dict[str, Any], out_path: Path, target_width: int = 940) -> Path:
    S = 2
    pad_shadow = 28 * S
    card_w = target_width * S

    theme = data.get("theme", "light")
    dark = theme in ("dark", "glass")

    if theme == "dark":
        bg_col = (22, 22, 24, 255)
        border_col = (48, 48, 52, 255)
        title_col = (245, 245, 247, 255)
        sub_col = (142, 142, 147, 255)
        body_col = (240, 240, 242, 255)
        line_col = (58, 58, 62, 255)
    elif theme == "glass":
        bg_col = (18, 18, 22, 228)
        border_col = (255, 255, 255, 42)
        title_col = (255, 255, 255, 255)
        sub_col = (190, 194, 206, 255)
        body_col = (248, 249, 252, 255)
        line_col = (255, 255, 255, 55)
    else:
        bg_col = (255, 255, 255, 252)
        border_col = (226, 228, 233, 255)
        title_col = (16, 16, 18, 255)
        sub_col = (128, 132, 142, 255)
        body_col = (22, 22, 26, 255)
        line_col = (222, 224, 228, 255)

    font_name = _load_font(["segoeuib.ttf", "arialbd.ttf", "tahomabd.ttf"], 29 * S)
    font_handle = _load_font(["segoeui.ttf", "arial.ttf", "tahoma.ttf"], 25 * S)
    font_body = _load_font(["segoeui.ttf", "arial.ttf", "tahoma.ttf"], 31 * S)
    font_meta = _load_font(["segoeui.ttf", "arial.ttf", "tahoma.ttf"], 23 * S)
    font_badge = _load_font(["segoeuib.ttf", "arialbd.ttf"], 20 * S)

    pad_x = 34 * S
    pad_y = 32 * S
    avatar_size = 78 * S
    gutter = 20 * S
    content_x = pad_x + avatar_size + gutter
    content_w = card_w - content_x - pad_x

    display_name = (data.get("display_name") or data.get("username") or "Threads").strip()
    username = (data.get("username") or "threads").strip().lstrip("@")
    post_text = (data.get("text") or "").strip()
    timestamp = (data.get("timestamp") or "2h").strip()
    verified = bool(data.get("verified", True))
    part_label = (data.get("part_label") or "").strip()
    comments = normalize_comments(data)

    dummy_img = Image.new("RGBA", (10, 10))
    dummy_draw = ImageDraw.Draw(dummy_img)

    body_lines = _wrap_text(dummy_draw, post_text, font_body, content_w)
    line_h = 43 * S
    body_h = len(body_lines) * line_h

    post_img_obj: Image.Image | None = None
    post_img_h = 0
    post_img_path = data.get("post_image_path") or ""
    if post_img_path and Path(post_img_path).exists():
        try:
            raw_pimg = Image.open(post_img_path).convert("RGBA")
            aspect = raw_pimg.height / max(1, raw_pimg.width)
            target_h = int(min(440 * S, max(200 * S, content_w * aspect)))
            post_img_obj = ImageOps.fit(raw_pimg, (content_w, target_h), method=Image.Resampling.LANCZOS)
            mask = Image.new("L", (content_w, target_h), 0)
            ImageDraw.Draw(mask).rounded_rectangle((0, 0, content_w - 1, target_h - 1), radius=20 * S, fill=255)
            rounded = Image.new("RGBA", (content_w, target_h), (0, 0, 0, 0))
            rounded.paste(post_img_obj, (0, 0), mask)
            post_img_obj = rounded
            post_img_h = target_h + 18 * S
        except Exception:
            post_img_obj = None

    comment_blocks: list[tuple[str, list[str], int]] = []
    reply_block_h = 0
    for item in comments:
        item_lines = _wrap_text(dummy_draw, item["text"], font_body, content_w)
        item_h = 26 * S + 42 * S + len(item_lines) * line_h + 10 * S
        comment_blocks.append((item["name"], item_lines, item_h))
        reply_block_h += item_h

    header_h = 44 * S
    engagement_h = 34 * S
    total_card_h = (
        pad_y
        + header_h
        + 10 * S
        + body_h
        + post_img_h
        + 22 * S
        + engagement_h
        + reply_block_h
        + pad_y
    )
    total_card_h = max(total_card_h, pad_y * 2 + avatar_size + 20 * S)

    canvas_w = card_w + pad_shadow * 2
    canvas_h = total_card_h + pad_shadow * 2
    canvas = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))

    shadow_layer = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    sdraw = ImageDraw.Draw(shadow_layer)
    sdraw.rounded_rectangle(
        (pad_shadow, pad_shadow + 10 * S, pad_shadow + card_w, pad_shadow + total_card_h + 10 * S),
        radius=34 * S,
        fill=(0, 0, 0, 110),
    )
    shadow_layer = shadow_layer.filter(ImageFilter.GaussianBlur(radius=18 * S))
    canvas = Image.alpha_composite(canvas, shadow_layer)

    card = Image.new("RGBA", (canvas_w, canvas_h), (0, 0, 0, 0))
    draw = ImageDraw.Draw(card)
    cx0, cy0 = pad_shadow, pad_shadow
    cx1, cy1 = pad_shadow + card_w, pad_shadow + total_card_h
    draw.rounded_rectangle((cx0, cy0, cx1, cy1), radius=34 * S, fill=bg_col, outline=border_col, width=2 * S)

    av_x = cx0 + pad_x
    av_y = cy0 + pad_y
    avatar = _make_avatar(data.get("avatar_path"), display_name, avatar_size, dark)
    card.paste(avatar, (av_x, av_y), avatar)

    tx = cx0 + content_x
    ty = cy0 + pad_y + 2 * S
    draw.text((tx, ty), display_name, font=font_name, fill=title_col)
    n_bb = draw.textbbox((tx, ty), display_name, font=font_name)
    cur_hx = n_bb[2] + 10 * S

    if verified:
        _draw_verified_badge(draw, cur_hx + 11 * S, ty + 18 * S, 11 * S)
        cur_hx += 30 * S

    handle_str = f"@{username}"
    if cur_hx < cx1 - pad_x - 160 * S:
        draw.text((cur_hx, ty + 3 * S), handle_str, font=font_handle, fill=sub_col)

    right_x = cx1 - pad_x
    if part_label:
        pb = draw.textbbox((0, 0), part_label, font=font_badge)
        pw = (pb[2] - pb[0]) + 24 * S
        ph = 32 * S
        px0 = right_x - pw
        py0 = ty + 2 * S
        pill_bg = (48, 48, 56, 255) if dark else (236, 238, 243, 255)
        draw.rounded_rectangle((px0, py0, right_x, py0 + ph), radius=16 * S, fill=pill_bg)
        draw.text((px0 + 12 * S, py0 + 4 * S), part_label, font=font_badge, fill=title_col)
    else:
        tb = draw.textbbox((0, 0), timestamp, font=font_meta)
        draw.text((right_x - (tb[2] - tb[0]), ty + 4 * S), timestamp, font=font_meta, fill=sub_col)

    cur_y = cy0 + pad_y + header_h + 10 * S
    for line in body_lines:
        if line:
            draw.text((tx, cur_y), line, font=font_body, fill=body_col)
        cur_y += line_h

    if post_img_obj is not None:
        cur_y += 10 * S
        card.paste(post_img_obj, (tx, cur_y), post_img_obj)
        cur_y += post_img_obj.height + 8 * S

    cur_y += 14 * S
    _draw_engagement_icons(
        draw,
        tx,
        cur_y,
        icon_color=title_col,
        sub_color=sub_col,
        font_meta=font_meta,
        likes=str(data.get("likes", "12.4K")),
        replies=str(data.get("replies", "486")),
        reposts=str(data.get("reposts", "1.8K")),
        scale=S,
    )
    eng_bottom = cur_y + engagement_h

    if comment_blocks:
        r_av_size = 54 * S
        r_av_x = av_x + (avatar_size - r_av_size) // 2
        line_x = av_x + avatar_size // 2
        prev_bottom = av_y + avatar_size
        block_top = eng_bottom

        for r_author, r_lines, r_block_h in comment_blocks:
            r_av_y = block_top + 24 * S
            draw.line([(line_x, prev_bottom + 10 * S), (line_x, r_av_y - 10 * S)], fill=line_col, width=3 * S)

            r_avatar = _make_avatar(None, r_author, r_av_size, dark)
            card.paste(r_avatar, (r_av_x, r_av_y), r_avatar)

            draw.text((tx, r_av_y + 2 * S), r_author, font=font_name, fill=title_col)
            ry = r_av_y + 42 * S
            for line in r_lines:
                if line:
                    draw.text((tx, ry), line, font=font_body, fill=body_col)
                ry += line_h

            prev_bottom = r_av_y + r_av_size
            block_top += r_block_h

    canvas = Image.alpha_composite(canvas, card)
    final_w = canvas_w // S
    final_h = canvas_h // S
    final_img = canvas.resize((final_w, final_h), Image.Resampling.LANCZOS)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    final_img.save(out_path, format="PNG")
    return out_path
