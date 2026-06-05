from __future__ import annotations

import base64
import os
from dataclasses import dataclass
from typing import Any

import requests

from .schemas import DeviceType, ModelReadingResult

DEFAULT_BASE_URL = "https://dashscope.aliyuncs.com/compatible-mode/v1"
DEFAULT_MODEL = "qwen3-vl-plus"


class QwenVlmError(RuntimeError):
    pass


@dataclass
class QwenVlmClient:
    api_key: str | None = None
    base_url: str | None = None
    model: str | None = None
    timeout: float | None = None

    def __post_init__(self) -> None:
        self.api_key = self.api_key or os.getenv("DASHSCOPE_API_KEY")
        self.base_url = (self.base_url or os.getenv("QWEN_VLM_BASE_URL") or DEFAULT_BASE_URL).rstrip("/")
        self.model = self.model or os.getenv("QWEN_VLM_MODEL") or DEFAULT_MODEL
        self.timeout = self.timeout or float(os.getenv("QWEN_VLM_TIMEOUT", "15"))

    @property
    def configured(self) -> bool:
        return bool(self.api_key)

    def recognize(self, image_bytes: bytes, device_type: DeviceType = DeviceType.AUTO) -> ModelReadingResult:
        if not self.configured:
            raise QwenVlmError("Qwen VLM is not configured. Set DASHSCOPE_API_KEY.")

        data_url = "data:image/png;base64," + base64.b64encode(image_bytes).decode("ascii")
        payload = {
            "model": self.model,
            "messages": [
                {
                    "role": "user",
                    "content": [
                        {"type": "text", "text": _prompt_for_device(device_type)},
                        {"type": "image_url", "image_url": {"url": data_url}},
                    ],
                }
            ],
            "temperature": 0,
            "stream": False,
        }

        try:
            response = requests.post(
                f"{self.base_url}/chat/completions",
                headers={
                    "Authorization": f"Bearer {self.api_key}",
                    "Content-Type": "application/json",
                },
                json=payload,
                timeout=self.timeout,
            )
            response.raise_for_status()
            data: dict[str, Any] = response.json()
        except requests.RequestException as exc:
            raise QwenVlmError(f"Qwen VLM request failed: {exc}") from exc
        except ValueError as exc:
            raise QwenVlmError(f"Qwen VLM response was not valid JSON: {exc}") from exc
        text = _extract_message_text(data)
        if not text:
            raise QwenVlmError("Qwen VLM response did not contain readable text.")

        confidence = _extract_reported_confidence(text)
        return ModelReadingResult(text=text, confidence=confidence, raw=data)


def _prompt_for_device(device_type: DeviceType) -> str:
    device_hint = {
        DeviceType.THERMOGUN: "The image is a cropped LCD screen from a thermometer gun.",
        DeviceType.STANDARD_METER: "The image is a cropped screen from a reference temperature meter.",
        DeviceType.AUTO: "The image is a cropped instrument display that may show a temperature.",
    }[device_type]
    return (
        f"{device_hint} Read the main temperature value on the display. "
        'Return only compact JSON with keys "reading", "unit", "confidence", and "visible_text". '
        'Use Celsius as "unit" when the display is a temperature. '
        'Set "reading" to null and "confidence" to 0 if no readable temperature is visible.'
    )


def _extract_message_text(data: dict[str, Any]) -> str:
    choices = data.get("choices")
    if not isinstance(choices, list) or not choices:
        return ""
    first = choices[0]
    if not isinstance(first, dict):
        return ""
    message = first.get("message")
    if not isinstance(message, dict):
        return ""
    content = message.get("content")
    if isinstance(content, str):
        return content.strip()
    if isinstance(content, list):
        parts: list[str] = []
        for item in content:
            if isinstance(item, dict) and isinstance(item.get("text"), str):
                parts.append(item["text"])
        return "\n".join(parts).strip()
    return ""


def _extract_reported_confidence(text: str) -> float | None:
    import json

    cleaned = _strip_json_fence(text)
    try:
        data = json.loads(cleaned)
    except json.JSONDecodeError:
        return None
    confidence = data.get("confidence")
    if isinstance(confidence, (int, float)):
        return max(0.0, min(1.0, float(confidence)))
    return None


def _strip_json_fence(text: str) -> str:
    stripped = text.strip()
    if stripped.startswith("```"):
        lines = stripped.splitlines()
        if lines and lines[0].startswith("```"):
            lines = lines[1:]
        if lines and lines[-1].strip() == "```":
            lines = lines[:-1]
        return "\n".join(lines).strip()
    return stripped
