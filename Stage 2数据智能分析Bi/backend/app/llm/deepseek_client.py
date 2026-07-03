"""DeepSeek 格式中转客户端（OpenAI 兼容格式）。

POST {base_url}/chat/completions  （DeepSeek 官方路径无 /v1 前缀，中转站常见两种，做兼容）
"""
from __future__ import annotations

import httpx

from .base import LLMClient, Message


class DeepSeekClient(LLMClient):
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
        async with httpx.AsyncClient(timeout=self.timeout) as client:
            # 兼容两种中转路径
            for url in (f"{self.base_url}/chat/completions", f"{self.base_url}/v1/chat/completions"):
                try:
                    resp = await client.post(url, json=payload, headers=headers)
                    if resp.status_code == 404:
                        continue
                    resp.raise_for_status()
                    data = resp.json()
                    choices = data.get("choices", [])
                    if choices:
                        return choices[0].get("message", {}).get("content", "").strip()
                    return ""
                except httpx.HTTPStatusError:
                    if "/v1/" in url:
                        raise
                    continue
        return ""
