#!/usr/bin/env python3
"""High-resolution sprite generator for AWP-kill overlay."""

from __future__ import annotations

import math
import os
import random
from pathlib import Path
from PIL import Image, ImageDraw, ImageFilter, ImageFont

ASSET_DIR = Path(__file__).resolve().parent
CACHE_DIR = ASSET_DIR / "cache"
FONT_BOLD = "/usr/share/fonts/TTF/JetBrainsMonoNerdFont-ExtraBold.ttf"
FONT_SANS = "/usr/share/fonts/gsfonts/NimbusSans-Bold.otf"


def _load_font(size: int, prefer_sans: bool = False) -> ImageFont.FreeTypeFont:
    candidates = [FONT_SANS, FONT_BOLD] if prefer_sans else [FONT_BOLD, FONT_SANS]
    for path in candidates:
        if os.path.exists(path):
            try:
                return ImageFont.truetype(path, size)
            except OSError:
                pass
    return ImageFont.load_default()


def _vertical_gradient(w: int, h: int, top_rgba: tuple, bot_rgba: tuple) -> Image.Image:
    img = Image.new("RGBA", (w, h))
    px = img.load()
    for y in range(h):
        t = y / max(1, h - 1)
        c = tuple(int(top_rgba[i] + (bot_rgba[i] - top_rgba[i]) * t) for i in range(4))
        for x in range(w):
            px[x, y] = c
    return img


def _fill_poly_gradient(canvas: Image.Image, pts: list[tuple[float, float]],
                        top_rgba: tuple, bot_rgba: tuple) -> None:
    mask = Image.new("L", canvas.size, 0)
    ImageDraw.Draw(mask).polygon(pts, fill=255)
    grad = _vertical_gradient(canvas.width, canvas.height, top_rgba, bot_rgba)
    canvas.paste(grad, (0, 0), mask)


def generate_sprites(force: bool = False) -> dict[str, Path]:
    """Generate 2x supersampled AWP viewmodel, scope lens, and MLG FX sprites."""
    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    paths = {
        "awp": CACHE_DIR / "awp_viewmodel.png",
        "scope_ring": CACHE_DIR / "scope_ring.png",
        "muzzle": CACHE_DIR / "muzzle_flash.png",
        "hole": CACHE_DIR / "bullet_hole.png",
        "hitmarker": CACHE_DIR / "hitmarker.png",
        "casing": CACHE_DIR / "casing_338.png",
        "smoke": CACHE_DIR / "smoke.png",
        "tracer": CACHE_DIR / "tracer.png",
        "aura": CACHE_DIR / "aura_text.png",
    }
    if not force and all(p.exists() for p in paths.values()):
        return paths

    # --- 1. CS:GO AWP FIRST-PERSON VIEWMODEL (860x580 base, 2x supersampled) ---
    # Points up-left toward crosshair; muzzle brake tip at (48, 86), pivot at (580, 420)
    S = 2
    W, H = 860 * S, 580 * S

    def p(x: float, y: float) -> tuple[float, float]:
        return (x * S, y * S)

    def pts(*coords: tuple[float, float]) -> list[tuple[float, float]]:
        return [p(x, y) for x, y in coords]

    awp = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    d = ImageDraw.Draw(awp)

    # Folded bipod legs under forend
    d.polygon(pts((195, 165), (305, 198), (300, 214), (190, 178)),
              fill=(24, 27, 32, 255), outline=(65, 72, 82, 255), width=2 * S)
    d.ellipse([180 * S, 162 * S, 204 * S, 182 * S], fill=(32, 36, 44, 255), outline=(85, 92, 105, 255), width=2 * S)

    # Heavy matte-black barrel + muzzle brake
    _fill_poly_gradient(
        awp,
        pts((66, 84), (355, 166), (348, 190), (60, 104)),
        (58, 63, 72, 255),
        (18, 20, 25, 255),
    )
    # Chunky AWP muzzle brake with gas ports
    _fill_poly_gradient(
        awp,
        pts((38, 72), (82, 85), (76, 112), (32, 98)),
        (74, 80, 92, 255),
        (22, 25, 32, 255),
    )
    for gx in (46, 58, 70):
        gy = 80 + (gx - 46) * 0.28
        d.line(pts((gx, gy), (gx - 3, gy + 18)), fill=(12, 14, 18, 255), width=3 * S)
    d.ellipse([30 * S, 74 * S, 44 * S, 98 * S], fill=(10, 12, 16, 255), outline=(110, 118, 134, 255), width=2 * S)

    # Olive-drab AWP chassis / thumbhole stock + forend
    _fill_poly_gradient(
        awp,
        pts((210, 146), (540, 240), (740, 325), (710, 405), (560, 355), (490, 315), (340, 245), (202, 176)),
        (104, 122, 78, 255),
        (46, 58, 34, 255),
    )
    d = ImageDraw.Draw(awp)
    # Upper olive highlight bevel
    d.line(pts((210, 146), (540, 240), (740, 325)), fill=(148, 170, 116, 190), width=2 * S)

    # Thumbhole cutout in stock (using alpha cutout mask)
    hole_mask = awp.getchannel("A")
    ImageDraw.Draw(hole_mask).polygon(
        pts((552, 294), (620, 318), (610, 356), (542, 328)),
        fill=0,
    )
    awp.putalpha(hole_mask)
    d = ImageDraw.Draw(awp)
    d.line(pts((552, 294), (620, 318), (610, 356), (542, 328), (552, 294)),
           fill=(32, 40, 24, 255), width=3 * S)

    # Black adjustable cheek rest on stock
    _fill_poly_gradient(
        awp,
        pts((595, 252), (715, 302), (706, 324), (585, 272)),
        (48, 52, 60, 255),
        (18, 20, 26, 255),
    )

    # Matte-black receiver & ejection port + magazine
    _fill_poly_gradient(
        awp,
        pts((345, 160), (545, 222), (534, 258), (336, 196)),
        (64, 70, 80, 255),
        (20, 23, 28, 255),
    )
    d = ImageDraw.Draw(awp)
    # Ejection port with brass hint
    d.polygon(pts((392, 182), (454, 202), (448, 224), (386, 204)),
              fill=(26, 28, 34, 255), outline=(120, 130, 145, 255), width=2 * S)
    d.polygon(pts((404, 192), (442, 204), (438, 218), (400, 206)), fill=(195, 152, 62, 255))

    # Extended box magazine
    _fill_poly_gradient(
        awp,
        pts((386, 232), (464, 260), (452, 310), (374, 280)),
        (44, 48, 56, 255),
        (18, 20, 26, 255),
    )
    d = ImageDraw.Draw(awp)

    # Bolt handle sticking out right side
    d.line(pts((470, 218), (504, 242), (512, 266)), fill=(140, 148, 162, 255), width=6 * S)
    d.ellipse([500 * S, 254 * S, 524 * S, 278 * S], fill=(32, 36, 44, 255), outline=(150, 160, 175, 255), width=2 * S)

    # Scope mounts
    d.polygon(pts((372, 144), (394, 150), (390, 176), (368, 170)), fill=(28, 32, 38, 255))
    d.polygon(pts((468, 174), (490, 180), (486, 206), (464, 200)), fill=(28, 32, 38, 255))

    # Large Sniper Scope tube + flared objective & ocular bells
    _fill_poly_gradient(
        awp,
        pts((312, 92), (372, 114), (505, 156), (558, 164), (546, 202), (494, 188), (362, 146), (300, 134)),
        (78, 86, 98, 255),
        (20, 22, 28, 255),
    )
    d = ImageDraw.Draw(awp)
    # Scope top highlight
    d.line(pts((312, 92), (372, 114), (505, 156), (558, 164)), fill=(165, 178, 198, 180), width=2 * S)
    # Elevation/windage turret on top of scope
    d.polygon(pts((420, 114), (446, 122), (442, 138), (416, 130)),
              fill=(50, 56, 66, 255), outline=(145, 155, 170, 255), width=1 * S)
    # Green-tinted ocular rear lens
    d.ellipse([538 * S, 162 * S, 564 * S, 204 * S],
              fill=(18, 65, 58, 255), outline=(120, 132, 148, 255), width=2 * S)
    d.ellipse([545 * S, 172 * S, 556 * S, 188 * S], fill=(80, 235, 190, 170))

    # Tactical gloved hand gripping chassis & forearm extending off bottom-right
    _fill_poly_gradient(
        awp,
        pts((545, 395), (695, 375), (890, 540), (670, 620)),
        (38, 42, 50, 255),
        (16, 18, 24, 255),
    )
    _fill_poly_gradient(
        awp,
        pts((485, 290), (578, 296), (650, 392), (595, 455), (492, 412)),
        (66, 72, 84, 255),
        (26, 29, 36, 255),
    )
    d = ImageDraw.Draw(awp)
    # Support hand holding forend (rounded tactical glove grip)
    _fill_poly_gradient(
        awp,
        pts((248, 172), (328, 196), (322, 242), (298, 250), (242, 228), (236, 196)),
        (68, 74, 86, 255),
        (26, 29, 36, 255),
    )
    d = ImageDraw.Draw(awp)
    d.line(pts((248, 172), (328, 196)), fill=(115, 125, 145, 150), width=2 * S)
    awp.resize((860, 580), Image.Resampling.LANCZOS).save(paths["awp"])

    # --- 2. CS:GO AWP SNIPER SCOPE RING (640x640, 2x supersampled) ---
    SS = 2
    SW = 640 * SS
    sc = Image.new("RGBA", (SW, SW), (0, 0, 0, 0))
    scd = ImageDraw.Draw(sc)
    cx, cy = SW // 2, SW // 2
    R_OUT = 286 * SS
    R_IN = 270 * SS

    # Fill outer corners with dark scope vignette matching surrounding curtains (alpha 222)
    scd.rectangle([0, 0, SW, SW], fill=(4, 6, 12, 224))
    # Punch inner lens circle partially transparent (subtle blue-cyan glass tint)
    alpha_mask = sc.getchannel("A")
    ImageDraw.Draw(alpha_mask).ellipse([cx - R_IN, cy - R_IN, cx + R_IN, cy + R_IN], fill=18)
    sc.putalpha(alpha_mask)

    scd = ImageDraw.Draw(sc)
    # Subtle inner glass vignette ring
    for dr, al in [(0, 90), (8, 55), (18, 28)]:
        r_cur = R_IN - dr * SS
        scd.ellipse([cx - r_cur, cy - r_cur, cx + r_cur, cy + r_cur],
                    outline=(0, 220, 255, al), width=8 * SS)

    # Metallic optic bezel
    scd.ellipse([cx - R_OUT, cy - R_OUT, cx + R_OUT, cy + R_OUT],
                outline=(14, 16, 22, 255), width=18 * SS)
    scd.ellipse([cx - R_IN - 4 * SS, cy - R_IN - 4 * SS, cx + R_IN + 4 * SS, cy + R_IN + 4 * SS],
                outline=(68, 76, 92, 220), width=3 * SS)

    # Authentic CS:GO AWP crosshairs (thick outer posts -> razor-thin inner reticle!)
    post_w = 6 * SS
    thin_w = 2 * SS
    post_in = 135 * SS
    # Thick outer bars
    scd.line([(cx - R_IN, cy), (cx - post_in, cy)], fill=(8, 10, 14, 245), width=post_w)
    scd.line([(cx + post_in, cy), (cx + R_IN, cy)], fill=(8, 10, 14, 245), width=post_w)
    scd.line([(cx, cy - R_IN), (cx, cy - post_in)], fill=(8, 10, 14, 245), width=post_w)
    scd.line([(cx, cy + post_in), (cx, cy + R_IN)], fill=(8, 10, 14, 245), width=post_w)
    # Thin crosshairs through center
    scd.line([(cx - post_in, cy), (cx + post_in, cy)], fill=(12, 14, 20, 235), width=thin_w)
    scd.line([(cx, cy - post_in), (cx, cy + post_in)], fill=(12, 14, 20, 235), width=thin_w)

    # Mil-dot rangefinder ticks along crosshair
    for d_off in (32, 64, 96, 128):
        off = d_off * SS
        tick = (7 if d_off % 64 == 0 else 4) * SS
        for sx in (-1, 1):
            scd.line([(cx + sx * off, cy - tick), (cx + sx * off, cy + tick)], fill=(12, 14, 20, 235), width=2 * SS)
            scd.line([(cx - tick, cy + sx * off), (cx + tick, cy + sx * off)], fill=(12, 14, 20, 235), width=2 * SS)

    # Glowing laser center dot
    scd.ellipse([cx - 5 * SS, cy - 5 * SS, cx + 5 * SS, cy + 5 * SS], fill=(255, 50, 70, 240))
    scd.ellipse([cx - 2 * SS, cy - 2 * SS, cx + 2 * SS, cy + 2 * SS], fill=(255, 235, 235, 255))

    sc.resize((640, 640), Image.Resampling.LANCZOS).save(paths["scope_ring"])

    # --- 3. MUZZLE FLASH (380x380 - big sniper blast!) ---
    mf = Image.new("RGBA", (380, 380), (0, 0, 0, 0))
    mfd = ImageDraw.Draw(mf)
    cx, cy = 190, 190
    mfd.ellipse([cx - 135, cy - 135, cx + 135, cy + 135], fill=(255, 110, 10, 115))
    mf = mf.filter(ImageFilter.GaussianBlur(24))
    mfd = ImageDraw.Draw(mf)
    rng = random.Random(42)
    spikes = []
    for i in range(30):
        ang = (2 * math.pi * i) / 30
        r = rng.uniform(120, 182) if i % 2 == 0 else rng.uniform(36, 58)
        spikes.append((cx + math.cos(ang) * r, cy + math.sin(ang) * r))
    mfd.polygon(spikes, fill=(255, 150, 20, 240))
    inner = []
    for i in range(30):
        ang = (2 * math.pi * i) / 30 + 0.08
        r = rng.uniform(76, 125) if i % 2 == 0 else rng.uniform(22, 38)
        inner.append((cx + math.cos(ang) * r, cy + math.sin(ang) * r))
    mfd.polygon(inner, fill=(255, 238, 120, 252))
    mfd.ellipse([cx - 38, cy - 38, cx + 38, cy + 38], fill=(255, 255, 255, 255))
    mf.filter(ImageFilter.GaussianBlur(1.5)).save(paths["muzzle"])

    # --- 4. BULLET HOLE + SHATTERED GLASS CRACKS (420x420, 2x supersampled) ---
    BS = 2
    bh = Image.new("RGBA", (420 * BS, 420 * BS), (0, 0, 0, 0))
    bhd = ImageDraw.Draw(bh)
    cx, cy = 210 * BS, 210 * BS
    bhd.ellipse([cx - 48 * BS, cy - 48 * BS, cx + 48 * BS, cy + 48 * BS], fill=(210, 235, 255, 55))
    rng = random.Random(1337)
    for i in range(22):
        ang = (2 * math.pi * i) / 22 + rng.uniform(-0.13, 0.13)
        length = rng.uniform(95, 198) * BS
        pts_ray = [(float(cx), float(cy))]
        for st in range(1, 7):
            frac = st / 6
            jit = rng.uniform(-9, 9) * BS
            nx = cx + math.cos(ang) * (length * frac) + math.cos(ang + 1.57) * jit
            ny = cy + math.sin(ang) * (length * frac) + math.sin(ang + 1.57) * jit
            pts_ray.append((nx, ny))
        bhd.line(pts_ray, fill=(10, 14, 20, 225), width=4 * BS)
        bhd.line(pts_ray, fill=(230, 246, 255, 235), width=2 * BS)
        if i % 2 == 0 and len(pts_ray) > 3:
            bx, by = pts_ray[2]
            b_ang = ang + rng.choice([-0.65, 0.65])
            bhd.line([(bx, by), (bx + math.cos(b_ang) * 44 * BS, by + math.sin(b_ang) * 44 * BS)],
                     fill=(220, 240, 255, 195), width=2 * BS)

    for rad in (40, 78, 122):
        ring_pts = []
        for k in range(25):
            a = (2 * math.pi * k) / 24
            rr = (rad + rng.uniform(-5, 5)) * BS
            ring_pts.append((cx + math.cos(a) * rr, cy + math.sin(a) * rr))
        bhd.line(ring_pts, fill=(12, 16, 24, 165), width=3 * BS)
        bhd.line(ring_pts, fill=(235, 250, 255, 170), width=2 * BS)

    bhd.ellipse([cx - 26 * BS, cy - 26 * BS, cx + 26 * BS, cy + 26 * BS],
                fill=(28, 30, 36, 245), outline=(200, 215, 230, 235), width=2 * BS)
    bhd.ellipse([cx - 15 * BS, cy - 15 * BS, cx + 15 * BS, cy + 15 * BS], fill=(6, 7, 10, 255))
    bh.resize((420, 420), Image.Resampling.LANCZOS).save(paths["hole"])

    # --- 5. MLG HITMARKER (170x170, 2x supersampled) ---
    hm = Image.new("RGBA", (170 * BS, 170 * BS), (0, 0, 0, 0))
    hmd = ImageDraw.Draw(hm)
    cx, cy = 85 * BS, 85 * BS
    gap = 19 * BS
    arm = 56 * BS
    for dx, dy in [(-1, -1), (1, -1), (-1, 1), (1, 1)]:
        x0, y0 = cx + dx * gap, cy + dy * gap
        x1, y1 = cx + dx * arm, cy + dy * arm
        hmd.line([(x0, y0), (x1, y1)], fill=(0, 0, 0, 250), width=14 * BS)
        hmd.line([(x0, y0), (x1, y1)], fill=(255, 255, 255, 255), width=6 * BS)
    hm.resize((170, 170), Image.Resampling.LANCZOS).save(paths["hitmarker"])

    # --- 6. .338 LAPUA BRASS SHELL CASING (84x32) ---
    cs = Image.new("RGBA", (84, 32), (0, 0, 0, 0))
    # Bottlenecked sniper casing
    _fill_poly_gradient(
        cs,
        [(10, 6), (52, 6), (62, 10), (76, 10), (76, 22), (62, 22), (52, 26), (10, 26)],
        (255, 232, 125, 255),
        (165, 115, 28, 255),
    )
    csd = ImageDraw.Draw(cs)
    csd.rectangle([6, 5, 12, 27], fill=(215, 168, 60, 255), outline=(90, 60, 15, 255), width=1)
    csd.line([(14, 10), (50, 10)], fill=(255, 252, 215, 235), width=3)
    csd.polygon([(10, 6), (52, 6), (62, 10), (76, 10), (76, 22), (62, 22), (52, 26), (10, 26)],
                outline=(95, 65, 15, 220), width=2)
    cs.save(paths["casing"])

    # --- 7. GUNPOWDER SMOKE PUFF (160x160) ---
    sm = Image.new("RGBA", (160, 160), (0, 0, 0, 0))
    smd = ImageDraw.Draw(sm)
    for ox, oy, r, a in [(0, 0, 46, 120), (-26, 14, 32, 95), (26, -12, 34, 95), (8, 24, 28, 80)]:
        smd.ellipse([80 + ox - r, 80 + oy - r, 80 + ox + r, 80 + oy + r], fill=(220, 228, 238, a))
    sm.filter(ImageFilter.GaussianBlur(14)).save(paths["smoke"])

    # --- 8. SNIPER BULLET TRACER STREAK (512x28) ---
    tr = Image.new("RGBA", (512, 28), (0, 0, 0, 0))
    trd = ImageDraw.Draw(tr)
    for x in range(512):
        frac = x / 511.0
        alpha = int(255 * (frac ** 1.25))
        trd.line([(x, 8), (x, 20)], fill=(255, 205, 70, alpha))
        trd.line([(x, 11), (x, 17)], fill=(255, 255, 240, min(255, int(alpha * 1.25))))
    tr.filter(ImageFilter.GaussianBlur(1.5)).save(paths["tracer"])

    # --- 9. "+10000 AURA" MLG POPUP (520x120) ---
    au = Image.new("RGBA", (520, 120), (0, 0, 0, 0))
    aud = ImageDraw.Draw(au)
    font = _load_font(48, prefer_sans=False)
    text = "+10000 AURA"
    bbox = aud.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    tx, ty = (520 - tw) // 2, (120 - th) // 2 - 6

    glow = Image.new("RGBA", (520, 120), (0, 0, 0, 0))
    gd = ImageDraw.Draw(glow)
    gd.text((tx, ty), text, font=font, fill=(0, 245, 255, 220), stroke_width=8, stroke_fill=(0, 220, 255, 180))
    glow = glow.filter(ImageFilter.GaussianBlur(9))
    au = Image.alpha_composite(au, glow)
    aud = ImageDraw.Draw(au)
    aud.text((tx, ty), text, font=font, fill=(255, 232, 70, 255), stroke_width=5, stroke_fill=(12, 14, 22, 255))
    au.save(paths["aura"])

    return paths


def render_killfeed_banner(app_name: str, attacker: str | None = None, is_kill: bool = True) -> Image.Image:
    """Render a crisp CS2-style AWP killfeed pill."""
    if attacker is None:
        attacker = os.getenv("USER", "user")
    label = (app_name or "Window").strip()
    if len(label) > 22:
        label = label[:20] + "…"
    font = _load_font(17, prefer_sans=False)
    tmp = ImageDraw.Draw(Image.new("RGBA", (10, 10)))
    w_att = tmp.textlength(attacker, font=font)
    w_vic = tmp.textlength(label, font=font)
    pad_x = 18
    icon_w = 88
    w = int(pad_x * 2 + w_att + icon_w + w_vic)
    h = 44
    img = Image.new("RGBA", (w, h), (0, 0, 0, 0))
    d = ImageDraw.Draw(img)
    border = (255, 70, 85, 235) if is_kill else (120, 130, 150, 200)
    d.rounded_rectangle([1, 1, w - 2, h - 2], radius=10, fill=(14, 16, 24, 228), outline=border, width=2)

    d.text((pad_x, 11), attacker, font=font, fill=(85, 225, 255, 255))

    # Mini AWP rifle + scope + headshot icon in middle
    ix = int(pad_x + w_att + 10)
    # Barrel + receiver + olive stock silhouette
    d.rectangle([ix + 16, 15, ix + 34, 18], fill=(220, 228, 240, 255))  # scope
    d.rectangle([ix + 21, 18, ix + 29, 20], fill=(180, 190, 205, 255))  # mounts
    d.line([(ix + 30, 21), (ix + 48, 21)], fill=(235, 240, 248, 255), width=2)  # long barrel
    d.polygon([(ix, 20), (ix + 32, 20), (ix + 30, 24), (ix + 12, 24), (ix + 9, 29), (ix, 29)],
              fill=(130, 165, 95, 255))  # olive AWP body

    # Headshot reticle
    hx = ix + 62
    d.ellipse([hx - 7, 15, hx + 7, 29], outline=(255, 75, 85, 255), width=2)
    d.ellipse([hx - 2, 20, hx + 2, 24], fill=(255, 220, 90, 255))

    vx = int(pad_x + w_att + icon_w)
    d.text((vx, 11), label, font=font, fill=(255, 115, 120, 255))
    return img


if __name__ == "__main__":
    out = generate_sprites(force=True)
    preview = Image.new("RGBA", (1100, 640), (26, 30, 42, 255))
    scope = Image.open(out["scope_ring"])
    awp = Image.open(out["awp"])
    hole = Image.open(out["hole"])
    hit = Image.open(out["hitmarker"])
    aura = Image.open(out["aura"])
    kf = render_killfeed_banner("explorer.exe")
    preview.alpha_composite(scope, (40, 0))
    preview.alpha_composite(hole, (150, 110))
    preview.alpha_composite(hit, (275, 235))
    preview.alpha_composite(aura, (100, 80))
    preview.alpha_composite(awp, (280, 100))
    preview.alpha_composite(kf, (1100 - kf.width - 20, 20))
    preview.save(CACHE_DIR / "preview_awp.png")
    print("Generated AWP sprites:", list(out.keys()))
