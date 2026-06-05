from __future__ import annotations

import json

from .image_processing import ImageProcessingError, prepare_roi
from .qwen_vlm import QwenVlmClient, QwenVlmError
from .reading import extract_temperature
from .schemas import DeviceType, ModelReadingResult, ParsedReading


class TemperatureReadingService:
    def __init__(self, vlm_client: QwenVlmClient | None = None) -> None:
        self.vlm_client = vlm_client or QwenVlmClient()

    def read_temperature(
        self,
        image_bytes: bytes,
        requested_device_type: DeviceType = DeviceType.AUTO,
    ) -> dict[str, object]:
        try:
            roi = prepare_roi(image_bytes, requested_device_type)
        except ImageProcessingError as exc:
            return self._failed(str(exc))

        try:
            model_result = self.vlm_client.recognize(
                roi.image_bytes,
                roi.detected_device_type,
            )
        except (QwenVlmError, OSError, RuntimeError) as exc:
            return self._failed(
                str(exc),
                device_type=roi.detected_device_type.value,
                roi_box=list(roi.box),
                raw_model_result={},
            )

        parsed = _parse_model_reading(model_result)
        if parsed is None:
            return self._failed(
                "No valid temperature reading found in model response.",
                device_type=roi.detected_device_type.value,
                raw_model_text=model_result.text,
                roi_box=list(roi.box),
                raw_model_result=model_result.raw,
            )

        return {
            "status": "ok",
            "reading": parsed.reading,
            "unit": "\u00b0C",
            "device_type": roi.detected_device_type.value,
            "confidence": parsed.confidence,
            "raw_model_text": parsed.raw_text,
            "roi_box": list(roi.box),
            "raw_model_result": model_result.raw,
            "debug": roi.debug,
        }

    @staticmethod
    def _failed(
        message: str,
        device_type: str | None = None,
        raw_model_text: str = "",
        roi_box: list[int] | None = None,
        raw_model_result: dict[str, object] | None = None,
    ) -> dict[str, object]:
        return {
            "status": "failed",
            "reading": None,
            "unit": "\u00b0C",
            "device_type": device_type,
            "confidence": 0.0,
            "raw_model_text": raw_model_text,
            "roi_box": roi_box,
            "raw_model_result": raw_model_result or {},
            "error": message,
        }


def _parse_model_reading(result: ModelReadingResult) -> ParsedReading | None:
    parsed = _parse_model_json(result.text, result.confidence)
    if parsed is not None:
        return parsed
    return extract_temperature(result.text, result.confidence)


def _parse_model_json(text: str, model_confidence: float | None) -> ParsedReading | None:
    try:
        data = json.loads(_strip_json_fence(text))
    except json.JSONDecodeError:
        return None
    if not isinstance(data, dict):
        return None

    reading = data.get("reading")
    if reading is None:
        return None
    try:
        value = float(reading)
    except (TypeError, ValueError):
        return None
    if not 0 <= value <= 80:
        return None

    confidence = data.get("confidence")
    if isinstance(confidence, (int, float)):
        final_confidence = max(0.0, min(1.0, float(confidence)))
    elif model_confidence is not None:
        final_confidence = max(0.0, min(1.0, model_confidence))
    else:
        final_confidence = 0.8

    visible_text = data.get("visible_text")
    raw_text = str(visible_text) if visible_text not in (None, "") else text
    return ParsedReading(reading=value, confidence=final_confidence, raw_text=raw_text)


def _strip_json_fence(text: str) -> str:
    stripped = text.strip()
    if stripped.startswith("```"):
        lines = stripped.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        return "\n".join(lines).strip()
    return stripped
