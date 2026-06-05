from __future__ import annotations

from dataclasses import dataclass
from enum import Enum


class DeviceType(str, Enum):
    AUTO = "auto"
    THERMOGUN = "thermogun"
    STANDARD_METER = "standard_meter"


@dataclass(frozen=True)
class RoiResult:
    image_bytes: bytes
    box: tuple[int, int, int, int]
    detected_device_type: DeviceType
    debug: dict[str, object]


@dataclass(frozen=True)
class ModelReadingResult:
    text: str
    confidence: float | None
    raw: dict[str, object]


@dataclass(frozen=True)
class ParsedReading:
    reading: float
    confidence: float
    raw_text: str
