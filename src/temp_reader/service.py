from __future__ import annotations

from .baidu_ocr import BaiduOcrClient, BaiduOcrError
from .image_processing import ImageProcessingError, prepare_roi
from .reading import extract_temperature, extract_temperature_from_ocr_words
from .schemas import DeviceType


class TemperatureReadingService:
    def __init__(self, ocr_client: BaiduOcrClient | None = None) -> None:
        self.ocr_client = ocr_client or BaiduOcrClient()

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
            recognize_all = getattr(self.ocr_client, "recognize_all", None)
            ocr_results = (
                recognize_all(roi.image_bytes)
                if callable(recognize_all)
                else [self.ocr_client.recognize(roi.image_bytes)]
            )
        except (BaiduOcrError, OSError, RuntimeError) as exc:
            return self._failed(
                str(exc),
                device_type=roi.detected_device_type.value,
                roi_box=list(roi.box),
                raw_ocr_result={},
            )

        best = None
        for ocr in ocr_results:
            parsed = None
            if roi.detected_device_type == DeviceType.THERMOGUN:
                parsed = extract_temperature_from_ocr_words(ocr.raw, ocr.confidence)
            if parsed is None:
                parsed = extract_temperature(ocr.text, ocr.confidence)
            if parsed is None:
                continue
            score = parsed.confidence
            if 10 <= parsed.reading <= 45:
                score += 0.2
            if "." in parsed.raw_text or "," in parsed.raw_text or "." in ocr.text or "," in ocr.text:
                score += 0.2
            if best is None or score > best[0]:
                best = (score, parsed, ocr)

        if best is None:
            combined_text = "\n---\n".join(ocr.text for ocr in ocr_results)
            return self._failed(
                "No valid temperature reading found in OCR text.",
                device_type=roi.detected_device_type.value,
                raw_ocr_text=combined_text,
                roi_box=list(roi.box),
                raw_ocr_result={"attempts": [ocr.raw for ocr in ocr_results]},
            )

        _score, parsed, ocr = best
        return {
            "status": "ok",
            "reading": parsed.reading,
            "unit": "°C",
            "device_type": roi.detected_device_type.value,
            "confidence": parsed.confidence,
            "raw_ocr_text": parsed.raw_text,
            "roi_box": list(roi.box),
            "raw_ocr_result": ocr.raw,
            "debug": roi.debug,
        }

    @staticmethod
    def _failed(
        message: str,
        device_type: str | None = None,
        raw_ocr_text: str = "",
        roi_box: list[int] | None = None,
        raw_ocr_result: dict[str, object] | None = None,
    ) -> dict[str, object]:
        return {
            "status": "failed",
            "reading": None,
            "unit": "°C",
            "device_type": device_type,
            "confidence": 0.0,
            "raw_ocr_text": raw_ocr_text,
            "roi_box": roi_box,
            "raw_ocr_result": raw_ocr_result or {},
            "error": message,
        }
