"""Anthropic 格式中转客户端（默认）。

兼容 Anthropic Messages API 格式的中转站：
POST {base_url}/v1/messages
header: x-api-key, anthropic-version: 2023-06-01
"""
from __future__ import annotations

import httpx

from .base import LLMClient, Message


class AnthropicClient(LLMClient):
    async def chat(self, messages: list[Message], temperature: float = 0.2, **kwargs) -> str:
        system_text = " ".join(m.content for m in messages if m.role == "system")
        convo = [{"role": m.role, "content": m.content} for m in messages if m.role != "system"]

        payload = {
            "model": self.model,
            "max_tokens": kwargs.get("max_tokens", self.max_tokens),
            "temperature": temperature,
            "messages": convo,
        }
        if system_text:
            payload["system"] = system_text

        headers = {
            "x-api-key": self.api_key,
            "anthropic-version": "2023-06-01",
            "content-type": "application/json",
        }
        url = f"{self.base_url}/v1/messages"
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            resp = await client.post(url, json=payload, headers=headers)
            resp.raise_for_status()
            data = resp.json()
        # Anthropic 响应：content 是 [{type:text, text:...}] 列表
        blocks = data.get("content", [])
        return "".join(b.get("text", "") for b in blocks if b.get("type") == "text").strip()
