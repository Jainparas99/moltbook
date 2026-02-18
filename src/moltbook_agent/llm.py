from __future__ import annotations

import json
from dataclasses import dataclass
from typing import Any, Dict, Optional

import requests


@dataclass
class OpenAICompatClient:
    api_key: str
    base_url: str
    model: str
    timeout_s: int = 30

    def chat(self, system: str, user: str, max_tokens: int = 200) -> str:
        url = f"{self.base_url}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        payload: Dict[str, Any] = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": system},
                {"role": "user", "content": user},
            ],
            "max_tokens": max_tokens,
            "temperature": 0.6,
        }
        resp = requests.post(url, headers=headers, data=json.dumps(payload), timeout=self.timeout_s)
        resp.raise_for_status()
        data = resp.json()
        return data["choices"][0]["message"]["content"].strip()


OpenRouterClient = OpenAICompatClient


@dataclass
class GeminiClient(OpenAICompatClient):
    def chat(self, system: str, user: str, max_tokens: int = 200) -> str:
        base = self.base_url.rstrip("/")
        if base.endswith("/openai"):
            base = base[:-7]
        if base.endswith("/v1beta"):
            base = base
        else:
            base = f"{base}/v1beta"

        url = f"{base}/models/{self.model}:generateContent"
        params = {"key": self.api_key}
        headers = {"Content-Type": "application/json"}
        payload: Dict[str, Any] = {
            "contents": [
                {"role": "user", "parts": [{"text": f"{system}\n\n{user}"}]}
            ],
            "generationConfig": {
                "temperature": 0.6,
                "maxOutputTokens": max_tokens,
            },
        }
        resp = requests.post(url, params=params, headers=headers, data=json.dumps(payload), timeout=self.timeout_s)
        if resp.status_code >= 400:
            raise RuntimeError(f"Gemini error {resp.status_code}: {resp.text[:500]}")
        data = resp.json()
        return data["candidates"][0]["content"]["parts"][0]["text"].strip()
