from __future__ import annotations

import argparse
import getpass
import json
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from temp_reader.schemas import DeviceType
from temp_reader.service import TemperatureReadingService
from temp_reader.visualization import draw_reading_label


def run_e2e(
    image_path: Path,
    output_path: Path | None = None,
    device_type: DeviceType = DeviceType.AUTO,
    service: TemperatureReadingService | None = None,
) -> dict[str, object]:
    if not image_path.exists():
        return {
            "status": "failed",
            "error": f"Image file does not exist: {image_path}",
            "output_image": None,
        }

    service = service or TemperatureReadingService()
    result = service.read_temperature(image_path.read_bytes(), device_type)
    summary = _summarize_result(result)

    if result["status"] != "ok" or result["reading"] is None:
        summary["output_image"] = None
        return summary

    if output_path is None:
        output_path = ROOT / "outputs" / f"{image_path.stem}_result.jpg"

    output = draw_reading_label(
        image_path,
        output_path,
        float(result["reading"]),
        str(result["unit"]),
    )
    summary["output_image"] = str(output)
    return summary


def main() -> None:
    parser = argparse.ArgumentParser(description="Run OCR reading and visualization end to end.")
    parser.add_argument("--image", type=Path, default=ROOT / "video1.webp")
    parser.add_argument("--output", type=Path, default=None)
    parser.add_argument(
        "--device-type",
        choices=[item.value for item in DeviceType],
        default=DeviceType.AUTO.value,
    )
    args = parser.parse_args()

    _ensure_baidu_credentials()
    summary = run_e2e(args.image, args.output, DeviceType(args.device_type))
    print(json.dumps(summary, ensure_ascii=True, indent=2))
    if summary["status"] != "ok":
        raise SystemExit(1)


def _ensure_baidu_credentials() -> None:
    if not os.getenv("BAIDU_OCR_API_KEY"):
        os.environ["BAIDU_OCR_API_KEY"] = getpass.getpass("Baidu OCR API Key: ")
    if not os.getenv("BAIDU_OCR_SECRET_KEY"):
        os.environ["BAIDU_OCR_SECRET_KEY"] = getpass.getpass("Baidu OCR Secret Key: ")


def _summarize_result(result: dict[str, object]) -> dict[str, object]:
    summary: dict[str, object] = {
        "status": result.get("status"),
        "reading": result.get("reading"),
        "unit": result.get("unit"),
        "device_type": result.get("device_type"),
        "confidence": result.get("confidence"),
        "roi_box": result.get("roi_box"),
    }
    if result.get("status") != "ok":
        summary["error"] = result.get("error")
        summary["raw_ocr_text"] = result.get("raw_ocr_text")
    return summary


if __name__ == "__main__":
    main()
