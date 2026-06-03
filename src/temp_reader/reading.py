from __future__ import annotations

import re
from dataclasses import dataclass

from .schemas import ParsedReading

DECIMAL_PATTERN = re.compile(r"(?<!\d)([-+]?\d{1,3}[.,]\d{1,2})(?!\d)")
SPACED_DECIMAL_PATTERN = re.compile(r"(?<!\d)([-+]?\d{1,2})\s+(\d{1,2})(?!\d)")
INTEGER_PATTERN = re.compile(r"(?<!\d)([-+]?\d{1,3})(?!\d)")


@dataclass(frozen=True)
class PositionedToken:
    text: str
    left: float
    top: float
    width: float
    height: float

    @property
    def right(self) -> float:
        return self.left + self.width

    @property
    def center_x(self) -> float:
        return self.left + self.width / 2

    @property
    def center_y(self) -> float:
        return self.top + self.height / 2

    @property
    def area(self) -> float:
        return max(1.0, self.width * self.height)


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


def extract_temperature(raw_text: str, ocr_confidence: float | None = None) -> ParsedReading | None:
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

    # Prefer explicit decimals, then values in the normal lab temperature range.
    def rank(candidate: tuple[float, str, int]) -> tuple[int, int, float]:
        value, _token, priority = candidate
        plausible = 10 <= value <= 45
        return (priority, int(plausible), -abs(value - 25))

    value, _token, _priority = max(candidates, key=rank)
    base_confidence = 0.7 if ocr_confidence is None else max(0.0, min(1.0, ocr_confidence))
    confidence = min(1.0, base_confidence + 0.1)
    return ParsedReading(reading=value, confidence=confidence, raw_text=raw_text)


def extract_temperature_from_ocr_words(
    raw: dict[str, object],
    ocr_confidence: float | None = None,
) -> ParsedReading | None:
    tokens = _positioned_tokens(raw)
    if not tokens:
        return None

    candidates: list[tuple[float, str, PositionedToken, int]] = []
    for token in tokens:
        text = normalize_temperature_text(token.text)
        for match in DECIMAL_PATTERN.finditer(text):
            _add_positioned_candidate(candidates, match.group(1), token, priority=3)
        for match in INTEGER_PATTERN.finditer(text):
            value_text = match.group(1)
            if len(value_text) >= 2:
                _add_positioned_candidate(candidates, value_text, token, priority=1)

    for token_a, token_b in _adjacent_same_line_tokens(tokens):
        text_a = normalize_temperature_text(token_a.text)
        text_b = normalize_temperature_text(token_b.text)
        if re.fullmatch(r"\d{1,2}", text_a) and re.fullmatch(r"\d", text_b):
            merged = PositionedToken(
                text=f"{text_a}.{text_b}",
                left=min(token_a.left, token_b.left),
                top=min(token_a.top, token_b.top),
                width=max(token_a.right, token_b.right) - min(token_a.left, token_b.left),
                height=max(token_a.top + token_a.height, token_b.top + token_b.height)
                - min(token_a.top, token_b.top),
            )
            _add_positioned_candidate(candidates, merged.text, merged, priority=4)

    if not candidates:
        return None

    max_area = max(token.area for _value, _text, token, _priority in candidates)
    bounds = _tokens_bounds(tokens)

    def rank(candidate: tuple[float, str, PositionedToken, int]) -> tuple[float, float, float]:
        value, text, token, priority = candidate
        norm_area = token.area / max_area
        center_score = _center_score(token, bounds)
        bottom_penalty = 0.8 if _relative_y(token, bounds) > 0.72 else 0.0
        single_integer_penalty = 0.6 if "." not in text else 0.0
        plausible = 1.0 if 10 <= value <= 45 else 0.0
        score = (
            priority
            + norm_area * 2.0
            + center_score
            + plausible
            - bottom_penalty
            - single_integer_penalty
        )
        return (score, norm_area, -abs(value - 25))

    value, text, _token, _priority = max(candidates, key=rank)
    base_confidence = 0.7 if ocr_confidence is None else max(0.0, min(1.0, ocr_confidence))
    confidence = min(1.0, base_confidence + 0.15)
    return ParsedReading(reading=value, confidence=confidence, raw_text=text)


def _add_positioned_candidate(
    candidates: list[tuple[float, str, PositionedToken, int]],
    token: str,
    position: PositionedToken,
    priority: int,
) -> None:
    token = token.replace(",", ".").replace(" ", "")
    try:
        value = float(token)
    except ValueError:
        return
    if 0 <= value <= 80:
        candidates.append((value, token, position, priority))


def _positioned_tokens(raw: dict[str, object]) -> list[PositionedToken]:
    words_result = raw.get("words_result")
    if not isinstance(words_result, list):
        return []

    tokens: list[PositionedToken] = []
    for item in words_result:
        if not isinstance(item, dict):
            continue
        text = item.get("words")
        location = item.get("location")
        if not isinstance(text, str) or not isinstance(location, dict):
            continue
        try:
            tokens.append(
                PositionedToken(
                    text=text,
                    left=float(location["left"]),
                    top=float(location["top"]),
                    width=float(location["width"]),
                    height=float(location["height"]),
                )
            )
        except (KeyError, TypeError, ValueError):
            continue
    return tokens


def _adjacent_same_line_tokens(tokens: list[PositionedToken]) -> list[tuple[PositionedToken, PositionedToken]]:
    ordered = sorted(tokens, key=lambda token: (token.center_y, token.left))
    pairs: list[tuple[PositionedToken, PositionedToken]] = []
    for index, token_a in enumerate(ordered):
        for token_b in ordered[index + 1 :]:
            if token_b.left < token_a.left:
                continue
            if abs(token_a.center_y - token_b.center_y) > max(token_a.height, token_b.height) * 0.55:
                continue
            gap = token_b.left - token_a.right
            if 0 <= gap <= max(token_a.width, token_b.width) * 0.9:
                pairs.append((token_a, token_b))
            if token_b.center_y - token_a.center_y > max(token_a.height, token_b.height):
                break
    return pairs


def _tokens_bounds(tokens: list[PositionedToken]) -> tuple[float, float, float, float]:
    left = min(token.left for token in tokens)
    top = min(token.top for token in tokens)
    right = max(token.right for token in tokens)
    bottom = max(token.top + token.height for token in tokens)
    return left, top, right, bottom


def _relative_y(token: PositionedToken, bounds: tuple[float, float, float, float]) -> float:
    _left, top, _right, bottom = bounds
    return (token.center_y - top) / max(1.0, bottom - top)


def _center_score(token: PositionedToken, bounds: tuple[float, float, float, float]) -> float:
    left, top, right, bottom = bounds
    center_x = (left + right) / 2
    center_y = (top + bottom) / 2
    norm_x = abs(token.center_x - center_x) / max(1.0, right - left)
    norm_y = abs(token.center_y - center_y) / max(1.0, bottom - top)
    return max(0.0, 1.0 - norm_x * 2.0 - norm_y * 1.5)
