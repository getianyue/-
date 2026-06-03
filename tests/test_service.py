from temp_reader.schemas import OcrResult
from temp_reader.service import TemperatureReadingService


class FakeOcr:
    def __init__(self, result: OcrResult | None = None, error: Exception | None = None) -> None:
        self.result = result
        self.error = error

    def recognize(self, image_bytes: bytes) -> OcrResult:
        if self.error:
            raise self.error
        assert self.result is not None
        return self.result


def test_service_returns_structured_reading() -> None:
    image_bytes = open("video1.webp", "rb").read()
    service = TemperatureReadingService(
        ocr_client=FakeOcr(OcrResult(text="23.91°C", confidence=0.9, raw={"words_result": []}))
    )
    result = service.read_temperature(image_bytes)
    assert result["status"] == "ok"
    assert result["reading"] == 23.91
    assert result["unit"] == "°C"
    assert result["roi_box"] is not None
    assert result["raw_ocr_text"] == "23.91°C"


def test_service_reports_missing_baidu_configuration() -> None:
    image_bytes = open("video1.webp", "rb").read()
    service = TemperatureReadingService(ocr_client=FakeOcr(error=RuntimeError("missing config")))
    result = service.read_temperature(image_bytes)
    assert result["status"] == "failed"
    assert result["reading"] is None
    assert "missing config" in result["error"]
