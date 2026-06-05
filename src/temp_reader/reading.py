from __future__ import annotations

import re

from .schemas import ParsedReading

DECIMAL_PATTERN = re.compile(r"(?<!\d)([-+]?\d{1,3}[.,]\d{1,2})(?!\d)")
SPACED_DECIMAL_PATTERN = re.compile(r"(?<!\d)([-+]?\d{1,2})\s+(\d{1,2})(?!\d)")
INTEGER_PATTERN = re.compile(r"(?<!\d)([-+]?\d{1,3})(?!\d)")


def normalize_temperature_text(text: str) -> str:
    replacements = {
        "O": "0",
        "o": "0",
        "\uff0c": ".",
        "\u3002": ".",
        "\uff0e": ".",
        "\n": " ",
        "\r": " ",
    }
    normalized = text
    for source, target in replacements.items():
        normalized = normalized.replace(source, target)
    return normalized


def extract_temperature(raw_text: str, model_confidence: float | None = None) -> ParsedReading | None:
    text = normalize_temperature_text(raw_text)
    candidates: list[tuple[float, str, int]] = []

    def add_candidate(token: str, priority: int) -> None:
        token = token.replace(",", ".").replace(" ", "")
        try:
            value = float(token)
        except ValueError:
            return

        if 0 <= value <= 80:
            candidates.append((value, token, priority))

    for match in DECIMAL_PATTERN.finditer(text):
        add_candidate(match.group(1), priority=3)

    for match in SPACED_DECIMAL_PATTERN.finditer(text):
        add_candidate(f"{match.group(1)}.{match.group(2)}", priority=2)

    for match in INTEGER_PATTERN.finditer(text):
        token = match.group(1)
        if len(token) >= 3:
            add_candidate(f"{token[:-1]}.{token[-1]}", priority=1)
        else:
            add_candidate(token, priority=0)

    if not candidates:
        return None

    def rank(candidate: tuple[float, str, int]) -> tuple[int, int, float]:
        value, _token, priority = candidate
        plausible = 10 <= value <= 45
        return (priority, int(plausible), -abs(value - 25))

    value, _token, _priority = max(candidates, key=rank)
    base_confidence = 0.7 if model_confidence is None else max(0.0, min(1.0, model_confidence))
    confidence = min(1.0, base_confidence + 0.1)
    return ParsedReading(reading=value, confidence=confidence, raw_text=raw_text)
