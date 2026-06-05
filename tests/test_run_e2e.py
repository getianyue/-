from pathlib import Path

import sys

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "scripts"))

from run_e2e import run_e2e
from temp_reader.schemas import DeviceType


class FakeService:
    def __init__(self, result: dict[str, object]) -> None:
        self.result = result

    def read_temperature(self, image_bytes: bytes, device_type: DeviceType) -> dict[str, object]:
        assert image_bytes
        return self.result


def test_run_e2e_success_writes_project_output() -> None:
    output = ROOT / "outputs" / "_test_e2e_result.jpg"
    if output.exists():
        output.unlink()

    result = run_e2e(
        ROOT / "video1.webp",
        output,
        DeviceType.STANDARD_METER,
        service=FakeService(
            {
                "status": "ok",
                "reading": 23.91,
                "unit": "°C",
                "device_type": "standard_meter",
                "confidence": 0.9,
                "roi_box": [67, 188, 289, 320],
            }
        ),
    )

    assert result["status"] == "ok"
    assert result["reading"] == 23.91
    assert result["output_image"] == str(output)
    assert output.exists()
    output.unlink()


def test_run_e2e_failure_does_not_write_output() -> None:
    output = ROOT / "outputs" / "_test_e2e_failed.jpg"
    if output.exists():
        output.unlink()

    result = run_e2e(
        ROOT / "video1.webp",
        output,
        DeviceType.STANDARD_METER,
        service=FakeService(
            {
                "status": "failed",
                "reading": None,
                "unit": "°C",
                "device_type": "standard_meter",
                "confidence": 0.0,
                "roi_box": [67, 188, 289, 320],
                "error": "No valid temperature reading found in model response.",
                "raw_model_text": "",
            }
        ),
    )

    assert result["status"] == "failed"
    assert result["output_image"] is None
    assert result["raw_model_text"] == ""
    assert not output.exists()


def test_run_e2e_image2_fake_vlm_writes_visualization() -> None:
    output = ROOT / "outputs" / "_test_image2_result.jpg"
    if output.exists():
        output.unlink()

    result = run_e2e(
        ROOT / "image2.jpg",
        output,
        DeviceType.THERMOGUN,
        service=FakeService(
            {
                "status": "ok",
                "reading": 24.3,
                "unit": "°C",
                "device_type": "thermogun",
                "confidence": 0.92,
                "roi_box": [464, 436, 799, 777],
            }
        ),
    )

    assert result["status"] == "ok"
    assert result["reading"] == 24.3
    assert result["output_image"] == str(output)
    assert output.exists()
    output.unlink()
