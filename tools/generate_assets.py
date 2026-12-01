"""
Asset Generator Tool - Tạo sprite skin (dino2 Hỏa Long, dino3 Băng Giá) từ dino gốc,
tạo app_icon.png (512x512 cho Google Play) và app_icon.ico (cho Windows .exe).
"""
from __future__ import annotations

from pathlib import Path
from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
IMG_DIR = ROOT / "assets" / "images"


def _recolor_sprite(img: Image.Image, mode: str) -> Image.Image:
    """Chuyển đổi bảng màu pixel-art sắc nét giữ nguyên độ bóng và alpha."""
    rgba = img.convert("RGBA")
    px = rgba.load()
    w, h = rgba.size
    for y in range(h):
        for x in range(w):
            r, g, b, a = px[x, y]
            if a == 0:
                continue
            # Giữ gần nguyên pixel tối (viền đen) và pixel trắng (mắt/highlight)
            lum = 0.299 * r + 0.587 * g + 0.114 * b
            sat = max(r, g, b) - min(r, g, b)
            if lum < 40 or (lum > 225 and sat < 30):
                continue
            if mode == "inferno":
                # Hỏa Long: đỏ cam rực rỡ + bụng vàng ánh kim
                nr = min(255, int(lum * 1.45 + 55))
                ng = min(255, int(lum * 0.65 + (45 if sat < 45 else 15)))
                nb = min(255, int(lum * 0.25))
                px[x, y] = (nr, ng, nb, a)
            elif mode == "frost":
                # Băng Giá: xanh băng sáng + điểm nhấn ngọc lam
                nr = min(255, int(lum * 0.35 + 15))
                ng = min(255, int(lum * 1.05 + 45))
                nb = min(255, int(lum * 1.45 + 65))
                px[x, y] = (nr, ng, nb, a)
    return rgba


def generate_skins() -> None:
    char_dir = IMG_DIR / "characters"
    src_dir = char_dir / "dino"
    targets = [("dino2", "inferno"), ("dino3", "frost")]
    files = ["idle.png", "move.png", "jump.png", "bow.png", "slash_sword.png"]

    for folder_name, mode in targets:
        out_dir = char_dir / folder_name
        out_dir.mkdir(parents=True, exist_ok=True)
        for fname in files:
            src_file = src_dir / fname
            if not src_file.exists():
                continue
            with Image.open(src_file) as im:
                recolored = _recolor_sprite(im, mode)
                recolored.save(out_dir / fname)
        print(f"[OK] Generated skin '{folder_name}' ({mode}) in {out_dir}")


def generate_app_icons() -> None:
    """Tạo app_icon.png (512x512) và app_icon.ico (multi-size) sắc nét."""
    idle_path = IMG_DIR / "characters" / "dino" / "idle.png"
    size = 512
    canvas = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    draw = ImageDraw.Draw(canvas)

    # Nền bo góc gradient hoàng hôn rực rỡ đặc trưng DinoRacer
    bg = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    bg_px = bg.load()
    for y in range(size):
        t = y / (size - 1)
        r = int(42 + (225 - 42) * t)
        g = int(26 + (115 - 26) * t)
        b = int(78 + (52 - 78) * t)
        for x in range(size):
            bg_px[x, y] = (r, g, b, 255)

    mask = Image.new("L", (size, size), 0)
    mdraw = ImageDraw.Draw(mask)
    mdraw.rounded_rectangle((16, 16, size - 16, size - 16), radius=96, fill=255)
    canvas.paste(bg, (0, 0), mask)

    # Viền vàng kim & đường chân trời
    draw.rounded_rectangle((16, 16, size - 16, size - 16), radius=96, outline=(255, 215, 70, 255), width=14)
    draw.ellipse((300, 60, 440, 200), fill=(255, 225, 110, 220))
    draw.rectangle((24, 385, size - 24, size - 24), fill=(52, 42, 72, 235))
    # Re-apply mask to keep rounded corners crisp
    final_icon = Image.new("RGBA", (size, size), (0, 0, 0, 0))
    final_icon.paste(canvas, (0, 0), mask)

    if idle_path.exists():
        with Image.open(idle_path) as sheet:
            sheet = sheet.convert("RGBA")
            fw = sheet.width // 3
            frame = sheet.crop((0, 0, fw, sheet.height))
            # Phóng to pixel-art bằng NEAREST để giữ sắc nét
            dino_big = frame.resize((300, 300), Image.Resampling.NEAREST)
            final_icon.alpha_composite(dino_big, (106, 118))

    ui_dir = IMG_DIR / "ui"
    ui_dir.mkdir(parents=True, exist_ok=True)
    png_out = ui_dir / "app_icon.png"
    ico_out = ui_dir / "app_icon.ico"
    final_icon.save(png_out, format="PNG")
    final_icon.save(
        ico_out,
        format="ICO",
        sizes=[(16, 16), (32, 32), (48, 48), (64, 64), (128, 128), (256, 256)],
    )
    print(f"[OK] Generated icons: {png_out} & {ico_out}")


if __name__ == "__main__":
    generate_skins()
    generate_app_icons()
    from generate_content_v2 import generate_all_v2
    generate_all_v2()
