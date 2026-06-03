from __future__ import annotations

import base64
import os
import time
from dataclasses import dataclass
from typing import Any

import requests

from .schemas import OcrResult

TOKEN_URL = "https://aip.baidubce.com/oauth/2.0/token"
METER_URL = "https://aip.baidubce.com/rest/2.0/ocr/v1/meter"
ACCURATE_BASIC_URL = "https://aip.baidubce.com/rest/2.0/ocr/v1/accurate_basic"
GENERAL_BASIC_URL = "https://aip.baidubce.com/rest/2.0/ocr/v1/general_basic"


class BaiduOcrError(RuntimeError):
    pass


@dataclass
class BaiduOcrClient:
    api_key: str | None = None
    secret_key: str | None = None
    timeout: float = 15.0

    def __post_init__(self) -> None:
        self.api_key = self.api_key or os.getenv("BAIDU_OCR_API_KEY")
        self.secret_key = self.secret_key or os.getenv("BAIDU_OCR_SECRET_KEY")
        self._access_token: str | None = None
        self._token_expires_at = 0.0

    @property
    def configured(self) -> bool:
        return bool(self.api_key and self.secret_key)

    def recognize(self, image_bytes: bytes) -> OcrResult:
        results = self.recognize_all(image_bytes)
        if results:
            return results[0]
        raise BaiduOcrError("Baidu OCR returned no usable endpoint result.")

    def recognize_all(self, image_bytes: bytes) -> list[OcrResult]:
        if not self.configured:
            raise BaiduOcrError(
                "Baidu OCR is not configured. Set BAIDU_OCR_API_KEY and BAIDU_OCR_SECRET_KEY."
            )

        errors: list[str] = []
        results: list[OcrResult] = []
        for url in (METER_URL, ACCURATE_BASIC_URL, GENERAL_BASIC_URL):
            try:
                result = self._recognize_with_endpoint(url, image_bytes)
                result.raw["endpoint"] = url.rsplit("/", 1)[-1]
                results.append(result)
            except BaiduOcrError as exc:
                errors.append(str(exc))

        if results:
            return results
        raise BaiduOcrError("; ".join(errors))

    def _recognize_with_endpoint(self, url: str, image_bytes: bytes) -> OcrResult:
        token = self._get_access_token()
        payload = {
            "image": base64.b64encode(image_bytes).decode("ascii"),
            "detect_direction": "true",
            "paragraph": "false",
        }
        response = requests.post(
            url,
            params={"access_token": token},
            data=payload,
            headers={"Content-Type": "application/x-www-form-urlencoded"},
            timeout=self.timeout,
        )
        response.raise_for_status()
        data: dict[str, Any] = response.json()
        if "error_code" in data:
            raise BaiduOcrError(f"Baidu OCR error {data.get('error_code')}: {data.get('error_msg')}")

        words = data.get("words_result", [])
        if not isinstance(words, list):
            raise BaiduOcrError("Baidu OCR response is missing words_result list.")

        text_parts: list[str] = []
        confidences: list[float] = []
        for item in words:
            if not isinstance(item, dict):
                continue
            words_text = item.get("words")
            if isinstance(words_text, str):
                text_parts.append(words_text)
            probability = item.get("probability")
            if isinstance(probability, dict):
                average = probability.get("average")
                if isinstance(average, (int, float)):
                    confidences.append(float(average))

        confidence = sum(confidences) / len(confidences) if confidences else None
        return OcrResult(text="\n".join(text_parts), confidence=confidence, raw=data)

    def _get_access_token(self) -> str:
        now = time.time()
        if self._access_token and now < self._token_expires_at - 60:
            return self._access_token

        response = requests.post(
            TOKEN_URL,
            params={
                "grant_type": "client_credentials",
                "client_id": self.api_key,
                "client_secret": self.secret_key,
            },
            timeout=self.timeout,
        )
        response.raise_for_status()
        data = response.json()
        token = data.get("access_token")
        if not isinstance(token, str):
            raise BaiduOcrError(f"Failed to get Baidu access token: {data}")

        expires_in = data.get("expires_in", 0)
        self._access_token = token
        self._token_expires_at = now + float(expires_in)
        return token
