from temp_reader.reading import extract_temperature


def test_extract_decimal_temperature_with_unit() -> None:
    result = extract_temperature("23.91\u00b0C", 0.88)
    assert result is not None
    assert result.reading == 23.91
    assert result.confidence > 0.88


def test_extract_single_decimal_temperature() -> None:
    result = extract_temperature("main value 25.0", None)
    assert result is not None
    assert result.reading == 25.0


def test_extract_repairs_three_digit_lcd_value() -> None:
    result = extract_temperature("250", None)
    assert result is not None
    assert result.reading == 25.0


def test_extract_prefers_plausible_temperature_from_multiple_numbers() -> None:
    result = extract_temperature("MENU 1 000 23.91", None)
    assert result is not None
    assert result.reading == 23.91


def test_extract_rejects_out_of_range_values() -> None:
    assert extract_temperature("SN 20260509174741", None) is None
