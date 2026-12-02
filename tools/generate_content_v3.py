"""
Content v3 Asset Generator - Sinh toàn bộ tài nguyên pixel-art chuẩn snake_case cho bản v3.0:
1. Map 6 `void_core` (Lõi Thiên Thạch Hư Không): 2 lớp parallax seamless, tile, 3 vật cản đất, 1 special, 6 aerial.
2. 2 Hero/Skin mới: `thunder_wolf` (Sói Lôi Thần) & `cosmic_rex` (Khủng Long Hoàng Kim Vũ Trụ).
3. 3 Item mới: `energy_orb.png`, `heart.png`, `fever_star.png`.
4. 6 Boss (`assets/images/bosses/<id>/{idle,enraged}.png`, 4 frames × 140x140).
5. 8 Biome Hazard sprites (`assets/images/hazards/*.png`).
"""
from __future__ import annotations

import math
import random
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
IMG_DIR = ROOT / "assets" / "images"


def _lerp_color(c1: tuple[int, int, int], c2: tuple[int, int, int], t: float) -> tuple[int, int, int]:
    t = max(0.0, min(1.0, t))
    return (
        int(c1[0] + (c2[0] - c1[0]) * t),
        int(c1[1] + (c2[1] - c1[1]) * t),
        int(c1[2] + (c2[2] - c1[2]) * t),
    )


def _draw_vertical_gradient(img: Image.Image, stops: list[tuple[float, tuple[int, int, int]]]) -> None:
    w, h = img.size
    draw = ImageDraw.Draw(img)
    for y in range(h):
        ty = y / max(1, h - 1)
        col = stops[-1][1]
        for i in range(len(stops) - 1):
            p0, c0 = stops[i]
            p1, c1 = stops[i + 1]
            if p0 <= ty <= p1:
                col = _lerp_color(c0, c1, (ty - p0) / max(1e-6, p1 - p0))
                break
        draw.line([(0, y), (w, y)], fill=(*col, 255))


def _add_pixel_outline(img: Image.Image, outline_col: tuple[int, int, int, int] = (20, 16, 32, 255)) -> Image.Image:
    w, h = img.size
    src = img.load()
    out = img.copy()
    dst = out.load()
    for y in range(h):
        for x in range(w):
            if src[x, y][3] == 0:
                for ox, oy in ((-1, 0), (1, 0), (0, -1), (0, 1)):
                    nx, ny = x + ox, y + oy
                    if 0 <= nx < w and 0 <= ny < h and src[nx, ny][3] > 20:
                        dst[x, y] = outline_col
                        break
    return out


def _make_sheet(frames: list[Image.Image], out_path: Path) -> None:
    fw, fh = frames[0].size
    sheet = Image.new("RGBA", (fw * len(frames), fh), (0, 0, 0, 0))
    for i, f in enumerate(frames):
        sheet.paste(f, (i * fw, 0))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path)


def _tint_slash_sheet(target_path: Path, palette_fn) -> None:
    src_path = IMG_DIR / "characters" / "dino" / "slash_sword.png"
    if not src_path.exists():
        return
    with Image.open(src_path) as im:
        rgba = im.convert("RGBA")
        px = rgba.load()
        w, h = rgba.size
        for y in range(h):
            for x in range(w):
                r, g, b, a = px[x, y]
                if a == 0:
                    continue
                lum = (0.299 * r + 0.587 * g + 0.114 * b) / 255.0
                nr, ng, nb = palette_fn(lum)
                px[x, y] = (max(0, min(255, int(nr))), max(0, min(255, int(ng))), max(0, min(255, int(nb))), a)
        target_path.parent.mkdir(parents=True, exist_ok=True)
        rgba.save(target_path)


# ==================== 1. MAP 6: VOID CORE ====================

def generate_void_core_map() -> None:
    out = IMG_DIR / "maps" / "void_core"
    out.mkdir(parents=True, exist_ok=True)
    W, H = 576, 324

    # bg_far: Tinh vân tím-đen + Vòng xoáy Lõi Thời Không vàng-tím + Sao vũ trụ (100% opaque!)
    far = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    _draw_vertical_gradient(far, [
        (0.0, (10, 6, 26)),
        (0.45, (34, 14, 68)),
        (0.80, (74, 24, 114)),
        (1.0, (44, 18, 72)),
    ])
    fx = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    df = ImageDraw.Draw(fx)
    rng = random.Random(6063)
    # Tinh vân phát sáng
    for cx, cy, rx, ry, col in (
        (140, 110, 120, 48, (155, 55, 225, 55)),
        (410, 95, 130, 56, (255, 175, 65, 50)),
        (290, 165, 180, 42, (115, 75, 245, 50)),
    ):
        df.ellipse((cx - rx, cy - ry, cx + rx, cy + ry), fill=col)
    # Vòng xoáy Lõi Hư Không (Chrono Rift)
    rcx, rcy = 340, 118
    for r, col in ((64, (165, 80, 255, 80)), (48, (255, 195, 70, 110)), (30, (255, 240, 165, 180)), (16, (255, 255, 255, 235))):
        df.ellipse((rcx - r, rcy - r, rcx + r, rcy + r), fill=col)
    # Sao lấp lánh
    for _ in range(75):
        sx, sy = rng.randint(0, W - 1), rng.randint(4, 240)
        sc = rng.choice([(255, 240, 180, 230), (210, 175, 255, 220), (140, 235, 255, 210)])
        df.rectangle((sx, sy, sx + 1, sy + 1), fill=sc)
    far = Image.alpha_composite(far, fx)
    far.save(out / "bg_far.png")

    # bg_mid: Các đảo thiên thạch lơ lửng & cột cổ tự vỡ (seamless)
    mid = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dm = ImageDraw.Draw(mid)
    for ix, iy, iw, ih in ((64, 212, 92, 42), (245, 192, 118, 48), (455, 218, 86, 38)):
        dm.polygon([(ix, iy), (ix + iw, iy), (ix + iw - 18, iy + ih), (ix + 16, iy + ih)], fill=(38, 22, 68, 255))
        dm.line([(ix, iy), (ix + iw, iy)], fill=(255, 200, 80, 245), width=3)
        dm.rectangle((ix + iw // 2 - 6, iy - 34, ix + iw // 2 + 6, iy), fill=(54, 34, 94, 255))
        dm.rectangle((ix + iw // 2 - 2, iy - 28, ix + iw // 2 + 2, iy - 8), fill=(255, 205, 80, 235))
    # Dải nền đá vũ trụ đáy
    dm.rectangle((0, 272, W, H), fill=(26, 14, 48, 255))
    dm.line([(0, 272), (W, 272)], fill=(195, 95, 255, 220), width=2)
    mid.save(out / "bg_mid.png")

    # tile.png (32x32 seamless đường năng lượng vàng-tím)
    tile = Image.new("RGBA", (32, 32), (28, 16, 52, 255))
    dt = ImageDraw.Draw(tile)
    dt.rectangle((0, 0, 31, 4), fill=(255, 198, 72, 255))
    dt.rectangle((0, 5, 31, 7), fill=(165, 78, 240, 255))
    dt.line([(0, 16), (12, 16), (16, 20), (31, 20)], fill=(195, 105, 255, 220), width=2)
    dt.rectangle((6, 24, 12, 28), fill=(255, 210, 95, 220))
    dt.rectangle((22, 10, 27, 14), fill=(115, 225, 255, 210))
    tile.save(out / "tile.png")

    # ground_1: Tháp tinh thể Hư Không
    g1 = Image.new("RGBA", (96, 96), (0, 0, 0, 0))
    dg = ImageDraw.Draw(g1)
    dg.polygon([(48, 8), (24, 92), (72, 92)], fill=(122, 52, 205, 255))
    dg.polygon([(48, 8), (32, 92), (48, 92)], fill=(195, 115, 255, 255))
    dg.line([(48, 18), (48, 86)], fill=(255, 220, 95, 255), width=4)
    _add_pixel_outline(g1, (22, 10, 38, 255)).save(out / "ground_1.png")

    # ground_2: Mảnh Thiên Thạch Nứt Vàng
    g2 = Image.new("RGBA", (96, 96), (0, 0, 0, 0))
    dg = ImageDraw.Draw(g2)
    dg.polygon([(18, 92), (14, 48), (42, 20), (76, 36), (82, 92)], fill=(58, 36, 86, 255))
    dg.line([(36, 34), (48, 56), (38, 84)], fill=(255, 195, 65, 255), width=4)
    dg.line([(48, 56), (70, 52)], fill=(255, 235, 130, 255), width=3)
    _add_pixel_outline(g2, (20, 10, 34, 255)).save(out / "ground_2.png")

    # ground_3: Cột Đồng Hồ Cổ Vỡ
    g3 = Image.new("RGBA", (96, 96), (0, 0, 0, 0))
    dg = ImageDraw.Draw(g3)
    dg.rectangle((26, 20, 70, 92), fill=(72, 48, 112, 255))
    dg.ellipse((30, 26, 66, 62), fill=(255, 205, 78, 255))
    dg.ellipse((35, 31, 61, 57), fill=(32, 18, 58, 255))
    dg.line([(48, 44), (48, 34)], fill=(255, 235, 140, 255), width=3)
    dg.line([(48, 44), (56, 48)], fill=(125, 235, 255, 255), width=3)
    _add_pixel_outline(g3, (20, 10, 34, 255)).save(out / "ground_3.png")

    # special: Void Rift Pillar (80x96)
    sp = Image.new("RGBA", (80, 96), (0, 0, 0, 0))
    ds = ImageDraw.Draw(sp)
    ds.ellipse((18, 10, 62, 90), fill=(155, 58, 235, 255))
    ds.ellipse((26, 18, 54, 82), fill=(255, 195, 75, 255))
    ds.ellipse((34, 26, 46, 74), fill=(255, 250, 220, 255))
    _add_pixel_outline(sp, (26, 10, 44, 255)).save(out / "special.png")

    # aerial_1..6: Mắt Hư Không Bay (Void Sentinel, 68x68, strictly y: 12..39)
    for idx in range(1, 7):
        im = Image.new("RGBA", (68, 68), (0, 0, 0, 0))
        da = ImageDraw.Draw(im)
        wing = (-6, -2, 3, 6, 3, -2)[idx - 1]
        da.polygon([(26, 25), (56, max(12, min(38, 24 + wing))), (46, 33)], fill=(185, 85, 255, 255))
        da.ellipse((14, 16, 40, 37), fill=(48, 24, 82, 255))
        da.ellipse((18, 19, 36, 34), fill=(255, 195, 65, 255))
        da.ellipse((22, 22, 30, 31), fill=(28, 12, 46, 255))
        da.point((24, 24), fill=(255, 255, 255, 255))
        _add_pixel_outline(im, (18, 8, 34, 255)).save(out / f"aerial_{idx}.png")
    print("[OK] Generated Map 6: void_core")


# ==================== 2. 2 NEW HERO SKINS (32x32) ====================

def _draw_thunder_wolf_frame(anim: str, idx: int) -> Image.Image:
    """Sói Lôi Thần Cyber (32x32): lông xanh-chàm, bờm sét vàng, mắt cyan phát sáng, đuôi tia chớp."""
    im = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    fur = (44, 62, 118, 255)
    fur_hi = (88, 126, 196, 255)
    bolt = (255, 225, 65, 255)
    bolt_hi = (255, 250, 175, 255)
    eye = (80, 245, 255, 255)

    if anim == "bow":
        # Tư thế sói lao điện sát đất (y: 12..27)
        d.polygon([(2, 18), (9, 14), (7, 20), (13, 19), (6, 24)], fill=bolt)  # Đuôi sét
        d.rounded_rectangle((9, 16, 24, 25), radius=3, fill=fur)
        d.rectangle((11, 16, 20, 19), fill=bolt)
        d.rounded_rectangle((17, 13, 29, 22), radius=3, fill=fur)
        d.polygon([(18, 13), (20, 9), (23, 13)], fill=fur_hi)
        d.rectangle((22, 16, 26, 18), fill=eye)
        s = (idx % 2) * 3
        d.rectangle((10 + s, 24, 14 + s, 27), fill=fur_hi)
        d.rectangle((19 - s, 24, 23 - s, 27), fill=fur_hi)
        return _add_pixel_outline(im, (14, 18, 38, 255))

    bob = -1 if (anim == "move" and idx in (1, 4)) else (-2 if anim == "jump" else (1 if anim == "idle" and idx == 1 else 0))
    # Đuôi tia sét sau lưng
    d.polygon([(9, 20 + bob), (3, 15 + bob), (6, 20 + bob), (2, 24 + bob), (10, 22 + bob)], fill=bolt)
    # Thân sói + giáp ngực sét
    d.rounded_rectangle((10, 15 + bob, 22, 24 + bob), radius=3, fill=fur)
    d.polygon([(11, 15 + bob), (15, 19 + bob), (19, 15 + bob)], fill=bolt)
    d.rectangle((14, 16 + bob, 18, 18 + bob), fill=bolt_hi)
    # Đầu sói có tai nhọn + bờm tia chớp
    d.rounded_rectangle((11, 6 + bob, 25, 16 + bob), radius=3, fill=fur)
    d.polygon([(12, 7 + bob), (13, 2 + bob), (16, 7 + bob)], fill=fur_hi)
    d.polygon([(19, 7 + bob), (22, 2 + bob), (23, 7 + bob)], fill=fur_hi)
    d.polygon([(10, 9 + bob), (7, 12 + bob), (11, 13 + bob)], fill=bolt)  # Bờm sét
    d.rectangle((18, 10 + bob, 23, 12 + bob), fill=eye)
    d.rectangle((22, 13 + bob, 26, 15 + bob), fill=fur_hi)  # Mõm sói
    if anim == "move":
        stride = (-3, -1, 2, 3, 1, -2)[idx % 6]
        d.rectangle((11 + stride, 24, 15 + stride, 27), fill=fur_hi)
        d.rectangle((18 - stride, 24, 22 - stride, 27), fill=fur_hi)
    else:
        d.rectangle((11, 24 + bob, 15, 27 + bob), fill=fur_hi)
        d.rectangle((18, 24 + bob, 22, 27 + bob), fill=fur_hi)
    return _add_pixel_outline(im, (14, 18, 38, 255))


def _draw_cosmic_rex_frame(anim: str, idx: int) -> Image.Image:
    """Khủng Long Hoàng Kim Vũ Trụ (32x32): giáp vàng kim, áo choàng tinh vân tím, lõi sao trắng sáng."""
    im = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    gold = (248, 192, 54, 255)
    gold_hi = (255, 242, 148, 255)
    cosmos = (118, 52, 198, 255)
    star = (115, 242, 255, 255)

    if anim == "bow":
        wave = idx % 2
        d.polygon([(3, 17 + wave), (13, 14), (13, 24), (4, 24 + wave)], fill=cosmos)
        d.rounded_rectangle((10, 15, 27, 25), radius=4, fill=gold)
        d.rectangle((13, 16, 24, 18), fill=gold_hi)
        d.rectangle((21, 18, 25, 20), fill=star)
        d.polygon([(14, 15), (16, 11), (19, 15), (21, 11), (23, 15)], fill=gold_hi)  # Vương miện sao
        d.rectangle((12, 24, 16, 27), fill=gold)
        d.rectangle((20, 24, 24, 27), fill=gold)
        return _add_pixel_outline(im, (38, 20, 56, 255))

    bob = -1 if (anim == "move" and idx in (1, 4)) else (-2 if anim == "jump" else (1 if anim == "idle" and idx == 1 else 0))
    wave = (idx % 3) - 1
    # Áo choàng tinh vân tím có đốm sao bay phía sau
    d.polygon([(12, 14 + bob), (3, 16 + bob + wave), (4, 25 + bob + wave), (13, 23 + bob)], fill=cosmos)
    d.point((6, 19 + bob + wave), fill=gold_hi)
    d.point((9, 22 + bob + wave), fill=star)
    # Thân khủng long hoàng kim + lõi sao
    d.rounded_rectangle((10, 14 + bob, 23, 24 + bob), radius=3, fill=gold)
    d.rectangle((15, 17 + bob, 19, 21 + bob), fill=star)
    # Đầu khủng long hoàng kim + mào vương miện
    d.rounded_rectangle((11, 6 + bob, 26, 15 + bob), radius=3, fill=gold)
    d.rectangle((12, 7 + bob, 24, 9 + bob), fill=gold_hi)
    d.polygon([(13, 6 + bob), (15, 2 + bob), (17, 6 + bob), (19, 2 + bob), (21, 6 + bob)], fill=gold_hi)
    d.rectangle((19, 9 + bob, 23, 12 + bob), fill=star)
    if anim == "move":
        stride = (-3, -1, 2, 3, 1, -2)[idx % 6]
        d.rectangle((11 + stride, 24, 15 + stride, 27), fill=gold)
        d.rectangle((18 - stride, 24, 22 - stride, 27), fill=gold)
    else:
        d.rectangle((11, 24 + bob, 15, 27 + bob), fill=gold)
        d.rectangle((18, 24 + bob, 22, 27 + bob), fill=gold)
    return _add_pixel_outline(im, (38, 20, 56, 255))


def generate_v3_skins() -> None:
    specs = [
        ("thunder_wolf", _draw_thunder_wolf_frame, lambda l: (255 * min(1.0, l * 1.4 + 0.2), 230 * l + 25, 80 * l + 40)),
        ("cosmic_rex", _draw_cosmic_rex_frame, lambda l: (255 * min(1.0, l * 1.3 + 0.25), 185 * l + 40, 255 * (1.0 - l * 0.3))),
    ]
    anim_counts = {"idle": 3, "move": 6, "jump": 4, "bow": 6}
    for skin_id, draw_fn, slash_pal in specs:
        out_dir = IMG_DIR / "characters" / skin_id
        out_dir.mkdir(parents=True, exist_ok=True)
        for anim, cnt in anim_counts.items():
            _make_sheet([draw_fn(anim, i) for i in range(cnt)], out_dir / f"{anim}.png")
        _tint_slash_sheet(out_dir / "slash_sword.png", slash_pal)
        print(f"[OK] Generated v3 hero skin '{skin_id}'")


# ==================== 3. 3 NEW ITEMS (snake_case) ====================

def generate_v3_items() -> None:
    items_dir = IMG_DIR / "items"
    items_dir.mkdir(parents=True, exist_ok=True)

    # energy_orb.png
    im = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((8, 8, 56, 56), fill=(115, 65, 245, 255))
    d.ellipse((14, 14, 50, 50), fill=(70, 230, 255, 255))
    d.ellipse((22, 22, 42, 42), fill=(235, 252, 255, 255))
    d.polygon([(34, 12), (24, 34), (33, 34), (29, 52), (42, 28), (33, 28)], fill=(255, 230, 80, 255))
    _add_pixel_outline(im, (22, 16, 52, 255)).save(items_dir / "energy_orb.png")

    # heart.png
    im = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((10, 12, 34, 36), fill=(238, 48, 78, 255))
    d.ellipse((30, 12, 54, 36), fill=(238, 48, 78, 255))
    d.polygon([(11, 26), (53, 26), (32, 54)], fill=(238, 48, 78, 255))
    d.ellipse((16, 17, 25, 25), fill=(255, 175, 195, 255))
    _add_pixel_outline(im, (52, 12, 24, 255)).save(items_dir / "heart.png")

    # fever_star.png
    im = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    pts = []
    for i in range(10):
        ang = -math.pi / 2 + i * (math.pi / 5)
        r = 26 if i % 2 == 0 else 11
        pts.append((32 + int(math.cos(ang) * r), 32 + int(math.sin(ang) * r)))
    d.polygon(pts, fill=(255, 212, 56, 255))
    inner = [(32 + int((x - 32) * 0.55), 32 + int((y - 32) * 0.55)) for x, y in pts]
    d.polygon(inner, fill=(255, 248, 175, 255))
    _add_pixel_outline(im, (72, 36, 14, 255)).save(items_dir / "fever_star.png")
    print("[OK] Generated 3 v3 items: energy_orb.png, heart.png, fever_star.png")


# ==================== 4. 6 BOSSES (4 frames x 140x140 each) ====================

def _draw_boss_frame(boss_id: str, idx: int, enraged: bool) -> Image.Image:
    im = Image.new("RGBA", (140, 140), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    bob = (-5, 0, 5, 0)[idx % 4]
    wing = (-16, -4, 14, -4)[idx % 4]
    eye_col = (255, 55, 55, 255) if enraged else (255, 235, 85, 255)

    if boss_id == "storm_roc":
        body = (195, 72, 65, 255) if enraged else (42, 158, 92, 255)
        hi = (255, 195, 85, 255)
        d.polygon([(62, 66 + bob), (128, 34 + bob + wing), (118, 78 + bob + wing // 2)], fill=body)
        d.polygon([(52, 62 + bob), (110, 26 + bob + wing), (100, 62 + bob)], fill=hi)
        d.ellipse((28, 46 + bob, 98, 98 + bob), fill=body)
        d.ellipse((18, 38 + bob, 60, 76 + bob), fill=(238, 246, 232, 255))
        d.polygon([(6, 56 + bob), (24, 48 + bob), (24, 66 + bob)], fill=(255, 195, 45, 255))
        d.rectangle((26, 48 + bob, 38, 58 + bob), fill=eye_col)

    elif boss_id == "pharaoh_scorp":
        shell = (225, 92, 48, 255) if enraged else (218, 162, 58, 255)
        dark = (118, 64, 28, 255)
        # Đuôi bọ cạp cong phía trên + nọc phát sáng
        d.arc((44, 12 + bob, 126, 98 + bob), 240, 60, fill=shell, width=16)
        d.polygon([(46, 24 + bob), (22, 34 + bob), (50, 40 + bob)], fill=(255, 80, 55, 255))
        # Thân giáp & càng lớn
        d.rounded_rectangle((32, 62 + bob, 118, 114 + bob), radius=20, fill=shell)
        d.rounded_rectangle((46, 72 + bob, 108, 92 + bob), radius=8, fill=dark)
        d.ellipse((8, 74 + bob, 46, 106 + bob), fill=shell)
        d.rectangle((38, 74 + bob, 50, 84 + bob), fill=eye_col)

    elif boss_id == "magma_wyrm":
        scale = (255, 72, 32, 255) if enraged else (152, 36, 38, 255)
        lava = (255, 195, 52, 255)
        d.polygon([(60, 60 + bob), (132, 22 + bob + wing), (118, 84 + bob)], fill=(235, 95, 32, 255))
        d.rounded_rectangle((22, 38 + bob, 106, 102 + bob), radius=22, fill=scale)
        d.polygon([(38, 38 + bob), (52, 12 + bob), (66, 38 + bob)], fill=lava)
        d.polygon([(66, 38 + bob), (82, 16 + bob), (94, 38 + bob)], fill=lava)
        d.rectangle((14, 72 + bob, 58, 92 + bob), fill=lava)
        d.rectangle((32, 54 + bob, 48, 64 + bob), fill=eye_col)

    elif boss_id == "frost_titan":
        ice = (165, 95, 255, 255) if enraged else (92, 198, 245, 255)
        hi = (225, 248, 255, 255)
        d.polygon([(70, 14 + bob), (30, 56 + bob), (26, 120 + bob), (114, 120 + bob), (110, 56 + bob)], fill=ice)
        d.polygon([(70, 14 + bob), (36, 56 + bob), (70, 116 + bob)], fill=hi)
        d.polygon([(70, 62 + bob), (52, 82 + bob), (70, 102 + bob), (88, 82 + bob)], fill=eye_col)
        d.rectangle((42, 46 + bob, 58, 56 + bob), fill=eye_col)
        d.rectangle((72, 46 + bob, 88, 56 + bob), fill=eye_col)

    elif boss_id == "omega_99":
        hull = (95, 32, 128, 255) if enraged else (48, 58, 98, 255)
        neon = (255, 65, 165, 255) if enraged else (65, 245, 255, 255)
        d.rounded_rectangle((22, 26 + bob, 118, 114 + bob), radius=18, fill=hull)
        d.rounded_rectangle((28, 32 + bob, 112, 108 + bob), radius=14, outline=neon, width=4)
        # Mắt quét khổng lồ
        d.ellipse((34, 48 + bob, 78, 92 + bob), fill=(20, 16, 36, 255))
        d.ellipse((42, 56 + bob, 70, 84 + bob), fill=(255, 50, 95, 255))
        d.ellipse((49, 63 + bob, 63, 77 + bob), fill=(255, 235, 245, 255))
        # Pháo plasma 2 bên
        d.rectangle((10, 36 + bob, 32, 50 + bob), fill=neon)
        d.rectangle((10, 90 + bob, 32, 104 + bob), fill=neon)

    else:  # chrono_rex (Final Boss!)
        armor = (168, 38, 132, 255) if enraged else (58, 28, 108, 255)
        gold = (255, 205, 68, 255)
        core = (255, 85, 140, 255) if enraged else (95, 245, 255, 255)
        # Vòng hào quang thời gian sau lưng Boss
        d.ellipse((18, 14 + bob, 128, 124 + bob), outline=gold, width=5)
        # Đầu & thân Mecha-Dino Khổng Lồ hướng sang trái
        d.rounded_rectangle((16, 34 + bob, 112, 92 + bob), radius=16, fill=armor)
        d.rounded_rectangle((44, 72 + bob, 122, 126 + bob), radius=16, fill=armor)
        # Vương miện sừng vàng
        d.polygon([(36, 34 + bob), (50, 10 + bob), (64, 34 + bob), (82, 12 + bob), (96, 34 + bob)], fill=gold)
        # Hàm năng lượng + mắt phát sáng
        d.rectangle((16, 70 + bob, 64, 84 + bob), fill=gold)
        d.rectangle((28, 48 + bob, 48, 60 + bob), fill=core)
        d.ellipse((68, 86 + bob, 98, 114 + bob), fill=core)

    return _add_pixel_outline(im, (18, 12, 28, 255))


def generate_bosses() -> None:
    boss_ids = ("storm_roc", "pharaoh_scorp", "magma_wyrm", "frost_titan", "omega_99", "chrono_rex")
    for bid in boss_ids:
        bdir = IMG_DIR / "bosses" / bid
        bdir.mkdir(parents=True, exist_ok=True)
        _make_sheet([_draw_boss_frame(bid, i, False) for i in range(4)], bdir / "idle.png")
        _make_sheet([_draw_boss_frame(bid, i, True) for i in range(4)], bdir / "enraged.png")
    print("[OK] Generated 6 Boss sprite sheets (idle + enraged)")


# ==================== 5. BIOME HAZARD SPRITES ====================

def generate_hazards() -> None:
    hdir = IMG_DIR / "hazards"
    hdir.mkdir(parents=True, exist_ok=True)

    # bounce_pad.png (Nấm lò xo 72x44)
    im = Image.new("RGBA", (72, 44), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle((26, 22, 46, 42), fill=(238, 222, 186, 255))
    d.pieslice((6, 4, 66, 42), 180, 360, fill=(235, 58, 72, 255))
    for sx, sy in ((20, 12), (36, 8), (50, 14)):
        d.ellipse((sx - 5, sy - 4, sx + 5, sy + 4), fill=(255, 245, 210, 255))
    _add_pixel_outline(im, (38, 16, 20, 255)).save(hdir / "bounce_pad.png")

    # quicksand.png (140x24)
    im = Image.new("RGBA", (140, 24), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((2, 4, 138, 22), radius=8, fill=(168, 108, 42, 245))
    for x in range(12, 128, 24):
        d.arc((x, 6, x + 20, 18), 0, 180, fill=(235, 182, 92, 255), width=2)
    im.save(hdir / "quicksand.png")

    # meteor.png (64x64)
    im = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.polygon([(32, 4), (16, 36), (48, 36)], fill=(255, 120, 32, 235))
    d.ellipse((14, 22, 50, 58), fill=(86, 44, 42, 255))
    d.ellipse((20, 28, 44, 52), fill=(255, 185, 55, 255))
    _add_pixel_outline(im, (42, 14, 14, 255)).save(hdir / "meteor.png")

    # icicle.png (44x72)
    im = Image.new("RGBA", (44, 72), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.polygon([(8, 4), (36, 4), (22, 68)], fill=(125, 225, 255, 255))
    d.polygon([(12, 4), (22, 4), (22, 64)], fill=(225, 250, 255, 255))
    _add_pixel_outline(im, (28, 68, 112, 255)).save(hdir / "icicle.png")

    # ice_boost.png (96x24)
    im = Image.new("RGBA", (96, 24), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rounded_rectangle((2, 4, 94, 22), radius=6, fill=(72, 195, 245, 240))
    for cx in (18, 44, 70):
        d.polygon([(cx, 7), (cx + 12, 13), (cx, 19), (cx + 5, 13)], fill=(245, 252, 255, 255))
    im.save(hdir / "ice_boost.png")

    # void_portal.png (56x92)
    im = Image.new("RGBA", (56, 92), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.ellipse((4, 4, 52, 88), fill=(155, 58, 245, 235))
    d.ellipse((12, 14, 44, 78), fill=(255, 198, 72, 240))
    d.ellipse((20, 24, 36, 68), fill=(255, 250, 235, 255))
    _add_pixel_outline(im, (26, 10, 46, 255)).save(hdir / "void_portal.png")

    # platform_lava.png & platform_cyber.png (160x28)
    for fname, body, rim in (
        ("platform_lava.png", (62, 38, 44, 255), (255, 125, 42, 255)),
        ("platform_cyber.png", (28, 24, 66, 255), (75, 245, 255, 255)),
    ):
        im = Image.new("RGBA", (160, 28), (0, 0, 0, 0))
        d = ImageDraw.Draw(im)
        d.rounded_rectangle((2, 2, 158, 26), radius=6, fill=body)
        d.rectangle((4, 2, 156, 7), fill=rim)
        d.rounded_rectangle((2, 2, 158, 26), radius=6, outline=rim, width=2)
        im.save(hdir / fname)
    print("[OK] Generated 8 Biome Hazard sprites")


def generate_all_v3() -> None:
    generate_void_core_map()
    generate_v3_skins()
    generate_v3_items()
    generate_bosses()
    generate_hazards()


if __name__ == "__main__":
    generate_all_v3()
