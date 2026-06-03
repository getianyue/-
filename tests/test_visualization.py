from pathlib import Path

from PIL import Image

from temp_reader.visualization import render_reading_label

ROOT = Path(__file__).resolve().parents[1]


def test_render_reading_label_changes_image_in_memory() -> None:
    image = Image.open(ROOT / "video1.webp").convert("RGB")
    labeled = render_reading_label(image, 23.91)
    assert labeled.size == image.size
    assert labeled.getbbox() is not None
    assert labeled.tobytes() != image.tobytes()
