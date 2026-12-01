"""
Content v2 Asset Generator - Sinh toàn bộ pixel-art sắc nét cho:
- 4 Bản đồ mới (desert, volcano, glacier, cyber): 2 lớp parallax seamless, tile mặt đất liền mạch,
  3 vật cản mặt đất, 1 vật cản đặc trưng và 6 frame sinh vật bay chuẩn độ cao cúi.
- 5 Skin độc lạ hoàn toàn mới (ninja_cat, cyber_bot, astro_capy, ghost_knight, slime_king):
  đủ 5 sprite sheet (idle, move, jump, bow, slash_sword) với silhouette riêng biệt 100%.
- 3 Vật phẩm mới (Magnet.png, SlowMo.png, DoubleJump.png).
"""
from __future__ import annotations

import math
import random
from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
IMG_DIR = ROOT / "assets" / "images"


# ==================== HELPERS ====================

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
                local_t = (ty - p0) / max(1e-6, p1 - p0)
                col = _lerp_color(c0, c1, local_t)
                break
        draw.line([(0, y), (w, y)], fill=(*col, 255))


def _tile_draw_polygon(draw: ImageDraw.ImageDraw, pts: list[tuple[int, int]], w: int, **kwargs) -> None:
    """Vẽ đa giác lặp ngang (seamless tiling) qua mép trái/phải."""
    for shift in (-w, 0, w):
        shifted = [(x + shift, y) for x, y in pts]
        draw.polygon(shifted, **kwargs)


def _add_pixel_outline(img: Image.Image, outline_col: tuple[int, int, int, int] = (20, 18, 28, 255)) -> Image.Image:
    """Thêm viền pixel 1px sắc nét quanh mọi pixel không trong suốt."""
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


def _tint_slash_sheet(target_path: Path, palette_fn) -> None:
    """Tạo slash_sword.png mang màu năng lượng riêng từ template gốc."""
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
                px[x, y] = (
                    max(0, min(255, int(nr))),
                    max(0, min(255, int(ng))),
                    max(0, min(255, int(nb))),
                    a,
                )
        target_path.parent.mkdir(parents=True, exist_ok=True)
        rgba.save(target_path)


# ==================== 1. MAP GENERATORS ====================

def _gen_desert_map() -> None:
    out = IMG_DIR / "maps" / "desert"
    out.mkdir(parents=True, exist_ok=True)
    W, H = 576, 324

    # bg_far: Hoàng hôn sa mạc + Mặt trời + Kim tự tháp + Cồn cát xa
    far = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    _draw_vertical_gradient(far, [
        (0.0, (74, 42, 94)),
        (0.35, (195, 92, 62)),
        (0.68, (245, 165, 76)),
        (1.0, (235, 190, 110)),
    ])
    # Mặt trời hoàng hôn & mây ấm (alpha_composite lên nền đục 100%)
    sky_fx = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dsf = ImageDraw.Draw(sky_fx)
    dsf.ellipse((410, 42, 502, 134), fill=(255, 222, 130, 110))
    dsf.ellipse((424, 56, 488, 120), fill=(255, 238, 165, 235))
    for cx, cy, cw in ((80, 58, 72), (240, 44, 90), (350, 74, 60)):
        dsf.rounded_rectangle((cx, cy, cx + cw, cy + 12), radius=6, fill=(255, 205, 145, 150))
    far = Image.alpha_composite(far, sky_fx)
    d = ImageDraw.Draw(far)
    # Kim tự tháp (mặt sáng & mặt tối)
    pyramids = [(120, 230, 150, 108), (285, 238, 190, 136), (485, 235, 120, 86)]
    for cx, base_y, bw, bh in pyramids:
        apex = (cx, base_y - bh)
        left = (cx - bw // 2, base_y)
        right = (cx + bw // 2, base_y)
        mid_b = (cx + bw // 10, base_y)
        _tile_draw_polygon(d, [apex, left, mid_b], W, fill=(208, 138, 66, 255))
        _tile_draw_polygon(d, [apex, mid_b, right], W, fill=(142, 82, 48, 255))
    # Dải cồn cát xa liền mạch
    far_ridge = [(x, int(238 + 14 * math.sin(2 * math.pi * x / W) + 6 * math.cos(4 * math.pi * x / W))) for x in range(0, W + 8, 8)]
    far_ridge += [(W, H), (0, H)]
    d.polygon(far_ridge, fill=(214, 145, 72, 255))
    far.save(out / "bg_far.png")

    # bg_mid: Cồn cát gần + ốc đảo cọ + cột đá cổ (seamless)
    mid = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dm = ImageDraw.Draw(mid)
    mid_ridge = [(x, int(258 + 16 * math.sin(2 * math.pi * (x + 140) / W) + 8 * math.sin(6 * math.pi * x / W))) for x in range(0, W + 6, 6)]
    mid_ridge += [(W, H), (0, H)]
    dm.polygon(mid_ridge, fill=(182, 112, 52, 255))
    # Đường highlight nắng trên đỉnh cồn cát
    for i in range(len(mid_ridge) - 3):
        dm.line([mid_ridge[i], mid_ridge[i + 1]], fill=(244, 186, 98, 220), width=2)
    # Cây cọ ốc đảo xa
    for px in (95, 365):
        py = int(258 + 16 * math.sin(2 * math.pi * (px + 140) / W))
        dm.line([(px, py), (px - 6, py - 34)], fill=(102, 62, 36, 255), width=4)
        for ang in (-2.6, -2.1, -1.3, -0.6, -0.2):
            lx = int(px - 6 + math.cos(ang) * 20)
            ly = int(py - 34 + math.sin(ang) * 12)
            dm.line([(px - 6, py - 34), (lx, ly)], fill=(72, 118, 56, 255), width=3)
    mid.save(out / "bg_mid.png")

    # tile.png (32x32 seamless)
    tile = Image.new("RGBA", (32, 32), (186, 128, 62, 255))
    dt = ImageDraw.Draw(tile)
    dt.rectangle((0, 0, 31, 4), fill=(242, 198, 112, 255))
    dt.rectangle((0, 5, 31, 7), fill=(214, 158, 82, 255))
    rng = random.Random(11)
    for _ in range(28):
        rx, ry = rng.randint(0, 31), rng.randint(8, 30)
        col = rng.choice([(158, 102, 46, 255), (218, 162, 86, 255), (140, 88, 38, 255)])
        dt.rectangle((rx, ry, min(31, rx + 2), min(31, ry + 1)), fill=col)
    tile.save(out / "tile.png")

    # ground_1: Xương rồng sa mạc nhiều nhánh (96x96)
    g1 = Image.new("RGBA", (96, 96), (0, 0, 0, 0))
    dg = ImageDraw.Draw(g1)
    dg.rounded_rectangle((36, 14, 60, 92), radius=10, fill=(46, 148, 72, 255))
    dg.rounded_rectangle((40, 18, 48, 88), radius=4, fill=(76, 186, 96, 255))
    dg.rounded_rectangle((16, 36, 38, 52), radius=7, fill=(46, 148, 72, 255))
    dg.rounded_rectangle((16, 24, 30, 50), radius=6, fill=(58, 168, 82, 255))
    dg.rounded_rectangle((58, 44, 80, 60), radius=7, fill=(46, 148, 72, 255))
    dg.rounded_rectangle((66, 28, 80, 58), radius=6, fill=(58, 168, 82, 255))
    # Hoa xương rồng vàng trên đỉnh
    dg.ellipse((42, 8, 54, 18), fill=(255, 220, 60, 255))
    dg.ellipse((45, 11, 51, 15), fill=(255, 110, 55, 255))
    _add_pixel_outline(g1, (22, 54, 28, 255)).save(out / "ground_1.png")

    # ground_2: Cột đá Obelisk / Nhân Sư cổ
    g2 = Image.new("RGBA", (96, 96), (0, 0, 0, 0))
    dg = ImageDraw.Draw(g2)
    dg.polygon([(48, 10), (30, 32), (66, 32)], fill=(238, 188, 98, 255))
    dg.polygon([(48, 10), (48, 32), (66, 32)], fill=(182, 128, 62, 255))
    dg.rectangle((30, 32, 66, 86), fill=(214, 162, 84, 255))
    dg.rectangle((48, 32, 66, 86), fill=(168, 118, 56, 255))
    dg.rectangle((22, 82, 74, 93), fill=(148, 98, 46, 255))
    # Hoa văn Ai Cập
    for hy in (42, 54, 66):
        dg.rectangle((36, hy, 44, hy + 6), fill=(68, 155, 195, 255))
        dg.rectangle((52, hy, 60, hy + 6), fill=(255, 205, 70, 255))
    _add_pixel_outline(g2, (62, 38, 18, 255)).save(out / "ground_2.png")

    # ground_3: Đá sa thạch + bụi gai khô
    g3 = Image.new("RGBA", (96, 96), (0, 0, 0, 0))
    dg = ImageDraw.Draw(g3)
    dg.polygon([(14, 92), (24, 48), (48, 36), (74, 52), (84, 92)], fill=(192, 124, 64, 255))
    dg.polygon([(24, 48), (48, 36), (52, 92), (14, 92)], fill=(224, 158, 86, 255))
    dg.ellipse((54, 62, 86, 92), fill=(154, 94, 46, 255))
    # Bụi xương rồng nhỏ cạnh đá
    dg.rounded_rectangle((62, 34, 76, 68), radius=6, fill=(52, 155, 78, 255))
    _add_pixel_outline(g3, (56, 32, 16, 255)).save(out / "ground_3.png")

    # special: Tumbleweed (Bụi cỏ lăn tròn 80x80)
    sp = Image.new("RGBA", (80, 80), (0, 0, 0, 0))
    ds = ImageDraw.Draw(sp)
    ds.ellipse((10, 10, 70, 70), fill=(156, 104, 48, 255))
    ds.ellipse((16, 16, 64, 64), fill=(188, 132, 64, 255))
    rng_t = random.Random(7)
    for i in range(14):
        ang = i * (2 * math.pi / 14)
        x1 = int(40 + math.cos(ang) * 14)
        y1 = int(40 + math.sin(ang) * 14)
        x2 = int(40 + math.cos(ang + 0.5) * 32)
        y2 = int(40 + math.sin(ang + 0.5) * 32)
        ds.line([(x1, y1), (x2, y2)], fill=rng_t.choice([(112, 72, 30, 255), (222, 170, 92, 255)]), width=3)
    ds.ellipse((24, 24, 56, 56), outline=(105, 65, 25, 255), width=3)
    _add_pixel_outline(sp, (62, 38, 14, 255)).save(out / "special.png")

    # aerial_1..6: Kền Kền Sa Mạc (68x68, opaque strictly y: 12..39)
    wing_offsets = (-10, -5, 1, 6, 1, -5)
    for idx, wy in enumerate(wing_offsets, start=1):
        im = Image.new("RGBA", (68, 68), (0, 0, 0, 0))
        da = ImageDraw.Draw(im)
        # Thân
        da.ellipse((20, 22, 50, 36), fill=(92, 58, 36, 255))
        da.ellipse((24, 24, 46, 33), fill=(128, 84, 52, 255))
        # Cổ trắng & đầu đỏ hướng sang trái
        da.ellipse((14, 22, 25, 32), fill=(235, 222, 198, 255))
        da.ellipse((10, 21, 20, 30), fill=(198, 68, 62, 255))
        da.polygon([(5, 26), (12, 23), (12, 29)], fill=(245, 195, 72, 255))
        da.point((14, 24), fill=(255, 255, 255, 255))
        # Cánh vỗ (giữ y trong [12..39])
        tip_y = max(12, min(38, 24 + wy))
        da.polygon([(26, 24), (44, 24), (40, tip_y), (22, tip_y)], fill=(72, 42, 26, 255))
        da.line([(24, tip_y), (40, tip_y)], fill=(224, 174, 98, 255), width=2)
        # Đuôi
        da.polygon([(48, 26), (59, 23), (57, 32)], fill=(78, 46, 28, 255))
        _add_pixel_outline(im, (28, 18, 14, 255)).save(out / f"aerial_{idx}.png")


def _gen_volcano_map() -> None:
    out = IMG_DIR / "maps" / "volcano"
    out.mkdir(parents=True, exist_ok=True)
    W, H = 576, 324

    # bg_far: Trời núi lửa đỏ thẫm + 2 ngọn núi lửa phun dung nham
    far = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    _draw_vertical_gradient(far, [
        (0.0, (24, 12, 28)),
        (0.45, (86, 24, 34)),
        (0.78, (176, 56, 32)),
        (1.0, (230, 108, 38)),
    ])
    # Khói núi lửa (alpha_composite trên nền đục 100%)
    smoke = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dsm = ImageDraw.Draw(smoke)
    for cx, cy, r in ((160, 72, 36), (195, 58, 28), (425, 86, 32), (455, 72, 24)):
        dsm.ellipse((cx - r, cy - r // 2, cx + r, cy + r // 2), fill=(58, 36, 44, 175))
    far = Image.alpha_composite(far, smoke)
    d = ImageDraw.Draw(far)
    # 2 ngọn núi lửa chính
    for cx, base_y, bw, bh in ((165, 258, 230, 152), (435, 262, 200, 126)):
        pts = [(cx - 20, base_y - bh), (cx + 20, base_y - bh), (cx + bw // 2, base_y), (cx - bw // 2, base_y)]
        _tile_draw_polygon(d, pts, W, fill=(44, 24, 32, 255))
        d.ellipse((cx - 22, base_y - bh - 6, cx + 22, base_y - bh + 8), fill=(255, 165, 45, 255))
        d.polygon([(cx - 10, base_y - bh), (cx + 8, base_y - bh), (cx + 26, base_y), (cx - 16, base_y)], fill=(255, 92, 28, 255))
        d.line([(cx, base_y - bh), (cx + 8, base_y)], fill=(255, 220, 95, 255), width=3)
    far.save(out / "bg_far.png")

    # bg_mid: Vách đá bazan + hồ dung nham gần
    mid = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dm = ImageDraw.Draw(mid)
    crags = [(x, int(252 - abs(math.sin(3 * math.pi * x / W)) * 34 + 10 * math.cos(8 * math.pi * x / W))) for x in range(0, W + 8, 8)]
    crags += [(W, H), (0, H)]
    dm.polygon(crags, fill=(32, 20, 26, 255))
    # Dải dung nham phát sáng ở chân vách
    dm.rectangle((0, 276, W, 288), fill=(245, 95, 28, 210))
    dm.rectangle((0, 280, W, 284), fill=(255, 210, 75, 235))
    mid.save(out / "bg_mid.png")

    # tile.png: Đá bazan khe dung nham liền mạch
    tile = Image.new("RGBA", (32, 32), (46, 32, 38, 255))
    dt = ImageDraw.Draw(tile)
    dt.rectangle((0, 0, 31, 4), fill=(84, 54, 58, 255))
    dt.line([(0, 14), (12, 16), (22, 12), (31, 14)], fill=(255, 102, 28, 255), width=2)
    dt.line([(4, 15), (14, 16), (24, 13)], fill=(255, 220, 90, 255), width=1)
    dt.rectangle((6, 22, 14, 26), fill=(32, 22, 28, 255))
    dt.rectangle((20, 20, 28, 25), fill=(62, 42, 48, 255))
    tile.save(out / "tile.png")

    # ground_1: Cột đá Obsidian nhọn + dung nham chân
    g1 = Image.new("RGBA", (96, 96), (0, 0, 0, 0))
    dg = ImageDraw.Draw(g1)
    dg.polygon([(48, 8), (24, 92), (72, 92)], fill=(48, 36, 56, 255))
    dg.polygon([(48, 8), (34, 92), (48, 92)], fill=(86, 66, 104, 255))
    dg.polygon([(22, 42), (10, 92), (34, 92)], fill=(62, 46, 74, 255))
    dg.polygon([(74, 48), (62, 92), (86, 92)], fill=(42, 30, 50, 255))
    dg.line([(42, 36), (48, 60), (40, 84)], fill=(255, 130, 40, 255), width=3)
    dg.ellipse((24, 82, 72, 94), fill=(255, 95, 25, 255))
    _add_pixel_outline(g1, (22, 12, 26, 255)).save(out / "ground_1.png")

    # ground_2: Mạch phun nham thạch (Lava Geyser)
    g2 = Image.new("RGBA", (96, 96), (0, 0, 0, 0))
    dg = ImageDraw.Draw(g2)
    dg.polygon([(18, 92), (32, 56), (64, 56), (78, 92)], fill=(58, 38, 42, 255))
    dg.ellipse((28, 12, 68, 62), fill=(255, 86, 24, 255))
    dg.ellipse((36, 18, 60, 58), fill=(255, 195, 55, 255))
    dg.ellipse((42, 26, 54, 52), fill=(255, 248, 180, 255))
    dg.ellipse((22, 24, 34, 36), fill=(255, 120, 30, 255))
    dg.ellipse((64, 20, 74, 30), fill=(255, 160, 40, 255))
    _add_pixel_outline(g2, (36, 14, 12, 255)).save(out / "ground_2.png")

    # ground_3: Xương khủng long hóa thạch cháy xém
    g3 = Image.new("RGBA", (96, 96), (0, 0, 0, 0))
    dg = ImageDraw.Draw(g3)
    dg.rectangle((16, 78, 80, 92), fill=(68, 44, 42, 255))
    for rx, rh in ((24, 44), (40, 26), (56, 32), (70, 48)):
        dg.arc((rx - 8, rh, rx + 18, 92), 180, 340, fill=(230, 212, 188, 255), width=6)
    _add_pixel_outline(g3, (34, 20, 22, 255)).save(out / "ground_3.png")

    # special: Lava Wisp (Hồn lửa bay, 68x68, strictly y: 12..38)
    sp = Image.new("RGBA", (68, 68), (0, 0, 0, 0))
    ds = ImageDraw.Draw(sp)
    ds.ellipse((16, 14, 44, 37), fill=(255, 82, 22, 255))
    ds.polygon([(36, 16), (58, 22), (48, 28), (56, 33), (36, 35)], fill=(255, 130, 35, 235))
    ds.ellipse((20, 17, 39, 34), fill=(255, 195, 58, 255))
    ds.ellipse((24, 20, 34, 30), fill=(255, 250, 205, 255))
    ds.rectangle((21, 22, 25, 26), fill=(42, 14, 14, 255))
    ds.rectangle((29, 22, 33, 26), fill=(42, 14, 14, 255))
    _add_pixel_outline(sp, (56, 16, 12, 255)).save(out / "special.png")

    # aerial_1..6: Dơi Dung Nham (68x68, strictly y: 12..39)
    wing_offsets = (-10, -4, 2, 7, 2, -4)
    for idx, wy in enumerate(wing_offsets, start=1):
        im = Image.new("RGBA", (68, 68), (0, 0, 0, 0))
        da = ImageDraw.Draw(im)
        # Cánh dơi có màng cam rực
        tip_y = max(12, min(38, 23 + wy))
        da.polygon([(24, 25), (46, 25), (54, tip_y), (34, max(12, tip_y - 2))], fill=(255, 108, 32, 255))
        da.polygon([(24, 25), (46, 25), (54, tip_y)], outline=(44, 24, 34, 255))
        # Đầu + tai dơi
        da.ellipse((14, 20, 34, 36), fill=(48, 28, 38, 255))
        da.polygon([(16, 22), (19, 13), (24, 21)], fill=(48, 28, 38, 255))
        da.polygon([(25, 21), (30, 13), (32, 22)], fill=(48, 28, 38, 255))
        # Mắt phát sáng vàng
        da.rectangle((17, 25, 21, 28), fill=(255, 235, 80, 255))
        da.rectangle((24, 25, 28, 28), fill=(255, 235, 80, 255))
        _add_pixel_outline(im, (24, 10, 18, 255)).save(out / f"aerial_{idx}.png")


def _gen_glacier_map() -> None:
    out = IMG_DIR / "maps" / "glacier"
    out.mkdir(parents=True, exist_ok=True)
    W, H = 576, 324

    # bg_far: Trời đêm Bắc Cực Quang + Núi tuyết
    far = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    _draw_vertical_gradient(far, [
        (0.0, (12, 22, 54)),
        (0.45, (24, 58, 104)),
        (0.80, (78, 148, 198)),
        (1.0, (162, 212, 238)),
    ])
    d = ImageDraw.Draw(far)
    # Sao lấp lánh
    rng = random.Random(42)
    for _ in range(42):
        sx, sy = rng.randint(0, W - 1), rng.randint(6, 130)
        d.rectangle((sx, sy, sx + 1, sy + 1), fill=(240, 248, 255, 220))
    # Dải Cực Quang (Aurora Borealis) uốn lượn trong suốt có alpha_composite
    aurora = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    da = ImageDraw.Draw(aurora)
    for x in range(0, W, 3):
        ay = int(78 + 22 * math.sin(2 * math.pi * x / W) + 10 * math.cos(4 * math.pi * x / W))
        da.line([(x, ay - 36), (x, ay - 16)], fill=(155, 95, 245, 70), width=3)
        da.line([(x, ay - 24), (x, ay + 6)], fill=(75, 220, 255, 110), width=3)
        da.line([(x, ay - 10), (x, ay + 20)], fill=(65, 240, 175, 120), width=3)
    far = Image.alpha_composite(far, aurora)
    d = ImageDraw.Draw(far)
    # Dãy núi băng tuyết xa
    peaks = [(90, 252, 220, 128), (288, 255, 260, 152), (486, 252, 220, 124)]
    for cx, by, bw, bh in peaks:
        _tile_draw_polygon(d, [(cx, by - bh), (cx - bw // 2, by), (cx + bw // 2, by)], W, fill=(104, 162, 210, 255))
        _tile_draw_polygon(d, [(cx, by - bh), (cx - bw // 2, by), (cx, by)], W, fill=(175, 218, 245, 255))
        # Chỏm tuyết trắng
        _tile_draw_polygon(d, [(cx, by - bh), (cx - bw // 6, by - bh + 44), (cx + bw // 6, by - bh + 44)], W, fill=(238, 248, 255, 255))
    far.save(out / "bg_far.png")

    # bg_mid: Tảng băng trôi & thông tuyết
    mid = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dm = ImageDraw.Draw(mid)
    ridge = [(x, int(258 + 14 * math.cos(2 * math.pi * x / W) + 6 * math.sin(6 * math.pi * x / W))) for x in range(0, W + 8, 8)]
    ridge += [(W, H), (0, H)]
    dm.polygon(ridge, fill=(142, 198, 232, 255))
    for i in range(len(ridge) - 3):
        dm.line([ridge[i], ridge[i + 1]], fill=(242, 250, 255, 255), width=3)
    for tx in (130, 410):
        ty = int(258 + 14 * math.cos(2 * math.pi * tx / W))
        dm.polygon([(tx, ty - 42), (tx - 14, ty), (tx + 14, ty)], fill=(72, 122, 162, 255))
        dm.polygon([(tx, ty - 42), (tx - 9, ty - 18), (tx + 9, ty - 18)], fill=(235, 248, 255, 255))
    mid.save(out / "bg_mid.png")

    # tile.png: Đường băng tuyết liền mạch
    tile = Image.new("RGBA", (32, 32), (108, 174, 218, 255))
    dt = ImageDraw.Draw(tile)
    dt.rectangle((0, 0, 31, 6), fill=(236, 248, 255, 255))
    dt.rectangle((0, 7, 31, 9), fill=(175, 224, 248, 255))
    dt.line([(4, 14), (12, 26)], fill=(195, 238, 255, 255), width=2)
    dt.line([(20, 12), (26, 22)], fill=(195, 238, 255, 255), width=2)
    dt.line([(12, 18), (18, 28)], fill=(78, 138, 186, 255), width=2)
    tile.save(out / "tile.png")

    # ground_1: Cột băng nhọn
    g1 = Image.new("RGBA", (96, 96), (0, 0, 0, 0))
    dg = ImageDraw.Draw(g1)
    dg.polygon([(48, 8), (24, 92), (72, 92)], fill=(102, 198, 242, 255))
    dg.polygon([(48, 8), (28, 92), (48, 92)], fill=(196, 240, 255, 255))
    dg.polygon([(24, 38), (10, 92), (36, 92)], fill=(142, 220, 250, 255))
    dg.polygon([(74, 42), (60, 92), (86, 92)], fill=(86, 178, 228, 255))
    _add_pixel_outline(g1, (28, 62, 102, 255)).save(out / "ground_1.png")

    # ground_2: Khối băng cổ đại có ngọc bên trong
    g2 = Image.new("RGBA", (96, 96), (0, 0, 0, 0))
    dg = ImageDraw.Draw(g2)
    dg.rounded_rectangle((18, 22, 78, 92), radius=8, fill=(116, 206, 245, 235))
    dg.polygon([(22, 26), (52, 26), (22, 66)], fill=(215, 246, 255, 220))
    # Ngọc cổ đông cứng bên trong
    dg.polygon([(48, 40), (36, 56), (48, 72), (60, 56)], fill=(65, 235, 195, 255))
    dg.line([(24, 78), (72, 42)], fill=(235, 250, 255, 210), width=2)
    _add_pixel_outline(g2, (32, 72, 118, 255)).save(out / "ground_2.png")

    # ground_3: Người tuyết gác đường
    g3 = Image.new("RGBA", (96, 96), (0, 0, 0, 0))
    dg = ImageDraw.Draw(g3)
    dg.ellipse((22, 50, 74, 93), fill=(232, 244, 255, 255))
    dg.ellipse((30, 24, 66, 58), fill=(242, 250, 255, 255))
    # Khăn choàng đỏ + mũ đen + mũi cà rốt
    dg.rectangle((30, 52, 66, 59), fill=(225, 58, 68, 255))
    dg.rectangle((34, 10, 62, 25), fill=(36, 42, 62, 255))
    dg.rectangle((26, 22, 70, 27), fill=(36, 42, 62, 255))
    dg.polygon([(46, 38), (30, 42), (46, 45)], fill=(255, 130, 35, 255))
    dg.rectangle((38, 32, 42, 36), fill=(25, 28, 42, 255))
    dg.rectangle((50, 32, 54, 36), fill=(25, 28, 42, 255))
    _add_pixel_outline(g3, (46, 78, 118, 255)).save(out / "ground_3.png")

    # special: Tinh thể băng cao mảnh (Crystal Pillar 80x96)
    sp = Image.new("RGBA", (80, 96), (0, 0, 0, 0))
    ds = ImageDraw.Draw(sp)
    ds.polygon([(40, 4), (24, 32), (28, 92), (52, 92), (56, 32)], fill=(90, 215, 255, 255))
    ds.polygon([(40, 4), (24, 32), (38, 92), (40, 4)], fill=(215, 250, 255, 255))
    ds.polygon([(24, 58), (14, 72), (24, 92)], fill=(140, 232, 255, 255))
    ds.polygon([(56, 58), (66, 72), (56, 92)], fill=(72, 185, 238, 255))
    _add_pixel_outline(sp, (24, 66, 112, 255)).save(out / "special.png")

    # aerial_1..6: Cú Tuyết Băng (68x68, strictly y: 12..39)
    wing_offsets = (-9, -4, 1, 6, 1, -4)
    for idx, wy in enumerate(wing_offsets, start=1):
        im = Image.new("RGBA", (68, 68), (0, 0, 0, 0))
        da = ImageDraw.Draw(im)
        tip_y = max(12, min(38, 23 + wy))
        # Cánh trắng-lam
        da.polygon([(24, 24), (48, 24), (54, tip_y), (30, tip_y)], fill=(215, 242, 255, 255))
        da.line([(30, tip_y), (54, tip_y)], fill=(108, 198, 242, 255), width=2)
        # Thân & đầu cú
        da.ellipse((14, 20, 44, 36), fill=(242, 250, 255, 255))
        da.ellipse((12, 18, 28, 32), fill=(245, 252, 255, 255))
        # Mắt vàng băng + mỏ
        da.rectangle((15, 22, 19, 26), fill=(65, 220, 255, 255))
        da.polygon([(9, 26), (14, 24), (14, 28)], fill=(255, 190, 60, 255))
        _add_pixel_outline(im, (34, 62, 104, 255)).save(out / f"aerial_{idx}.png")


def _gen_cyber_map() -> None:
    out = IMG_DIR / "maps" / "cyber"
    out.mkdir(parents=True, exist_ok=True)
    W, H = 576, 324

    # bg_far: Thành phố đêm Cyberpunk + Mặt trời Synthwave + Tòa nhà chọc trời
    far = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    _draw_vertical_gradient(far, [
        (0.0, (10, 8, 32)),
        (0.45, (32, 16, 74)),
        (0.78, (88, 26, 118)),
        (1.0, (145, 38, 128)),
    ])
    d = ImageDraw.Draw(far)
    # Mặt trời synthwave có sọc ngang
    sun_cx, sun_cy, sun_r = 390, 125, 58
    d.ellipse((sun_cx - sun_r, sun_cy - sun_r, sun_cx + sun_r, sun_cy + sun_r), fill=(255, 92, 168, 220))
    for sy in range(sun_cy - 10, sun_cy + sun_r, 9):
        d.rectangle((sun_cx - sun_r, sy, sun_cx + sun_r, sy + 3), fill=(52, 18, 92, 255))
    # Đường chân trời cao ốc xa (seamless)
    rng = random.Random(2099)
    bx = 0
    while bx < W:
        bw = rng.randint(24, 52)
        bh = rng.randint(75, 175)
        if bx + bw > W:
            bw = W - bx
        top = 265 - bh
        d.rectangle((bx, top, bx + bw - 2, 270), fill=(18, 16, 46, 255))
        neon_c = rng.choice([(70, 245, 255, 200), (255, 78, 205, 200), (155, 115, 255, 190)])
        d.line([(bx, top), (bx + bw - 2, top)], fill=neon_c, width=2)
        for wy in range(top + 8, 255, 10):
            for wx in range(bx + 4, bx + bw - 6, 8):
                if rng.random() < 0.45:
                    d.rectangle((wx, wy, wx + 3, wy + 5), fill=neon_c)
        bx += bw
    far.save(out / "bg_far.png")

    # bg_mid: Tòa nhà gần + biển hiệu neon + cầu vượt
    mid = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    dm = ImageDraw.Draw(mid)
    for bx, bw, bh, nc in (
        (24, 62, 118, (65, 245, 255, 235)),
        (160, 74, 134, (255, 75, 200, 235)),
        (330, 58, 108, (125, 255, 185, 235)),
        (468, 72, 128, (255, 185, 65, 235)),
    ):
        top = 278 - bh
        dm.rectangle((bx, top, bx + bw, H), fill=(16, 14, 38, 255))
        dm.rectangle((bx, top, bx + bw, H), outline=nc, width=2)
        dm.rectangle((bx + 8, top + 14, bx + bw - 8, top + 28), fill=nc)
    # Cầu vượt neon
    dm.rectangle((0, 266, W, 274), fill=(28, 24, 62, 255))
    dm.line([(0, 266), (W, 266)], fill=(75, 245, 255, 240), width=2)
    mid.save(out / "bg_mid.png")

    # tile.png: Cao tốc lưới Neon (32x32 seamless)
    tile = Image.new("RGBA", (32, 32), (20, 18, 46, 255))
    dt = ImageDraw.Draw(tile)
    dt.rectangle((0, 0, 31, 3), fill=(85, 245, 255, 255))
    dt.rectangle((0, 4, 31, 6), fill=(48, 86, 145, 255))
    dt.line([(0, 16), (31, 16)], fill=(210, 62, 185, 220), width=1)
    dt.line([(0, 25), (31, 25)], fill=(125, 45, 165, 190), width=1)
    dt.line([(8, 7), (2, 31)], fill=(70, 215, 245, 150), width=1)
    dt.line([(24, 7), (18, 31)], fill=(70, 215, 245, 150), width=1)
    tile.save(out / "tile.png")

    # ground_1: Trụ cản năng lượng Neon Barrier
    g1 = Image.new("RGBA", (96, 96), (0, 0, 0, 0))
    dg = ImageDraw.Draw(g1)
    dg.rectangle((14, 74, 82, 92), fill=(48, 56, 86, 255))
    dg.rectangle((22, 18, 34, 78), fill=(72, 84, 122, 255))
    dg.rectangle((62, 18, 74, 78), fill=(72, 84, 122, 255))
    # Thanh năng lượng phát sáng
    for y in (26, 42, 58):
        dg.rectangle((32, y, 64, y + 8), fill=(255, 68, 195, 255))
        dg.rectangle((34, y + 2, 62, y + 6), fill=(255, 210, 245, 255))
    dg.rectangle((20, 12, 36, 20), fill=(75, 245, 255, 255))
    dg.rectangle((60, 12, 76, 20), fill=(75, 245, 255, 255))
    _add_pixel_outline(g1, (16, 14, 34, 255)).save(out / "ground_1.png")

    # ground_2: Tháp Ăng-ten Plasma
    g2 = Image.new("RGBA", (96, 96), (0, 0, 0, 0))
    dg = ImageDraw.Draw(g2)
    dg.polygon([(48, 14), (30, 92), (66, 92)], fill=(44, 52, 84, 255))
    dg.line([(36, 70), (60, 70)], fill=(75, 245, 255, 255), width=4)
    dg.line([(40, 50), (56, 50)], fill=(75, 245, 255, 255), width=4)
    dg.ellipse((38, 6, 58, 26), fill=(255, 72, 200, 255))
    dg.ellipse((43, 11, 53, 21), fill=(255, 235, 255, 255))
    _add_pixel_outline(g2, (16, 14, 34, 255)).save(out / "ground_2.png")

    # ground_3: Hộp Holo-Crate
    g3 = Image.new("RGBA", (96, 96), (0, 0, 0, 0))
    dg = ImageDraw.Draw(g3)
    dg.rounded_rectangle((16, 30, 80, 92), radius=8, fill=(36, 42, 78, 255))
    dg.rounded_rectangle((22, 36, 74, 86), radius=6, outline=(75, 245, 255, 255), width=4)
    dg.line([(26, 40), (70, 82)], fill=(255, 78, 205, 255), width=4)
    dg.line([(70, 40), (26, 82)], fill=(255, 78, 205, 255), width=4)
    _add_pixel_outline(g3, (14, 12, 32, 255)).save(out / "ground_3.png")

    # special: Pulse Laser Gate (80x96)
    sp = Image.new("RGBA", (80, 96), (0, 0, 0, 0))
    ds = ImageDraw.Draw(sp)
    ds.rectangle((14, 12, 28, 92), fill=(64, 76, 116, 255))
    ds.rectangle((52, 12, 66, 92), fill=(64, 76, 116, 255))
    for y in (20, 38, 56, 74):
        ds.rectangle((26, y, 54, y + 7), fill=(65, 245, 255, 255))
        ds.rectangle((28, y + 2, 52, y + 5), fill=(235, 255, 255, 255))
    _add_pixel_outline(sp, (16, 14, 34, 255)).save(out / "special.png")

    # aerial_1..6: Cyber Patrol Drone (68x68, strictly y: 12..39)
    for idx in range(1, 7):
        im = Image.new("RGBA", (68, 68), (0, 0, 0, 0))
        da = ImageDraw.Draw(im)
        rotor_w = 14 if idx % 2 == 0 else 8
        # Cánh quạt năng lượng phía trên (y=13..16)
        da.rectangle((22 - rotor_w // 2, 13, 22 + rotor_w // 2, 16), fill=(85, 245, 255, 255))
        da.rectangle((46 - rotor_w // 2, 13, 46 + rotor_w // 2, 16), fill=(85, 245, 255, 255))
        da.line([(22, 16), (22, 22)], fill=(120, 140, 185, 255), width=2)
        da.line([(46, 16), (46, 22)], fill=(120, 140, 185, 255), width=2)
        # Thân Drone kim loại
        da.rounded_rectangle((14, 20, 54, 36), radius=8, fill=(52, 64, 98, 255))
        da.rounded_rectangle((18, 23, 50, 33), radius=5, fill=(84, 102, 148, 255))
        # Mắt quét laser đỏ/hồng nhấp nháy
        eye_col = (255, 60, 110, 255) if idx % 2 == 0 else (255, 160, 210, 255)
        da.ellipse((18, 24, 28, 32), fill=eye_col)
        da.rectangle((34, 26, 46, 30), fill=(75, 245, 255, 255))
        _add_pixel_outline(im, (14, 14, 30, 255)).save(out / f"aerial_{idx}.png")


def generate_maps() -> None:
    _gen_desert_map()
    _gen_volcano_map()
    _gen_glacier_map()
    _gen_cyber_map()
    print("[OK] Generated 4 themed maps: desert, volcano, glacier, cyber")


# ==================== 2. 5 UNIQUE SKINS (32x32 PIXEL ART) ====================

def _make_sheet(frames: list[Image.Image], out_path: Path) -> None:
    fw, fh = frames[0].size
    sheet = Image.new("RGBA", (fw * len(frames), fh), (0, 0, 0, 0))
    for i, f in enumerate(frames):
        sheet.paste(f, (i * fw, 0))
    out_path.parent.mkdir(parents=True, exist_ok=True)
    sheet.save(out_path)


def _draw_ninja_cat_frame(anim: str, idx: int) -> Image.Image:
    """Mèo Ninja Bóng Đêm (32x32): tai nhọn, mắt vàng, khăn choàng đỏ bay phấp phới."""
    im = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    dark = (34, 36, 52, 255)
    mid = (54, 58, 82, 255)
    scarf = (225, 48, 68, 255)
    scarf_hi = (255, 98, 112, 255)
    eye = (255, 222, 72, 255)

    if anim == "bow":
        # Cúi sát đất kiểu ninja lướt (y: 12..27)
        bob = 1 if idx % 2 == 0 else 0
        # Khăn choàng bay ngang phía sau
        tail_y = 16 + (idx % 3 - 1)
        d.rectangle((2, tail_y, 11, tail_y + 3), fill=scarf)
        d.rectangle((4, tail_y, 10, tail_y + 1), fill=scarf_hi)
        # Thân nằm thấp
        d.rounded_rectangle((9, 17 + bob, 24, 26), radius=3, fill=dark)
        d.rectangle((12, 18 + bob, 22, 21 + bob), fill=mid)
        # Đầu nhô về trước + tai
        d.rounded_rectangle((17, 13 + bob, 28, 23 + bob), radius=3, fill=dark)
        d.polygon([(18, 13 + bob), (20, 9 + bob), (22, 13 + bob)], fill=dark)
        d.polygon([(23, 13 + bob), (26, 9 + bob), (27, 13 + bob)], fill=dark)
        # Băng đô đỏ & mắt sắc
        d.rectangle((17, 15 + bob, 28, 17 + bob), fill=scarf)
        d.rectangle((22, 18 + bob, 26, 20 + bob), fill=eye)
        # Chân chạy thấp
        lx = 11 + (idx % 2) * 3
        d.rectangle((lx, 25, lx + 3, 27), fill=dark)
        d.rectangle((lx + 8, 25, lx + 11, 27), fill=dark)
        return _add_pixel_outline(im, (14, 14, 22, 255))

    bob = 0
    if anim == "idle":
        bob = 1 if idx == 1 else 0
    elif anim == "move":
        bob = -1 if idx in (1, 4) else 0
    elif anim == "jump":
        bob = -2

    # Khăn choàng đỏ bay sau lưng
    wave = (idx % 3) - 1
    d.polygon([(11, 16 + bob), (3, 14 + bob + wave), (2, 19 + bob + wave), (11, 19 + bob)], fill=scarf)
    d.line([(4, 15 + bob + wave), (10, 16 + bob)], fill=scarf_hi, width=1)
    # Đuôi mèo vểnh
    d.line([(9, 22 + bob), (5, 19 + bob - wave)], fill=dark, width=2)
    # Thân
    d.rounded_rectangle((11, 15 + bob, 22, 24 + bob), radius=3, fill=dark)
    d.rectangle((14, 17 + bob, 20, 22 + bob), fill=mid)
    # Khăn cổ
    d.rectangle((10, 15 + bob, 23, 18 + bob), fill=scarf)
    # Đầu + tai mèo nhọn
    d.rounded_rectangle((11, 6 + bob, 24, 16 + bob), radius=3, fill=dark)
    d.polygon([(12, 7 + bob), (13, 3 + bob), (16, 7 + bob)], fill=dark)
    d.polygon([(19, 7 + bob), (22, 3 + bob), (23, 7 + bob)], fill=dark)
    # Băng đô đỏ & mắt vàng sắc nét
    d.rectangle((11, 8 + bob, 24, 10 + bob), fill=scarf)
    d.rectangle((18, 11 + bob, 22, 13 + bob), fill=eye)
    d.point((21, 12 + bob), fill=(255, 255, 255, 255))
    # Chân
    if anim == "jump":
        d.rectangle((11, 23 + bob, 14, 26 + bob), fill=dark)
        d.rectangle((19, 22 + bob, 22, 25 + bob), fill=dark)
    elif anim == "move":
        stride = (-3, -1, 2, 3, 1, -2)[idx % 6]
        d.rectangle((12 + stride, 24, 15 + stride, 27), fill=dark)
        d.rectangle((18 - stride, 24, 21 - stride, 27), fill=dark)
    else:
        d.rectangle((12, 24, 15, 27), fill=dark)
        d.rectangle((18, 24, 21, 27), fill=dark)
    return _add_pixel_outline(im, (14, 14, 22, 255))


def _draw_cyber_bot_frame(anim: str, idx: int) -> Image.Image:
    """Robot Mecha X-99 (32x32): giáp titan, kính visor neon cyan, phản lực chân khi nhảy."""
    im = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    metal = (152, 172, 206, 255)
    metal_hi = (212, 228, 248, 255)
    dark = (52, 64, 96, 255)
    cyan = (65, 245, 255, 255)
    flame = (255, 145, 45, 255)

    if anim == "bow":
        # Chế độ trượt hover-pod gọn thấp (y: 12..27)
        d.rounded_rectangle((7, 14, 26, 24), radius=4, fill=metal)
        d.rectangle((9, 15, 24, 18), fill=metal_hi)
        # Visor neon dài
        d.rectangle((18, 17, 26, 20), fill=cyan)
        # Tia phản lực phía sau
        fl = 4 + (idx % 2) * 3
        d.polygon([(7, 17), (7 - fl, 19), (7, 22)], fill=cyan)
        d.rectangle((10, 24, 24, 27), fill=dark)
        d.line([(10, 27), (24, 27)], fill=cyan, width=1)
        return _add_pixel_outline(im, (18, 22, 42, 255))

    bob = -1 if (anim == "move" and idx in (1, 4)) else (1 if anim == "idle" and idx == 1 else 0)
    if anim == "jump":
        bob = -2

    # Ăng-ten + LED cyan
    d.line([(16, 3 + bob), (16, 6 + bob)], fill=dark, width=2)
    d.rectangle((15, 2 + bob, 17, 4 + bob), fill=cyan)
    # Ba lô phản lực sau lưng
    d.rectangle((7, 14 + bob, 11, 22 + bob), fill=dark)
    if anim == "jump":
        fl = 4 + (idx % 2) * 2
        d.polygon([(7, 22 + bob), (9, 22 + bob + fl), (11, 22 + bob)], fill=flame)
        d.polygon([(8, 22 + bob), (9, 22 + bob + fl - 1), (10, 22 + bob)], fill=cyan)
    # Đầu giáp robot vuông bo góc + Visor phát sáng
    d.rounded_rectangle((11, 6 + bob, 24, 15 + bob), radius=2, fill=metal)
    d.rectangle((12, 7 + bob, 23, 9 + bob), fill=metal_hi)
    d.rectangle((16, 9 + bob, 24, 12 + bob), fill=cyan)
    # Thân giáp ngực + lõi năng lượng
    d.rounded_rectangle((11, 15 + bob, 23, 23 + bob), radius=2, fill=dark)
    d.rectangle((13, 16 + bob, 21, 21 + bob), fill=metal)
    d.rectangle((16, 17 + bob, 19, 20 + bob), fill=cyan)
    # Chân máy
    if anim == "move":
        stride = (-3, -1, 2, 3, 1, -2)[idx % 6]
        d.rectangle((12 + stride, 23, 15 + stride, 27), fill=dark)
        d.rectangle((18 - stride, 23, 21 - stride, 27), fill=dark)
    else:
        d.rectangle((12, 23 + bob, 15, 27 + bob), fill=dark)
        d.rectangle((18, 23 + bob, 21, 27 + bob), fill=dark)
    return _add_pixel_outline(im, (18, 22, 42, 255))


def _draw_astro_capy_frame(anim: str, idx: int) -> Image.Image:
    """Capybara Phi Hành Gia (32x32): mũ kính trong suốt, đồ du hành trắng-cam, bình oxy."""
    im = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    suit = (238, 242, 250, 255)
    orange = (245, 132, 48, 255)
    fur = (176, 126, 78, 255)
    fur_dk = (128, 86, 48, 255)
    glass = (165, 232, 255, 195)

    if anim == "bow":
        # Cuộn tròn lơ lửng không trọng lực (y: 11..27)
        d.rectangle((5, 16, 10, 23), fill=orange)  # Bình oxy
        d.rounded_rectangle((9, 15, 21, 25), radius=4, fill=suit)
        d.rectangle((11, 19, 19, 21), fill=orange)
        # Mũ kính phi hành gia + mặt capybara tròn đáng yêu
        d.ellipse((15, 11, 29, 25), fill=glass, outline=(240, 248, 255, 255), width=2)
        d.rounded_rectangle((17, 14, 27, 22), radius=3, fill=fur)
        d.rectangle((23, 16, 26, 18), fill=fur_dk)  # Mũi capy
        d.rectangle((20, 16, 22, 17), fill=(25, 20, 18, 255))  # Mắt chill
        d.rectangle((11, 24, 15, 27), fill=orange)
        d.rectangle((18, 24, 22, 27), fill=orange)
        return _add_pixel_outline(im, (34, 38, 56, 255))

    bob = -1 if (anim == "move" and idx in (1, 4)) else (1 if anim == "idle" and idx == 1 else 0)
    if anim == "jump":
        bob = -2

    # Bình oxy sau lưng
    d.rounded_rectangle((6, 14 + bob, 11, 22 + bob), radius=2, fill=orange)
    # Thân đồ phi hành gia trắng-cam
    d.rounded_rectangle((10, 15 + bob, 23, 24 + bob), radius=3, fill=suit)
    d.rectangle((10, 19 + bob, 23, 21 + bob), fill=orange)
    # Mũ kính tròn trong suốt bao đầu Capybara
    d.ellipse((9, 4 + bob, 26, 18 + bob), fill=glass, outline=(245, 250, 255, 255), width=2)
    # Mặt Capybara bên trong mũ
    d.rounded_rectangle((12, 7 + bob, 24, 16 + bob), radius=3, fill=fur)
    d.rectangle((13, 6 + bob, 15, 8 + bob), fill=fur_dk)  # Tai nhỏ
    d.rectangle((21, 10 + bob, 24, 13 + bob), fill=fur_dk)  # Mũi vuông đặc trưng
    d.rectangle((18, 10 + bob, 20, 11 + bob), fill=(22, 18, 16, 255))  # Mắt chill
    # Ánh phản chiếu mũ kính
    d.line([(12, 7 + bob), (15, 6 + bob)], fill=(255, 255, 255, 240), width=1)
    # Ủng cam
    if anim == "move":
        stride = (-2, -1, 1, 2, 1, -1)[idx % 6]
        d.rectangle((11 + stride, 24, 15 + stride, 27), fill=orange)
        d.rectangle((18 - stride, 24, 22 - stride, 27), fill=orange)
    else:
        d.rectangle((11, 24 + bob, 15, 27 + bob), fill=orange)
        d.rectangle((18, 24 + bob, 22, 27 + bob), fill=orange)
    return _add_pixel_outline(im, (34, 38, 56, 255))


def _draw_ghost_knight_frame(anim: str, idx: int) -> Image.Image:
    """Hiệp Sĩ Bóng Ma (32x32): mũ giáp sừng, mắt tím phát sáng, áo choàng ma bồng bềnh."""
    im = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    cloak = (74, 48, 132, 240)
    cloak_hi = (118, 82, 188, 245)
    helm = (68, 76, 106, 255)
    helm_hi = (132, 146, 184, 255)
    glow = (210, 125, 255, 255)
    wisp = (110, 235, 225, 220)

    if anim == "bow":
        # Biến thành bóng ma lướt sát mặt đất (y: 12..26)
        wave = idx % 2
        d.polygon([(3, 19 + wave), (14, 14), (27, 16), (26, 25), (8, 25)], fill=cloak)
        d.rounded_rectangle((16, 13, 27, 23), radius=3, fill=helm)
        d.polygon([(17, 13), (15, 10), (20, 13)], fill=helm_hi)
        d.rectangle((21, 17, 25, 19), fill=glow)
        d.line([(4, 22 + wave), (12, 22)], fill=wisp, width=2)
        return _add_pixel_outline(im, (22, 14, 42, 255))

    hover = (-1, 0, 1, 0, -1, 1)[idx % 6]
    if anim == "jump":
        hover = -2

    # Áo choàng ma rách bay phía sau + gấu áo gợn sóng
    d.polygon([
        (10, 14 + hover), (23, 14 + hover),
        (24, 25 + hover), (20, 23 + hover), (16, 26 + hover), (12, 23 + hover), (7, 25 + hover),
    ], fill=cloak)
    d.rectangle((13, 16 + hover, 21, 21 + hover), fill=cloak_hi)
    # Tàn linh hồn xanh ngọc bay dưới gấu áo
    d.rectangle((9, 25 + hover, 11, 27 + hover), fill=wisp)
    d.rectangle((17, 25 + hover, 19, 27 + hover), fill=wisp)
    # Mũ hiệp sĩ có sừng nhỏ
    d.rounded_rectangle((11, 6 + hover, 24, 16 + hover), radius=3, fill=helm)
    d.rectangle((12, 7 + hover, 22, 9 + hover), fill=helm_hi)
    d.polygon([(12, 7 + hover), (9, 3 + hover), (15, 6 + hover)], fill=helm_hi)
    d.polygon([(22, 7 + hover), (25, 3 + hover), (20, 6 + hover)], fill=helm_hi)
    # Khe mũ tối & đôi mắt tím phát sáng
    d.rectangle((15, 10 + hover, 24, 14 + hover), fill=(20, 14, 34, 255))
    d.rectangle((17, 11 + hover, 19, 13 + hover), fill=glow)
    d.rectangle((21, 11 + hover, 23, 13 + hover), fill=glow)
    return _add_pixel_outline(im, (22, 14, 42, 255))


def _draw_slime_king_frame(anim: str, idx: int) -> Image.Image:
    """Vua Slime Pha Lê (32x32): khối thạch xanh ngọc đàn hồi đội Vương Miện Vàng + ngọc đỏ."""
    im = Image.new("RGBA", (32, 32), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    body = (52, 215, 158, 232)
    body_hi = (145, 252, 215, 245)
    body_dk = (28, 156, 118, 240)
    gold = (255, 208, 52, 255)
    gold_hi = (255, 244, 152, 255)
    ruby = (240, 56, 86, 255)

    if anim == "bow":
        # Ép dẹt như bánh mochi siêu cute, vương miện đặt gọn phía trên (y: 12..27)
        d.ellipse((5, 17, 27, 27), fill=body)
        d.ellipse((8, 18, 22, 23), fill=body_hi)
        d.rectangle((10, 24, 24, 27), fill=body_dk)
        # Mắt dễ thương
        d.rectangle((17, 21, 19, 23), fill=(18, 32, 38, 255))
        d.rectangle((22, 21, 24, 23), fill=(18, 32, 38, 255))
        # Vương miện vàng
        d.polygon([(11, 17), (11, 12), (14, 15), (16, 11), (18, 15), (21, 12), (21, 17)], fill=gold)
        d.point((16, 15), fill=ruby)
        return _add_pixel_outline(im, (16, 56, 48, 255))

    # Nhún nhảy đàn hồi theo frame
    if anim == "jump":
        squish_x, squish_y = -2, 3
        top_y = 8
    elif anim == "move":
        squish_x = (2, 0, -2, -1, 1, 2)[idx % 6]
        squish_y = -squish_x
        top_y = 11 - squish_y
    else:
        squish_x = 1 if idx == 1 else 0
        squish_y = -squish_x
        top_y = 11 - squish_y

    left = max(4, 7 - squish_x)
    right = min(28, 25 + squish_x)
    bottom = 27
    # Thân Slime pha lê
    d.rounded_rectangle((left, top_y, right, bottom), radius=6, fill=body)
    d.rectangle((left + 2, bottom - 4, right - 2, bottom), fill=body_dk)
    # Highlight bóng pha lê
    d.ellipse((left + 3, top_y + 2, left + 9, top_y + 7), fill=body_hi)
    # Mắt to long lanh + má hồng
    ex = (left + right) // 2 + 1
    ey = top_y + 7
    d.rectangle((ex - 3, ey, ex - 1, ey + 3), fill=(18, 32, 38, 255))
    d.rectangle((ex + 2, ey, ex + 4, ey + 3), fill=(18, 32, 38, 255))
    d.point((ex - 3, ey), fill=(255, 255, 255, 255))
    d.point((ex + 2, ey), fill=(255, 255, 255, 255))
    # Vương miện vàng đội trên đỉnh
    cy = max(3, top_y - 5)
    d.polygon([
        (11, top_y + 1), (11, cy + 1), (14, cy + 4),
        (16, cy), (18, cy + 4), (21, cy + 1), (21, top_y + 1),
    ], fill=gold)
    d.line([(12, top_y), (20, top_y)], fill=gold_hi, width=1)
    d.rectangle((15, cy + 3, 17, cy + 5), fill=ruby)
    return _add_pixel_outline(im, (16, 56, 48, 255))


def generate_unique_skins() -> None:
    specs = [
        ("ninja_cat", _draw_ninja_cat_frame, lambda l: (255 * min(1.0, l * 1.4 + 0.25), 55 * l, 80 * l)),
        ("cyber_bot", _draw_cyber_bot_frame, lambda l: (60 * l, 235 * min(1.0, l * 1.2 + 0.2), 255 * min(1.0, l * 1.3 + 0.25))),
        ("astro_capy", _draw_astro_capy_frame, lambda l: (255 * min(1.0, l * 1.25 + 0.2), 200 * l + 40, 255 * (1.0 - l * 0.45))),
        ("ghost_knight", _draw_ghost_knight_frame, lambda l: (195 * min(1.0, l * 1.3 + 0.2), 95 * l + 30, 255 * min(1.0, l * 1.3 + 0.25))),
        ("slime_king", _draw_slime_king_frame, lambda l: (85 * l + 30, 255 * min(1.0, l * 1.25 + 0.2), 185 * min(1.0, l * 1.2 + 0.15))),
    ]
    anim_counts = {"idle": 3, "move": 6, "jump": 4, "bow": 6}

    for skin_id, draw_fn, slash_palette in specs:
        out_dir = IMG_DIR / "characters" / skin_id
        out_dir.mkdir(parents=True, exist_ok=True)
        for anim, count in anim_counts.items():
            frames = [draw_fn(anim, i) for i in range(count)]
            _make_sheet(frames, out_dir / f"{anim}.png")
        _tint_slash_sheet(out_dir / "slash_sword.png", slash_palette)
        print(f"[OK] Generated unique skin '{skin_id}' in {out_dir}")


# ==================== 3. NEW ITEMS (64x64) ====================

def generate_new_items() -> None:
    items_dir = IMG_DIR / "items"
    items_dir.mkdir(parents=True, exist_ok=True)

    # 1. Magnet.png (Nam châm chữ U đỏ-bạc + tia từ trường vàng)
    im = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    d.arc((10, 12, 54, 58), 180, 360, fill=(225, 48, 58, 255), width=12)
    d.rectangle((10, 32, 22, 48), fill=(225, 48, 58, 255))
    d.rectangle((42, 32, 54, 48), fill=(225, 48, 58, 255))
    # Đầu cực bạc
    d.rectangle((10, 44, 22, 56), fill=(215, 228, 245, 255))
    d.rectangle((42, 44, 54, 56), fill=(215, 228, 245, 255))
    # Sóng từ trường vàng phía trên
    d.arc((18, 2, 46, 18), 200, 340, fill=(255, 222, 72, 255), width=3)
    d.arc((24, 6, 40, 18), 200, 340, fill=(255, 242, 165, 255), width=2)
    _add_pixel_outline(im, (34, 18, 24, 255)).save(items_dir / "magnet.png")

    # 2. slowmo.png (Đồng hồ cát thời gian khung vàng + cát xanh băng)
    im = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    # Khung trên & dưới bằng vàng
    d.rounded_rectangle((12, 6, 52, 14), radius=3, fill=(245, 195, 62, 255))
    d.rounded_rectangle((12, 50, 52, 58), radius=3, fill=(245, 195, 62, 255))
    # Bầu thủy tinh
    d.polygon([(16, 14), (48, 14), (36, 32), (28, 32)], fill=(185, 238, 255, 210))
    d.polygon([(28, 32), (36, 32), (48, 50), (16, 50)], fill=(185, 238, 255, 210))
    # Cát thời gian xanh neon chảy xuống
    d.polygon([(21, 18), (43, 18), (34, 30), (30, 30)], fill=(65, 215, 255, 255))
    d.line([(32, 30), (32, 44)], fill=(120, 245, 255, 255), width=2)
    d.polygon([(32, 38), (45, 49), (19, 49)], fill=(65, 215, 255, 255))
    _add_pixel_outline(im, (24, 34, 62, 255)).save(items_dir / "slowmo.png")

    # 3. double_jump.png (Lông vũ / Cánh gió nhảy kép xanh-trắng)
    im = Image.new("RGBA", (64, 64), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    # Cánh lông vũ vươn chéo lên
    d.polygon([(12, 52), (24, 18), (52, 8), (46, 34), (24, 48)], fill=(105, 225, 255, 255))
    d.polygon([(18, 46), (28, 22), (48, 12), (42, 30)], fill=(235, 250, 255, 255))
    d.line([(10, 54), (48, 12)], fill=(255, 228, 95, 255), width=3)
    # Vòng gió xoáy dưới chân lông vũ
    d.arc((10, 42, 54, 60), 10, 175, fill=(145, 240, 255, 255), width=4)
    _add_pixel_outline(im, (22, 48, 86, 255)).save(items_dir / "double_jump.png")
    print("[OK] Generated 3 new item sprites: magnet.png, slowmo.png, double_jump.png")


def generate_all_v2() -> None:
    generate_maps()
    generate_unique_skins()
    generate_new_items()


if __name__ == "__main__":
    generate_all_v2()
