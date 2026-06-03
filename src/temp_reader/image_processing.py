from __future__ import annotations

from io import BytesIO

import numpy as np
from PIL import Image, ImageEnhance, ImageOps

from .schemas import DeviceType, RoiResult


class ImageProcessingError(RuntimeError):
    pass


def prepare_roi(image_bytes: bytes, requested_device_type: DeviceType = DeviceType.AUTO) -> RoiResult:
    try:
        image = Image.open(BytesIO(image_bytes))
        image.seek(0)
        image = image.convert("RGB")
    except Exception as exc:
        raise ImageProcessingError(f"Unsupported or invalid image: {exc}") from exc

    if image.width < 20 or image.height < 20:
        raise ImageProcessingError("Image is too small for OCR.")

    detected = (
        detect_device_type(image)
        if requested_device_type == DeviceType.AUTO
        else requested_device_type
    )
    if detected == DeviceType.STANDARD_METER:
        box, debug = locate_standard_meter_screen(image)
        roi = image.crop(box)
        processed = enhance_standard_meter_roi(roi)
    else:
        box, debug = locate_thermogun_screen(image)
        roi = image.crop(box)
        processed = enhance_thermogun_roi(roi)

    output = BytesIO()
    processed.save(output, format="PNG")
    return RoiResult(
        image_bytes=output.getvalue(),
        box=box,
        detected_device_type=detected,
        debug=debug,
    )


def detect_device_type(image: Image.Image) -> DeviceType:
    arr = np.asarray(image)
    red = arr[:, :, 0].astype(np.int16)
    green = arr[:, :, 1].astype(np.int16)
    blue = arr[:, :, 2].astype(np.int16)
    cyan_mask = (blue > 150) & (green > 140) & (red < 120)
    yellow_mask = (red > 170) & (green > 110) & (blue < 90)
    cyan_ratio = float(cyan_mask.mean())
    yellow_ratio = float(yellow_mask.mean())
    return DeviceType.STANDARD_METER if cyan_ratio > yellow_ratio * 1.2 and cyan_ratio > 0.01 else DeviceType.THERMOGUN


def locate_standard_meter_screen(image: Image.Image) -> tuple[tuple[int, int, int, int], dict[str, object]]:
    arr = np.asarray(image)
    red = arr[:, :, 0].astype(np.int16)
    green = arr[:, :, 1].astype(np.int16)
    blue = arr[:, :, 2].astype(np.int16)
    mask = (blue > 140) & (green > 130) & (red < 130)
    box = _box_from_mask(mask, image.size, padding_ratio=0.08)
    if box is None:
        box = _center_box(image.size, width_ratio=0.72, height_ratio=0.24, y_ratio=0.38)
        method = "fallback_center"
    else:
        method = "cyan_screen"
    return box, {"method": method}


def locate_thermogun_screen(image: Image.Image) -> tuple[tuple[int, int, int, int], dict[str, object]]:
    arr = np.asarray(image)
    red = arr[:, :, 0].astype(np.int16)
    green = arr[:, :, 1].astype(np.int16)
    blue = arr[:, :, 2].astype(np.int16)
    yellow = (red > 165) & (green > 95) & (blue < 95)
    yellow_box = _box_from_mask(yellow, image.size, padding_ratio=0.02)

    if yellow_box is None:
        fallback = _center_box(image.size, width_ratio=0.34, height_ratio=0.24, y_ratio=0.38)
        return fallback, {"method": "fallback_center"}

    x1, y1, x2, y2 = yellow_box
    gun = image.crop(yellow_box)
    gun_arr = np.asarray(gun)
    light_lcd = _light_lcd_mask(gun_arr)
    screen_local = _box_from_mask(light_lcd, gun.size, padding_ratio=0.08)
    if screen_local is not None:
        sx1, sy1, sx2, sy2 = screen_local
        width = sx2 - sx1
        height = sy2 - sy1
        if width > gun.width * 0.25 and height > gun.height * 0.18:
            box = _clamp_box((x1 + sx1, y1 + sy1, x1 + sx2, y1 + sy2), image.size)
            return box, {"method": "yellow_light_lcd", "yellow_box": yellow_box}

    width = x2 - x1
    height = y2 - y1
    box = (
        x1 + int(width * 0.17),
        y1 + int(height * 0.22),
        x1 + int(width * 0.83),
        y1 + int(height * 0.60),
    )
    return _clamp_box(box, image.size), {"method": "yellow_light_lcd_fallback", "yellow_box": yellow_box}


def _light_lcd_mask(arr: np.ndarray) -> np.ndarray:
    red = arr[:, :, 0].astype(np.int16)
    green = arr[:, :, 1].astype(np.int16)
    blue = arr[:, :, 2].astype(np.int16)
    max_channel = np.maximum.reduce([red, green, blue])
    min_channel = np.minimum.reduce([red, green, blue])
    saturation = max_channel - min_channel
    mask = (max_channel > 125) & (saturation < 95)

    height, width = mask.shape
    yy, xx = np.indices(mask.shape)
    # The LCD sits in the upper middle of the gun body; this excludes buttons,
    # hand skin, and background highlights that can otherwise dominate.
    mask &= yy > int(height * 0.12)
    mask &= yy < int(height * 0.72)
    mask &= xx > int(width * 0.08)
    mask &= xx < int(width * 0.92)
    return mask


def enhance_standard_meter_roi(roi: Image.Image) -> Image.Image:
    roi = ImageOps.exif_transpose(roi).convert("L")
    roi = ImageOps.autocontrast(roi)
    roi = ImageEnhance.Contrast(roi).enhance(1.4)
    return _scale_for_ocr(roi)


def enhance_thermogun_roi(roi: Image.Image) -> Image.Image:
    roi = ImageOps.exif_transpose(roi)
    gray = ImageOps.grayscale(roi)
    gray = ImageOps.autocontrast(gray, cutoff=0)
    gray = ImageEnhance.Contrast(gray).enhance(1.8)
    gray = ImageEnhance.Sharpness(gray).enhance(1.4)
    return _scale_for_ocr(gray)


def _scale_for_ocr(image: Image.Image, min_width: int = 720) -> Image.Image:
    if image.width >= min_width:
        return image
    ratio = min_width / image.width
    return image.resize((min_width, max(1, int(image.height * ratio))), Image.Resampling.LANCZOS)


def _box_from_mask(
    mask: np.ndarray,
    image_size: tuple[int, int],
    padding_ratio: float = 0.05,
) -> tuple[int, int, int, int] | None:
    component = _largest_component_mask(mask)
    if component is None:
        return None

    ys, xs = np.where(component)
    if xs.size < 25 or ys.size < 25:
        return None

    x1 = int(xs.min())
    x2 = int(xs.max()) + 1
    y1 = int(ys.min())
    y2 = int(ys.max()) + 1
    width = x2 - x1
    height = y2 - y1
    if width < 5 or height < 5:
        return None

    pad = int(max(width, height) * padding_ratio)
    return _clamp_box((x1 - pad, y1 - pad, x2 + pad, y2 + pad), image_size)


def _largest_component_mask(mask: np.ndarray) -> np.ndarray | None:
    coords = np.argwhere(mask)
    if coords.size == 0:
        return None

    height, width = mask.shape
    visited = np.zeros(mask.shape, dtype=bool)
    best_pixels: list[tuple[int, int]] = []

    for y, x in coords:
        if visited[y, x] or not mask[y, x]:
            continue

        stack = [(int(y), int(x))]
        visited[y, x] = True
        pixels: list[tuple[int, int]] = []

        while stack:
            cy, cx = stack.pop()
            pixels.append((cy, cx))
            for ny, nx in (
                (cy - 1, cx),
                (cy + 1, cx),
                (cy, cx - 1),
                (cy, cx + 1),
            ):
                if ny < 0 or nx < 0 or ny >= height or nx >= width:
                    continue
                if visited[ny, nx] or not mask[ny, nx]:
                    continue
                visited[ny, nx] = True
                stack.append((ny, nx))

        if len(pixels) > len(best_pixels):
            best_pixels = pixels

    if len(best_pixels) < 25:
        return None

    component = np.zeros(mask.shape, dtype=bool)
    ys, xs = zip(*best_pixels)
    component[np.array(ys), np.array(xs)] = True
    return component


def _center_box(
    image_size: tuple[int, int],
    width_ratio: float,
    height_ratio: float,
    y_ratio: float,
) -> tuple[int, int, int, int]:
    width, height = image_size
    box_w = int(width * width_ratio)
    box_h = int(height * height_ratio)
    center_x = width // 2
    center_y = int(height * y_ratio)
    return _clamp_box(
        (
            center_x - box_w // 2,
            center_y - box_h // 2,
            center_x + box_w // 2,
            center_y + box_h // 2,
        ),
        image_size,
    )


def _clamp_box(box: tuple[int, int, int, int], image_size: tuple[int, int]) -> tuple[int, int, int, int]:
    width, height = image_size
    x1, y1, x2, y2 = box
    x1 = max(0, min(width - 1, x1))
    y1 = max(0, min(height - 1, y1))
    x2 = max(x1 + 1, min(width, x2))
    y2 = max(y1 + 1, min(height, y2))
    return x1, y1, x2, y2
