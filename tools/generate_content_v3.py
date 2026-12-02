"""
Content v3 Asset Generator (Crisp Pixel-Art Edition — KHÔNG bóng bóng, sắc nét dễ nhìn):
1. Map 6 `void_core` (Lõi Thiên Thạch Hư Không): nền dịu mắt tách nền rõ, tile tối gọn, vật cản góc cạnh sắc nét, aerial 6 frame chuẩn duck clearance (y: 12..39).
2. 2 Hero/Skin mới: `thunder_wolf` & `cosmic_rex` (32x32 pixel-art chuẩn).
3. 3 Item mới: `energy_orb.png`, `heart.png`, `fever_star.png` (pixel-art sắc nét).
4. 6 Boss (`assets/images/bosses/<id>/{idle,enraged}.png`, 4 frames × 140x140 vẽ từ lưới 35x35 upscale NEAREST 4x!).
5. 8 Biome Hazard sprites (`assets/images/hazards/*.png` vẽ pixel-art góc cạnh sắc nét).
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


def _add_pixel_outline(img: Image.Image, outline_col: tuple[int, int, int, int] = (16, 12, 24, 255)) -> Image.Image:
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


def _upscale_pixel_art(small: Image.Image, target_size: tuple[int, int], outline_col=(16, 12, 24, 255)) -> Image.Image:
    outlined = _add_pixel_outline(small, outline_col)
    return outlined.resize(target_size, Image.Resampling.NEAREST)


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


# ==================== 1. MAP 6: VOID CORE (DỊU MẮT, SẮC NÉT, KHÔNG RỐI) ====================

def generate_void_core_map() -> None:
    out = IMG_DIR / "maps" / "void_core"
    out.mkdir(parents=True, exist_ok=True)
    W, H = 576, 324

    # bg_far: Nền đêm vũ trụ dịu mắt, tinh tế (KHÔNG vẽ vòng tròn bullseye lớn gây rối mắt!)
    far = Image.new("RGBA", (W, H), (0, 0, 0, 255))
    _draw_vertical_gradient(far, [
        (0.0, (12, 14, 30)),
        (0.42, (22, 19, 48)),
        (0.76, (38, 26, 68)),
        (1.0, (24, 18, 44)),
    ])
    fx = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    df = ImageDraw.Draw(fx)
    rng = random.Random(6063)
    # Dải sao mảnh gọn & tinh vân mờ nhẹ phía xa trên cao (tách hẳn vùng chạy phía dưới)
    for y_band, col in ((64, (92, 62, 152, 26)), (96, (128, 78, 175, 22)), (128, (72, 95, 165, 20))):
        df.rectangle((0, y_band, W, y_band + 22), fill=col)
    for _ in range(65):
        sx, sy = rng.randint(0, W - 1), rng.randint(6, 175)
        sc = rng.choice([(210, 220, 245, 180), (245, 225, 165, 165), (155, 215, 245, 155)])
        df.rectangle((sx, sy, sx + 1, sy + 1), fill=sc)
    # Đỉnh núi đá vũ trụ xa tít (low-contrast để không lẫn với vật cản)
    far_ridge = [(0, 250), (68, 196), (132, 222), (218, 184), (308, 226), (396, 190), (492, 224), (576, 202), (576, 324), (0, 324)]
    df.polygon(far_ridge, fill=(24, 18, 46, 255))
    far = Image.alpha_composite(far, fx)
    far.save(out / "bg_far.png")

    # bg_mid: Các khối đá cổ tự tối dịu phía xa (không có chi tiết sáng gắt gây nhầm với vật cản)
    mid = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dm = ImageDraw.Draw(mid)
    for ix, iy, iw, ih in ((52, 228, 74, 34), (250, 214, 92, 38), (446, 226, 78, 34)):
        dm.polygon([(ix, iy), (ix + iw, iy), (ix + iw - 12, iy + ih), (ix + 12, iy + ih)], fill=(32, 24, 58, 220))
        dm.line([(ix + 2, iy), (ix + iw - 2, iy)], fill=(96, 78, 142, 200), width=2)
    dm.rectangle((0, 276, W, H), fill=(20, 16, 38, 255))
    mid.save(out / "bg_mid.png")

    # tile.png (32x32 seamless: mặt đường trên sáng sắc nét, phần đáy tối trầm để thanh Skill/FEVER nổi 100%)
    tile = Image.new("RGBA", (32, 32), (22, 18, 40, 255))
    dt = ImageDraw.Draw(tile)
    dt.rectangle((0, 0, 31, 3), fill=(235, 188, 72, 255))   # Mép đường vàng sắc nét
    dt.rectangle((0, 4, 31, 5), fill=(118, 72, 178, 255))   # Viền tím dưới mép
    dt.rectangle((0, 6, 31, 31), fill=(22, 18, 40, 255))    # Thân đá tối dịu
    # Vân gạch đá tối tinh tế (không chói mắt)
    dt.line([(0, 14), (31, 14)], fill=(34, 28, 60, 255), width=1)
    dt.line([(15, 6), (15, 14)], fill=(34, 28, 60, 255), width=1)
    dt.line([(0, 24), (31, 24)], fill=(30, 24, 54, 255), width=1)
    dt.line([(7, 14), (7, 24)], fill=(30, 24, 54, 255), width=1)
    dt.line([(23, 14), (23, 24)], fill=(30, 24, 54, 255), width=1)
    tile.save(out / "tile.png")

    # ground_1: Tinh thể gai nhọn Hư Không (pixel-art 24x24 -> 96x96 NEAREST)
    s1 = Image.new("RGBA", (24, 24), (0, 0, 0, 0))
    dg = ImageDraw.Draw(s1)
    dg.polygon([(12, 2), (6, 22), (18, 22)], fill=(142, 66, 228, 255))
    dg.polygon([(12, 2), (7, 22), (12, 22)], fill=(198, 128, 255, 255))
    dg.polygon([(5, 11), (2, 22), (8, 22)], fill=(112, 48, 190, 255))
    dg.polygon([(19, 12), (16, 22), (22, 22)], fill=(102, 42, 175, 255))
    dg.line([(12, 5), (12, 20)], fill=(255, 224, 110, 255), width=1)
    _upscale_pixel_art(s1, (96, 96)).save(out / "ground_1.png")

    # ground_2: Khối đá thiên thạch nứt vàng góc cạnh (24x24 -> 96x96 NEAREST)
    s2 = Image.new("RGBA", (24, 24), (0, 0, 0, 0))
    dg = ImageDraw.Draw(s2)
    dg.polygon([(4, 22), (3, 12), (9, 5), (17, 7), (21, 14), (20, 22)], fill=(66, 48, 92, 255))
    dg.polygon([(9, 5), (4, 12), (10, 14), (15, 7)], fill=(96, 74, 128, 255))
    dg.line([(9, 7), (12, 13), (9, 20)], fill=(255, 198, 68, 255), width=1)
    dg.line([(12, 13), (18, 12)], fill=(255, 232, 132, 255), width=1)
    _upscale_pixel_art(s2, (96, 96)).save(out / "ground_2.png")

    # ground_3: Trụ đá cổ tự sắc cạnh (24x24 -> 96x96 NEAREST)
    s3 = Image.new("RGBA", (24, 24), (0, 0, 0, 0))
    dg = ImageDraw.Draw(s3)
    dg.rectangle((6, 5, 18, 22), fill=(76, 58, 114, 255))
    dg.rectangle((5, 4, 19, 7), fill=(112, 88, 158, 255))
    dg.rectangle((4, 19, 20, 22), fill=(58, 42, 92, 255))
    # Khắc rune hình thoi sáng vàng (sắc nét, không vẽ hình tròn)
    dg.polygon([(12, 9), (9, 13), (12, 17), (15, 13)], fill=(255, 208, 72, 255))
    dg.point((12, 13), fill=(255, 250, 220, 255))
    _upscale_pixel_art(s3, (96, 96)).save(out / "ground_3.png")

    # special: Tháp Obelisk Hư Không sắc cạnh (20x24 -> 80x96 NEAREST)
    sp = Image.new("RGBA", (20, 24), (0, 0, 0, 0))
    ds = ImageDraw.Draw(sp)
    ds.polygon([(10, 2), (5, 7), (4, 22), (16, 22), (15, 7)], fill=(64, 42, 102, 255))
    ds.polygon([(10, 2), (5, 7), (10, 22)], fill=(92, 64, 138, 255))
    ds.polygon([(10, 6), (7, 11), (10, 16), (13, 11)], fill=(255, 205, 68, 255))
    ds.line([(10, 8), (10, 14)], fill=(255, 250, 215, 255), width=1)
    ds.rectangle((3, 20, 17, 22), fill=(185, 95, 255, 255))
    _upscale_pixel_art(sp, (80, 96)).save(out / "special.png")

    # aerial_1..6: Dơi/Drone Hư Không góc cạnh sắc nét (17x17 -> 68x68 NEAREST, STRICT y: 12..39 -> pixel y: 3..9!)
    for idx in range(1, 7):
        sm = Image.new("RGBA", (17, 17), (0, 0, 0, 0))
        da = ImageDraw.Draw(sm)
        wing_dy = (-1, 0, 1, 1, 0, -1)[idx - 1]
        # Cánh sắc nhọn góc cạnh phía sau
        da.polygon([(7, 6), (14, max(4, min(8, 5 + wing_dy))), (12, 8)], fill=(178, 86, 248, 255))
        da.polygon([(8, 6), (13, max(4, min(8, 5 + wing_dy))), (10, 7)], fill=(224, 152, 255, 255))
        # Thân giáp góc cạnh hướng sang trái
        da.polygon([(2, 6), (5, 4), (10, 4), (11, 7), (9, 8), (5, 8)], fill=(54, 34, 88, 255))
        da.rectangle((4, 5, 7, 6), fill=(255, 212, 68, 255))  # Kính ngắm vàng sắc nét
        da.point((4, 5), fill=(255, 250, 220, 255))
        _upscale_pixel_art(sm, (68, 68)).save(out / f"aerial_{idx}.png")
    print("[OK] Regenerated crisp pixel-art Map 6: void_core")


# ==================== 2. 2 NEW HERO SKINS (32x32) ====================

def _draw_thunder_wolf_frame(anim: str, idx: int) -> Image.Image:
    im = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    fur = (44, 62, 118, 255)
    fur_hi = (88, 126, 196, 255)
    bolt = (255, 225, 65, 255)
    bolt_hi = (255, 250, 175, 255)
    eye = (80, 245, 255, 255)

    if anim == "bow":
        d.polygon([(2, 18), (9, 14), (7, 20), (13, 19), (6, 24)], fill=bolt)
        d.rectangle((9, 16, 24, 25), fill=fur)
        d.rectangle((11, 16, 20, 19), fill=bolt)
        d.rectangle((17, 13, 29, 22), fill=fur)
        d.polygon([(18, 13), (20, 9), (23, 13)], fill=fur_hi)
        d.rectangle((22, 16, 26, 18), fill=eye)
        s = (idx % 2) * 3
        d.rectangle((10 + s, 24, 14 + s, 27), fill=fur_hi)
        d.rectangle((19 - s, 24, 23 - s, 27), fill=fur_hi)
        return _add_pixel_outline(im, (14, 18, 38, 255))

    bob = -1 if (anim == "move" and idx in (1, 4)) else (-2 if anim == "jump" else (1 if anim == "idle" and idx == 1 else 0))
    d.polygon([(9, 20 + bob), (3, 15 + bob), (6, 20 + bob), (2, 24 + bob), (10, 22 + bob)], fill=bolt)
    d.rectangle((10, 15 + bob, 22, 24 + bob), fill=fur)
    d.polygon([(11, 15 + bob), (15, 19 + bob), (19, 15 + bob)], fill=bolt)
    d.rectangle((14, 16 + bob, 18, 18 + bob), fill=bolt_hi)
    d.rectangle((11, 6 + bob, 25, 16 + bob), fill=fur)
    d.polygon([(12, 7 + bob), (13, 2 + bob), (16, 7 + bob)], fill=fur_hi)
    d.polygon([(19, 7 + bob), (22, 2 + bob), (23, 7 + bob)], fill=fur_hi)
    d.polygon([(10, 9 + bob), (7, 12 + bob), (11, 13 + bob)], fill=bolt)
    d.rectangle((18, 10 + bob, 23, 12 + bob), fill=eye)
    d.rectangle((22, 13 + bob, 26, 15 + bob), fill=fur_hi)
    if anim == "move":
        stride = (-3, -1, 2, 3, 1, -2)[idx % 6]
        d.rectangle((11 + stride, 24, 15 + stride, 27), fill=fur_hi)
        d.rectangle((18 - stride, 24, 22 - stride, 27), fill=fur_hi)
    else:
        d.rectangle((11, 24 + bob, 15, 27 + bob), fill=fur_hi)
        d.rectangle((18, 24 + bob, 22, 27 + bob), fill=fur_hi)
    return _add_pixel_outline(im, (14, 18, 38, 255))


def _draw_cosmic_rex_frame(anim: str, idx: int) -> Image.Image:
    im = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    gold = (248, 192, 54, 255)
    gold_hi = (255, 242, 148, 255)
    cosmos = (118, 52, 198, 255)
    star = (115, 242, 255, 255)

    if anim == "bow":
        wave = idx % 2
        d.polygon([(3, 17 + wave), (13, 14), (13, 24), (4, 24 + wave)], fill=cosmos)
        d.rectangle((10, 15, 27, 25), fill=gold)
        d.rectangle((13, 16, 24, 18), fill=gold_hi)
        d.rectangle((21, 18, 25, 20), fill=star)
        d.polygon([(14, 15), (16, 11), (19, 15), (21, 11), (23, 15)], fill=gold_hi)
        d.rectangle((12, 24, 16, 27), fill=gold)
        d.rectangle((20, 24, 24, 27), fill=gold)
        return _add_pixel_outline(im, (38, 20, 56, 255))

    bob = -1 if (anim == "move" and idx in (1, 4)) else (-2 if anim == "jump" else (1 if anim == "idle" and idx == 1 else 0))
    wave = (idx % 3) - 1
    d.polygon([(12, 14 + bob), (3, 16 + bob + wave), (4, 25 + bob + wave), (13, 23 + bob)], fill=cosmos)
    d.point((6, 19 + bob + wave), fill=gold_hi)
    d.point((9, 22 + bob + wave), fill=star)
    d.rectangle((10, 14 + bob, 23, 24 + bob), fill=gold)
    d.rectangle((15, 17 + bob, 19, 21 + bob), fill=star)
    d.rectangle((11, 6 + bob, 26, 15 + bob), fill=gold)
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


# ==================== 3. 3 NEW ITEMS (CRISP PIXEL-ART 16x16 -> 64x64) ====================

def generate_v3_items() -> None:
    items_dir = IMG_DIR / "items"
    items_dir.mkdir(parents=True, exist_ok=True)

    # energy_orb.png: Viên pha lê sét bát giác sắc nét (16x16 -> 64x64)
    im = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.polygon([(8, 1), (14, 5), (14, 11), (8, 15), (2, 11), (2, 5)], fill=(58, 178, 245, 255))
    d.polygon([(8, 2), (12, 5), (12, 11), (8, 14), (4, 11), (4, 5)], fill=(108, 234, 255, 255))
    d.polygon([(9, 3), (5, 8), (8, 8), (7, 13), (11, 7), (8, 7)], fill=(255, 232, 72, 255))
    _upscale_pixel_art(im, (64, 64), (16, 18, 42, 255)).save(items_dir / "energy_orb.png")

    # heart.png: Trái tim pixel-art sắc nét (16x16 -> 64x64)
    im = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    px = [
        (3, 3, 6, 6), (10, 3, 13, 6),
        (2, 4, 14, 8), (3, 9, 13, 10), (5, 11, 11, 12), (7, 13, 9, 14),
    ]
    for box in px:
        d.rectangle(box, fill=(232, 46, 74, 255))
    d.rectangle((4, 4, 5, 6), fill=(255, 168, 188, 255))
    _upscale_pixel_art(im, (64, 64), (48, 12, 22, 255)).save(items_dir / "heart.png")

    # fever_star.png: Ngôi sao vàng pixel-art sắc nét (16x16 -> 64x64)
    im = Image.new("RGBA", (16, 16), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    pts = []
    for i in range(10):
        ang = -math.pi / 2 + i * (math.pi / 5)
        r = 6.8 if i % 2 == 0 else 3.0
        pts.append((8 + round(math.cos(ang) * r), 8 + round(math.sin(ang) * r)))
    d.polygon(pts, fill=(255, 206, 48, 255))
    d.rectangle((7, 6, 9, 9), fill=(255, 248, 188, 255))
    _upscale_pixel_art(im, (64, 64), (62, 32, 12, 255)).save(items_dir / "fever_star.png")
    print("[OK] Generated crisp pixel-art items: energy_orb.png, heart.png, fever_star.png")


# ==================== 4. 6 CRISP PIXEL-ART BOSSES (35x35 -> 140x140 NEAREST 4x) ====================

def _draw_boss_frame(boss_id: str, idx: int, enraged: bool) -> Image.Image:
    """Vẽ 6 Boss phong cách pixel-art giáp chiến sắc nét (35x35 -> 140x140 NEAREST, KHÔNG bóng bóng!)."""
    sm = Image.new("RGBA", (35, 35), (0, 0, 0, 0))
    d = ImageDraw.Draw(sm)
    bob = (-1, 0, 1, 0)[idx % 4]
    wing = (-4, -1, 3, -1)[idx % 4]
    eye_col = (255, 58, 68, 255) if enraged else (255, 238, 92, 255)

    if boss_id == "storm_roc":
        # ĐẠI BÀNG CHIẾN GIÁP STORM ROC (cánh lông nhọn, mỏ vàng khoằm, giáp ngực kim loại)
        feather = (182, 48, 56, 255) if enraged else (34, 134, 86, 255)
        feather_hi = (242, 118, 72, 255) if enraged else (84, 198, 126, 255)
        gold = (248, 196, 58, 255)
        head_c = (232, 238, 245, 255)
        # Cánh lớn sắc cạnh vỗ theo nhịp
        d.polygon([(14, 16 + bob), (32, 6 + bob + wing), (31, 14 + bob + wing), (22, 21 + bob)], fill=feather)
        d.polygon([(15, 15 + bob), (29, 7 + bob + wing), (25, 13 + bob + wing)], fill=feather_hi)
        # Lông đuôi xòe nhọn
        d.polygon([(22, 21 + bob), (32, 20 + bob), (29, 26 + bob), (20, 24 + bob)], fill=feather)
        # Thân + giáp ngực vàng
        d.polygon([(10, 13 + bob), (23, 14 + bob), (24, 23 + bob), (12, 24 + bob)], fill=feather)
        d.rectangle((12, 16 + bob, 18, 22 + bob), fill=gold)
        # Đầu đại bàng & mào sừng
        d.rectangle((6, 9 + bob, 15, 16 + bob), fill=head_c)
        d.polygon([(11, 9 + bob), (16, 5 + bob), (15, 10 + bob)], fill=gold)
        # Mỏ khoằm sắc bén
        d.polygon([(2, 13 + bob), (7, 11 + bob), (7, 16 + bob), (4, 16 + bob)], fill=gold)
        # Mắt dữ + lông mày nghiêng
        d.rectangle((8, 11 + bob, 11, 13 + bob), fill=(22, 16, 28, 255))
        d.rectangle((8, 12 + bob, 10, 13 + bob), fill=eye_col)
        # Móng vuốt thép dưới chân
        d.line([(13, 24 + bob), (10, 29 + bob)], fill=gold, width=2)
        d.line([(18, 24 + bob), (16, 29 + bob)], fill=gold, width=2)

    elif boss_id == "pharaoh_scorp":
        # BỌ CẠP PHARAOH GIÁP VÀNG (mũ Pharaoh sọc, đuôi đốt móc nọc, 2 càng chiến)
        gold = (224, 86, 44, 255) if enraged else (218, 164, 52, 255)
        gold_hi = (255, 180, 96, 255) if enraged else (255, 224, 112, 255)
        dark = (52, 42, 74, 255)
        venom = (255, 62, 78, 255) if enraged else (72, 242, 165, 255)
        # Đuôi bọ cạp đốt giáp cong trên đỉnh
        for sx, sy in ((27, 20), (29, 14), (27, 9), (22, 6), (16, 6)):
            d.rectangle((sx - 2, sy - 2 + bob, sx + 2, sy + 2 + bob), fill=gold)
            d.point((sx, sy - 1 + bob), fill=gold_hi)
        # Mũi kim nọc độc sắc nhọn chỉ về phía Hero
        d.polygon([(14, 5 + bob), (7, 8 + bob), (14, 10 + bob)], fill=venom)
        # Thân giáp đen-vàng phân đốt
        d.polygon([(10, 17 + bob), (27, 16 + bob), (29, 26 + bob), (10, 26 + bob)], fill=dark)
        for rx in (13, 18, 23):
            d.rectangle((rx, 17 + bob, rx + 3, 24 + bob), fill=gold)
        # Mũ Pharaoh sọc trước đầu
        d.polygon([(9, 14 + bob), (16, 11 + bob), (17, 22 + bob), (8, 21 + bob)], fill=gold)
        d.line([(10, 15 + bob), (16, 15 + bob)], fill=dark, width=1)
        d.line([(10, 18 + bob), (16, 18 + bob)], fill=dark, width=1)
        d.rectangle((10, 16 + bob, 13, 18 + bob), fill=eye_col)
        # Càng chiến khổng lồ có răng cưa phía trước
        d.polygon([(2, 18 + bob), (9, 19 + bob), (10, 26 + bob), (3, 27 + bob), (6, 23 + bob)], fill=gold_hi)
        # Chân bọ cạp
        for lx in (13, 18, 23, 27):
            d.line([(lx, 26 + bob), (lx - 2, 30 + bob)], fill=gold, width=2)

    elif boss_id == "magma_wyrm":
        # RỒNG NHAM THẠCH MAGMA WYRM (đầu rồng sừng nhọn, hàm răng lửa, cánh đá núi lửa)
        rock = (96, 26, 30, 255) if enraged else (58, 34, 46, 255)
        rock_hi = (158, 48, 42, 255) if enraged else (96, 56, 72, 255)
        lava = (255, 206, 54, 255)
        fire = (255, 88, 32, 255)
        # Cánh rồng góc cạnh rực lửa
        d.polygon([(16, 15 + bob), (32, 4 + bob + wing), (30, 17 + bob + wing // 2), (22, 22 + bob)], fill=fire)
        d.polygon([(16, 15 + bob), (31, 5 + bob + wing), (24, 13 + bob + wing // 2)], fill=rock_hi)
        # Thân rồng phủ vảy đá & gai sống lưng
        d.polygon([(11, 13 + bob), (25, 13 + bob), (27, 26 + bob), (13, 26 + bob)], fill=rock)
        for sx in (15, 19, 23):
            d.polygon([(sx, 13 + bob), (sx + 2, 7 + bob), (sx + 4, 13 + bob)], fill=lava)
        # Đầu rồng góc cạnh + sừng lớn
        d.polygon([(3, 11 + bob), (14, 9 + bob), (16, 18 + bob), (4, 18 + bob)], fill=rock_hi)
        d.polygon([(11, 9 + bob), (18, 3 + bob), (15, 11 + bob)], fill=lava)
        # Hàm dưới há rộng phun lửa + răng nanh trắng
        d.polygon([(4, 20 + bob), (15, 19 + bob), (15, 24 + bob), (6, 24 + bob)], fill=rock)
        d.rectangle((5, 18 + bob, 13, 20 + bob), fill=fire)
        for tx in (5, 8, 11):
            d.point((tx, 18 + bob), fill=(255, 250, 235, 255))
            d.point((tx + 1, 20 + bob), fill=(255, 250, 235, 255))
        # Mắt rực cháy + vết nứt nham thạch trên thân
        d.rectangle((7, 13 + bob, 11, 15 + bob), fill=eye_col)
        d.line([(16, 17 + bob), (21, 21 + bob), (18, 25 + bob)], fill=lava, width=1)

    elif boss_id == "frost_titan":
        # KHỔNG LỒ BĂNG FROST TITAN (golem pha lê góc cạnh, vương miện băng, vai giáp lớn)
        ice = (138, 72, 235, 255) if enraged else (56, 158, 218, 255)
        ice_hi = (212, 165, 255, 255) if enraged else (165, 236, 255, 255)
        ice_dk = (76, 36, 136, 255) if enraged else (32, 92, 148, 255)
        # Vương miện tinh thể nhọn 3 đỉnh
        d.polygon([(17, 2 + bob), (13, 10 + bob), (21, 10 + bob)], fill=ice_hi)
        d.polygon([(11, 5 + bob), (9, 11 + bob), (14, 11 + bob)], fill=ice)
        d.polygon([(23, 5 + bob), (20, 11 + bob), (25, 11 + bob)], fill=ice)
        # Vai giáp băng khổng lồ góc cạnh
        d.polygon([(4, 13 + bob), (11, 10 + bob), (12, 22 + bob), (5, 21 + bob)], fill=ice_hi)
        d.polygon([(23, 10 + bob), (30, 13 + bob), (29, 21 + bob), (22, 22 + bob)], fill=ice_dk)
        # Thân hình lục giác sắc nét
        d.polygon([(10, 10 + bob), (24, 10 + bob), (26, 23 + bob), (17, 31 + bob), (8, 23 + bob)], fill=ice)
        d.polygon([(10, 10 + bob), (17, 10 + bob), (17, 30 + bob), (8, 23 + bob)], fill=ice_hi)
        # Khe mắt lạnh lẽo + lõi tinh thể ngực
        d.rectangle((11, 13 + bob, 15, 15 + bob), fill=(20, 22, 40, 255))
        d.rectangle((19, 13 + bob, 23, 15 + bob), fill=(20, 22, 40, 255))
        d.rectangle((12, 14 + bob, 14, 15 + bob), fill=eye_col)
        d.rectangle((20, 14 + bob, 22, 15 + bob), fill=eye_col)
        d.polygon([(17, 18 + bob), (13, 22 + bob), (17, 26 + bob), (21, 22 + bob)], fill=eye_col)
        d.point((17, 22 + bob), fill=(255, 255, 255, 255))

    elif boss_id == "omega_99":
        # CHIẾN GIÁP CYBER OMEGA-99 (phi thuyền chiến đấu góc cạnh, 2 nòng pháo railgun, visor laser)
        hull = (86, 36, 118, 255) if enraged else (46, 56, 86, 255)
        hull_hi = (146, 68, 178, 255) if enraged else (88, 106, 152, 255)
        neon = (255, 62, 158, 255) if enraged else (58, 235, 255, 255)
        # Cánh tàng hình trên & dưới
        d.polygon([(14, 11 + bob), (29, 4 + bob), (31, 11 + bob), (20, 14 + bob)], fill=hull_hi)
        d.polygon([(14, 24 + bob), (29, 31 + bob), (31, 24 + bob), (20, 21 + bob)], fill=hull)
        # Thân bọc thép bát giác sắc nét
        d.polygon([(7, 13 + bob), (13, 9 + bob), (27, 10 + bob), (30, 17 + bob), (27, 25 + bob), (13, 26 + bob), (7, 22 + bob)], fill=hull)
        d.polygon([(13, 9 + bob), (27, 10 + bob), (29, 15 + bob), (8, 15 + bob)], fill=hull_hi)
        # Khe kính visor quét laser
        d.rectangle((8, 15 + bob, 21, 20 + bob), fill=(16, 14, 28, 255))
        d.rectangle((9, 16 + bob, 19, 19 + bob), fill=neon)
        d.rectangle((10, 17 + bob, 15, 18 + bob), fill=(255, 255, 255, 255))
        # Hai nòng pháo railgun nhô ra phía trước
        d.rectangle((2, 11 + bob, 11, 13 + bob), fill=hull_hi)
        d.rectangle((2, 11 + bob, 4, 13 + bob), fill=neon)
        d.rectangle((2, 22 + bob, 11, 24 + bob), fill=hull_hi)
        d.rectangle((2, 22 + bob, 4, 24 + bob), fill=neon)
        # Phản lực phía sau
        jet = 3 + (idx % 2) * 2
        d.polygon([(30, 15 + bob), (30 + min(4, jet), 17 + bob), (30, 20 + bob)], fill=neon)

    else:  # chrono_rex (TRÙM CUỐI: HOÀNG ĐẾ KHỦNG LONG CƠ GIÁP CHRONO REX!)
        armor = (132, 32, 92, 255) if enraged else (54, 34, 96, 255)
        armor_hi = (196, 68, 138, 255) if enraged else (98, 66, 162, 255)
        gold = (255, 204, 58, 255)
        gold_hi = (255, 244, 168, 255)
        core = (255, 72, 112, 255) if enraged else (72, 242, 255, 255)

        # Cánh năng lượng / gai lưng hoàng kim phía sau
        d.polygon([(20, 12 + bob), (32, 5 + bob + wing // 2), (28, 17 + bob)], fill=gold)
        d.polygon([(22, 19 + bob), (33, 18 + bob), (27, 26 + bob)], fill=armor_hi)
        # Thân khủng long cơ giáp uy vệ
        d.polygon([(12, 17 + bob), (25, 15 + bob), (28, 29 + bob), (14, 30 + bob)], fill=armor)
        d.polygon([(14, 17 + bob), (24, 16 + bob), (24, 23 + bob), (14, 23 + bob)], fill=armor_hi)
        # Lõi Thời Không hình kim cương trước ngực
        d.polygon([(18, 20 + bob), (15, 24 + bob), (18, 28 + bob), (21, 24 + bob)], fill=core)
        d.point((18, 24 + bob), fill=(255, 255, 255, 255))
        # Đầu T-Rex giáp sắc cạnh hướng sang trái
        d.polygon([(3, 9 + bob), (19, 7 + bob), (22, 16 + bob), (3, 16 + bob)], fill=armor_hi)
        d.rectangle((4, 9 + bob, 18, 11 + bob), fill=gold)
        # Vương miện 3 sừng hoàng kim trên đỉnh đầu
        d.polygon([(8, 8 + bob), (10, 2 + bob), (12, 8 + bob)], fill=gold_hi)
        d.polygon([(13, 8 + bob), (16, 1 + bob), (18, 8 + bob)], fill=gold)
        d.polygon([(19, 9 + bob), (23, 4 + bob), (22, 10 + bob)], fill=gold)
        # Hàm dưới sắc nhọn + răng nanh trắng sáng
        d.polygon([(4, 18 + bob), (17, 17 + bob), (17, 22 + bob), (6, 22 + bob)], fill=armor)
        for tx in (5, 8, 11, 14):
            d.point((tx, 16 + bob), fill=(255, 255, 255, 255))
            d.point((tx + 1, 18 + bob), fill=(255, 255, 255, 255))
        # Mắt chiến thần sắc lẹm
        d.rectangle((7, 12 + bob, 12, 14 + bob), fill=(18, 12, 26, 255))
        d.rectangle((8, 12 + bob, 11, 14 + bob), fill=core)
        # Vuốt tay vàng sắc nhọn
        d.polygon([(9, 24 + bob), (14, 24 + bob), (12, 28 + bob), (8, 27 + bob)], fill=gold)

    return _upscale_pixel_art(sm, (140, 140), (16, 10, 24, 255))


def generate_bosses() -> None:
    boss_ids = ("storm_roc", "pharaoh_scorp", "magma_wyrm", "frost_titan", "omega_99", "chrono_rex")
    for bid in boss_ids:
        bdir = IMG_DIR / "bosses" / bid
        bdir.mkdir(parents=True, exist_ok=True)
        _make_sheet([_draw_boss_frame(bid, i, False) for i in range(4)], bdir / "idle.png")
        _make_sheet([_draw_boss_frame(bid, i, True) for i in range(4)], bdir / "enraged.png")
    print("[OK] Regenerated 6 crisp pixel-art Bosses (idle + enraged)")


# ==================== 5. CRISP PIXEL-ART BIOME HAZARD SPRITES ====================

def generate_hazards() -> None:
    hdir = IMG_DIR / "hazards"
    hdir.mkdir(parents=True, exist_ok=True)

    # bounce_pad.png (Nấm lò xo pixel-art 18x11 -> 72x44)
    im = Image.new("RGBA", (18, 11), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle((6, 6, 11, 10), fill=(224, 206, 172, 255))
    d.line([(6, 7), (11, 7)], fill=(145, 128, 102, 255), width=1)
    d.line([(6, 9), (11, 9)], fill=(145, 128, 102, 255), width=1)
    d.polygon([(1, 6), (3, 2), (14, 2), (16, 6)], fill=(228, 52, 68, 255))
    d.rectangle((4, 3, 5, 4), fill=(255, 246, 215, 255))
    d.rectangle((9, 2, 10, 3), fill=(255, 246, 215, 255))
    d.rectangle((12, 4, 13, 5), fill=(255, 246, 215, 255))
    _upscale_pixel_art(im, (72, 44), (34, 14, 18, 255)).save(hdir / "bounce_pad.png")

    # quicksand.png (Hố cát lún 42x6 -> 168x24)
    im = Image.new("RGBA", (42, 6), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle((1, 1, 40, 5), fill=(176, 118, 46, 255))
    d.rectangle((2, 1, 39, 2), fill=(228, 174, 88, 255))
    for rx in range(5, 38, 8):
        d.rectangle((rx, 3, rx + 3, 3), fill=(122, 74, 24, 255))
    _upscale_pixel_art(im, (168, 24), (62, 34, 14, 255)).save(hdir / "quicksand.png")

    # platform_lava.png (Cầu đá obsidian trên dung nham 56x7 -> 224x28)
    im = Image.new("RGBA", (56, 7), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle((1, 1, 54, 5), fill=(68, 44, 56, 255))
    d.rectangle((1, 1, 54, 2), fill=(248, 148, 54, 255))
    for sx in range(6, 52, 10):
        d.line([(sx, 3), (sx, 5)], fill=(255, 198, 72, 255), width=1)
    _upscale_pixel_art(im, (224, 28), (24, 12, 18, 255)).save(hdir / "platform_lava.png")

    # platform_cyber.png (Đường ray thép neon 60x7 -> 240x28)
    im = Image.new("RGBA", (60, 7), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle((1, 1, 58, 5), fill=(42, 54, 92, 255))
    d.rectangle((1, 1, 58, 2), fill=(72, 238, 255, 255))
    for sx in range(6, 56, 10):
        d.rectangle((sx, 3, sx + 4, 4), fill=(240, 88, 198, 255))
    _upscale_pixel_art(im, (240, 28), (16, 20, 38, 255)).save(hdir / "platform_cyber.png")

    # meteor.png (Thiên thạch đá lửa góc cạnh 14x14 -> 56x56, KHÔNG hình tròn trơn!)
    im = Image.new("RGBA", (14, 14), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.polygon([(7, 1), (12, 4), (13, 9), (9, 13), (4, 13), (1, 9), (2, 4)], fill=(64, 38, 48, 255))
    d.polygon([(7, 1), (11, 4), (7, 8), (2, 5)], fill=(104, 62, 72, 255))
    d.line([(7, 3), (6, 8), (9, 11)], fill=(255, 198, 62, 255), width=1)
    d.line([(6, 8), (3, 9)], fill=(255, 112, 42, 255), width=1)
    _upscale_pixel_art(im, (56, 56), (22, 10, 16, 255)).save(hdir / "meteor.png")

    # icicle.png (Mũi giáo nhũ băng sắc nhọn 11x16 -> 44x64)
    im = Image.new("RGBA", (11, 16), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.polygon([(5, 1), (9, 6), (7, 14), (3, 14), (1, 6)], fill=(78, 198, 248, 255))
    d.polygon([(5, 1), (5, 14), (2, 6)], fill=(198, 245, 255, 255))
    _upscale_pixel_art(im, (44, 64), (18, 42, 74, 255)).save(hdir / "icicle.png")

    # ice_boost.png (Đường trượt tăng tốc mũi tên chevron 28x6 -> 112x24)
    im = Image.new("RGBA", (28, 6), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.rectangle((1, 1, 26, 5), fill=(46, 152, 218, 255))
    d.rectangle((1, 1, 26, 2), fill=(158, 242, 255, 255))
    for ax in (5, 12, 19):
        d.polygon([(ax, 2), (ax + 3, 3), (ax, 5)], fill=(255, 255, 255, 255))
    _upscale_pixel_art(im, (112, 24), (16, 38, 68, 255)).save(hdir / "ice_boost.png")

    # void_portal.png (Cổng dịch chuyển khung bát giác sắc nét 14x23 -> 56x92, KHÔNG hình oval!)
    im = Image.new("RGBA", (14, 23), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.polygon([(7, 1), (12, 5), (12, 18), (7, 22), (2, 18), (2, 5)], fill=(64, 40, 108, 255))
    d.polygon([(7, 3), (10, 6), (10, 17), (7, 20), (4, 17), (4, 6)], fill=(182, 82, 255, 255))
    d.polygon([(7, 6), (9, 9), (9, 14), (7, 17), (5, 14), (5, 9)], fill=(255, 218, 92, 255))
    d.line([(7, 8), (7, 15)], fill=(255, 252, 230, 255), width=1)
    _upscale_pixel_art(im, (56, 92), (18, 10, 34, 255)).save(hdir / "void_portal.png")
    print("[OK] Regenerated 8 crisp pixel-art Biome Hazard sprites")


if __name__ == "__main__":
    generate_void_core_map()
    generate_v3_skins()
    generate_v3_items()
    generate_bosses()
    generate_hazards()
    print("=== ALL CRISP PIXEL-ART V3 ASSETS GENERATED SUCCESSFULLY ===")
