from __future__ import annotations

from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def render_reading_label(
    image: Image.Image,
    reading: float,
    unit: str = "\u00b0C",
) -> Image.Image:
    labeled = image.convert("RGB").copy()
    draw = ImageDraw.Draw(labeled)
    text = f"{reading:g} {unit}"

    font = _load_font(max(24, int(labeled.width * 0.08)))
    bbox = draw.textbbox((0, 0), text, font=font)
    text_w = bbox[2] - bbox[0]
    text_h = bbox[3] - bbox[1]
    pad_x = max(10, int(labeled.width * 0.025))
    pad_y = max(8, int(labeled.height * 0.018))
    margin = max(8, int(min(labeled.size) * 0.025))

    rect = (
        margin,
        margin,
        margin + text_w + pad_x * 2,
        margin + text_h + pad_y * 2,
    )
    draw.rounded_rectangle(rect, radius=8, fill=(0, 0, 0), outline=(255, 255, 255), width=2)
    draw.text((margin + pad_x, margin + pad_y), text, font=font, fill=(255, 255, 255))
    return labeled


def draw_reading_label(
    image_path: str | Path,
    output_path: str | Path,
    reading: float,
    unit: str = "\u00b0C",
) -> Path:
    image_path = Path(image_path)
    output_path = Path(output_path)

    image = Image.open(image_path).convert("RGB")
    labeled = render_reading_label(image, reading, unit)

    output_path.parent.mkdir(parents=True, exist_ok=True)
    labeled.save(output_path)
    return output_path


def _load_font(size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "C:/Windows/Fonts/arial.ttf",
        "C:/Windows/Fonts/segoeui.ttf",
    ]
    for candidate in candidates:
        try:
            return ImageFont.truetype(candidate, size=size)
        except OSError:
            continue
    return ImageFont.load_default(size=size)
