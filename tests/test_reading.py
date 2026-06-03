from temp_reader.reading import extract_temperature, extract_temperature_from_ocr_words


def test_extract_decimal_temperature_with_unit() -> None:
    result = extract_temperature("23.91°C", 0.88)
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


def test_extract_positioned_main_reading_beats_small_values() -> None:
    raw = {
        "words_result": [
            {"words": "2", "location": {"left": 300, "top": 130, "width": 40, "height": 90}},
            {"words": "24.3", "location": {"left": 210, "top": 190, "width": 340, "height": 170}},
            {"words": "0.95", "location": {"left": 95, "top": 460, "width": 95, "height": 65}},
            {"words": "24", "location": {"left": 410, "top": 455, "width": 90, "height": 80}},
        ]
    }
    result = extract_temperature_from_ocr_words(raw)
    assert result is not None
    assert result.reading == 24.3


def test_extract_positioned_split_main_reading() -> None:
    raw = {
        "words_result": [
            {"words": "24", "location": {"left": 210, "top": 190, "width": 220, "height": 170}},
            {"words": "3", "location": {"left": 440, "top": 200, "width": 90, "height": 150}},
            {"words": "0.95", "location": {"left": 95, "top": 460, "width": 95, "height": 65}},
        ]
    }
    result = extract_temperature_from_ocr_words(raw)
    assert result is not None
    assert result.reading == 24.3
