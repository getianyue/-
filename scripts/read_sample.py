from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from temp_reader.schemas import DeviceType
from temp_reader.service import TemperatureReadingService


def main() -> None:
    parser = argparse.ArgumentParser(description="Read a temperature value from a sample image with Qwen VLM.")
    parser.add_argument("image", type=Path)
    parser.add_argument(
        "--device-type",
        choices=[item.value for item in DeviceType],
        default=DeviceType.AUTO.value,
    )
    args = parser.parse_args()

    service = TemperatureReadingService()
    result = service.read_temperature(args.image.read_bytes(), DeviceType(args.device_type))
    print(json.dumps(result, ensure_ascii=True, indent=2))


if __name__ == "__main__":
    main()
