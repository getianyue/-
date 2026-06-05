import re


TEMPERATURE_PATTERN = re.compile(
    r"(?P<value>[+-]?(?:\d{1,3}(?:\.\d+)?|\.\d+))\s*(?:℃|°C|摄氏度|度)?",
    re.IGNORECASE,
)


def parse_temperature(text: str) -> str:
    if text is None:
        return "UNKNOWN"

    normalized = str(text).strip()
    if not normalized:
        return "UNKNOWN"

    matches = list(TEMPERATURE_PATTERN.finditer(normalized))
    if not matches:
        return normalized or "UNKNOWN"

    # Prefer plausible human body/object thermometer ranges when multiple numbers appear.
    for match in matches:
        value = match.group("value")
        try:
            numeric_value = float(value)
        except ValueError:
            continue
        if -50.0 <= numeric_value <= 150.0:
            return _format_temperature_value(value, match.group(0))

    first = matches[0]
    return _format_temperature_value(first.group("value"), first.group(0))


def _format_temperature_value(value: str, raw_match: str) -> str:
    value = value.strip()
    if "℃" in raw_match or "°c" in raw_match.lower() or "摄氏度" in raw_match or "度" in raw_match:
        return f"{value}℃"
    return value
