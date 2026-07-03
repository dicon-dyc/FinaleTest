"""Qwen 格式中转客户端（OpenAI 兼容 / DashScope 格式）。

POST {base_url}/v1/chat/completions
header: Authorization: Bearer <api_key>
"""
from __future__ import annotations

import httpx

from .base import LLMClient, Message


class QwenClient(LLMClient):
    async def chat(self, messages: list[Message], temperature: float = 0.2, **kwargs) -> str:
        payload = {
            "model": self.model,
            "temperature": temperature,
            "max_tokens": kwargs.get("max_tokens", self.max_tokens),
            "messages": [{"role": m.role, "content": m.content} for m in messages],
        }
        headers = {
            "Authorization": f"Bearer {self.api_key}",
            "Content-Type": "application/json",
        }
        url = f"{self.base_url}/v1/chat/completions"
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(url, json=payload, headers=headers)
            resp.raise_for_status()
            data = resp.json()
        choices = data.get("choices", [])
        if not choices:
            return ""
        return choices[0].get("message", {}).get("content", "").strip()
