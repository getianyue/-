from __future__ import annotations

import argparse
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from temp_reader.schemas import DeviceType
from temp_reader.service import TemperatureReadingService
from temp_reader.visualization import draw_reading_label


def main() -> None:
    parser = argparse.ArgumentParser(description="Render a reading label on the source image.")
    parser.add_argument("image", type=Path)
    parser.add_argument("--output", type=Path, default=ROOT / "outputs" / "reading_visualization.jpg")
    parser.add_argument(
        "--device-type",
        choices=[item.value for item in DeviceType],
        default=DeviceType.AUTO.value,
    )
    args = parser.parse_args()

    service = TemperatureReadingService()
    result = service.read_temperature(args.image.read_bytes(), DeviceType(args.device_type))
    if result["status"] != "ok" or result["reading"] is None:
        raise SystemExit(f"Reading failed: {result.get('error')}")

    output = draw_reading_label(args.image, args.output, float(result["reading"]), str(result["unit"]))
    print(output)


if __name__ == "__main__":
    main()
