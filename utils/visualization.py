from pathlib import Path

from PIL import Image, ImageDraw, ImageFont


def draw_result_on_image(image_path: str, output_path: str, result_text: str) -> None:
    source = Path(image_path).expanduser()
    target = Path(output_path).expanduser()
    target.parent.mkdir(parents=True, exist_ok=True)

    with Image.open(source) as image:
        image = image.convert("RGB")
        draw = ImageDraw.Draw(image)

        width, height = image.size
        text = f"result: {result_text}"

        font_size = max(12, min(width, height) // 28)
        font = _load_font(font_size)
        margin = max(6, min(width, height) // 100)
        max_text_width = max(20, width - margin * 2 - 20)

        while font_size > 12:
            bbox = draw.textbbox((0, 0), text, font=font)
            if bbox[2] - bbox[0] <= max_text_width:
                break
            font_size -= 2
            font = _load_font(font_size)

        bbox = draw.textbbox((0, 0), text, font=font)
        text_width = bbox[2] - bbox[0]
        text_height = bbox[3] - bbox[1]
        padding_x = max(8, font_size // 2)
        padding_y = max(6, font_size // 3)

        box_width = min(width - margin * 2, text_width + padding_x * 2)
        box_height = min(height - margin * 2, text_height + padding_y * 2)
        rectangle = (margin, margin, margin + box_width, margin + box_height)

        draw.rounded_rectangle(rectangle, radius=max(4, font_size // 5), fill=(20, 20, 20))
        draw.text(
            (margin + padding_x, margin + padding_y),
            text,
            font=font,
            fill=(255, 255, 255),
        )

        image.save(target)


def _load_font(font_size: int) -> ImageFont.FreeTypeFont | ImageFont.ImageFont:
    candidates = [
        "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
        "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
        "/System/Library/Fonts/Supplemental/Arial Unicode.ttf",
    ]
    for font_path in candidates:
        if Path(font_path).exists():
            return ImageFont.truetype(font_path, font_size)
    return ImageFont.load_default()
