"""The model behind the assistant: any OpenAI-compatible endpoint, a local Ollama by default."""

from __future__ import annotations

import os

import httpx


def env(name: str, default: str) -> str:
    return os.environ.get(name, "").strip() or default


BASE_URL = env("LLM_BASE_URL", "http://localhost:11434/v1")
MODEL = env("LLM_MODEL", "qwen2.5:7b-instruct")


class ChatModel:
    def __init__(self, model: str = MODEL):
        self.name = model

    def __call__(self, messages: list[dict], tools: list[dict]) -> dict:
        r = httpx.post(BASE_URL.rstrip("/") + "/chat/completions", timeout=180, headers={"Authorization": f"Bearer {env('LLM_API_KEY', 'none')}"},
                       json={"model": self.name, "messages": messages, "tools": tools, "temperature": 0, "seed": 7,
                             "max_tokens": 700})
        r.raise_for_status()
        return r.json()["choices"][0]["message"]
