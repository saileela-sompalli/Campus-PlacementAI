"""Hugging Face Inference Providers chat completions (OpenAI-compatible API)."""
from __future__ import annotations
import os, requests
from src.config import load_local_env

load_local_env()

API_URL = "https://router.huggingface.co/v1/chat/completions"
DEFAULT_MODEL = "Qwen/Qwen3.5-9B:deepinfra"


class HuggingFaceService:
    def __init__(self, token=None, model=None, timeout=30):
        self.token = token if token is not None else os.getenv("HF_TOKEN", "")
        self.model = model or os.getenv("HF_MODEL", DEFAULT_MODEL)
        self.timeout = timeout

    @property
    def configured(self): return bool(self.token)

    def complete(self, messages, tools=None):
        if not self.token:
            raise RuntimeError("Hugging Face is not configured. Add HF_TOKEN to your local .env file.")
        body = {"model": self.model, "messages": messages, "temperature": 0.2, "max_tokens": 700}
        if tools:
            body["tools"] = tools; body["tool_choice"] = "auto"
        try:
            response = requests.post(API_URL, headers={"Authorization": f"Bearer {self.token}",
                "Content-Type": "application/json"}, json=body, timeout=self.timeout)
        except requests.Timeout as e:
            raise RuntimeError("Hugging Face request timed out.") from e
        except requests.RequestException as e:
            raise RuntimeError(f"Hugging Face network error: {e.__class__.__name__}.") from e
        if response.status_code == 401: raise RuntimeError("Hugging Face rejected the token; verify HF_TOKEN and Inference Providers permission.")
        if response.status_code == 429: raise RuntimeError("Hugging Face rate limit reached; try again shortly.")
        if response.status_code >= 500: raise RuntimeError(f"Hugging Face provider unavailable (HTTP {response.status_code}).")
        if response.status_code >= 400: raise RuntimeError(f"Hugging Face request failed (HTTP {response.status_code}): {response.text[:250]}")
        try:
            payload = response.json()
            choices = payload.get("choices") or []
            return choices[0]["message"]
        except (ValueError, KeyError, IndexError, TypeError) as exc:
            raise RuntimeError("Hugging Face returned an unexpected response payload.") from exc
