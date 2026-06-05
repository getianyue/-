from temp_reader.schemas import DeviceType, ModelReadingResult
from temp_reader.service import TemperatureReadingService


class FakeVlm:
    def __init__(self, result: ModelReadingResult | None = None, error: Exception | None = None) -> None:
        self.result = result
        self.error = error
        self.device_type: DeviceType | None = None

    def recognize(self, image_bytes: bytes, device_type: DeviceType) -> ModelReadingResult:
        assert image_bytes
        self.device_type = device_type
        if self.error:
            raise self.error
        assert self.result is not None
        return self.result


def test_service_returns_structured_json_model_reading() -> None:
    image_bytes = open("video1.webp", "rb").read()
    raw = {"id": "chatcmpl-test"}
    service = TemperatureReadingService(
        vlm_client=FakeVlm(
            ModelReadingResult(
                text='{"reading": 23.91, "unit": "C", "confidence": 0.92, "visible_text": "23.91"}',
                confidence=None,
                raw=raw,
            )
        )
    )

    result = service.read_temperature(image_bytes, DeviceType.STANDARD_METER)

    assert result["status"] == "ok"
    assert result["reading"] == 23.91
    assert result["unit"] == "\u00b0C"
    assert result["confidence"] == 0.92
    assert result["roi_box"] is not None
    assert result["raw_model_text"] == "23.91"
    assert result["raw_model_result"] == raw


def test_service_falls_back_to_temperature_text_parser() -> None:
    image_bytes = open("video1.webp", "rb").read()
    service = TemperatureReadingService(
        vlm_client=FakeVlm(
            ModelReadingResult(text="读数为 23.91\u00b0C", confidence=0.8, raw={"id": "plain"})
        )
    )

    result = service.read_temperature(image_bytes, DeviceType.STANDARD_METER)

    assert result["status"] == "ok"
    assert result["reading"] == 23.91
    assert result["raw_model_text"] == "读数为 23.91\u00b0C"


def test_service_reports_missing_qwen_configuration() -> None:
    image_bytes = open("video1.webp", "rb").read()
    service = TemperatureReadingService(vlm_client=FakeVlm(error=RuntimeError("missing config")))
    result = service.read_temperature(image_bytes, DeviceType.STANDARD_METER)

    assert result["status"] == "failed"
    assert result["reading"] is None
    assert "missing config" in result["error"]
    assert result["raw_model_result"] == {}
