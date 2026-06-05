from pathlib import Path
from io import BytesIO

import pytest
from PIL import Image

from temp_reader.image_processing import ImageProcessingError, prepare_roi
from temp_reader.schemas import DeviceType

ROOT = Path(__file__).resolve().parents[1]


def test_prepare_standard_meter_sample_roi() -> None:
    result = prepare_roi((ROOT / "video1.webp").read_bytes(), DeviceType.AUTO)
    assert result.detected_device_type == DeviceType.STANDARD_METER
    assert result.box is not None
    assert len(result.image_bytes) > 100
    roi = Image.open(BytesIO(result.image_bytes))
    assert roi.mode == "RGB"


def test_prepare_bright_thermogun_lcd_roi() -> None:
    result = prepare_roi((ROOT / "image2.jpg").read_bytes(), DeviceType.AUTO)
    assert result.detected_device_type == DeviceType.THERMOGUN
    assert result.debug["method"] == "yellow_light_lcd"
    x1, y1, x2, y2 = result.box
    assert 430 <= x1 <= 500
    assert 400 <= y1 <= 470
    assert 760 <= x2 <= 830
    assert 730 <= y2 <= 810
    roi = Image.open(BytesIO(result.image_bytes))
    assert roi.mode == "RGB"


def test_prepare_rejects_invalid_image() -> None:
    with pytest.raises(ImageProcessingError):
        prepare_roi(b"not an image", DeviceType.AUTO)
