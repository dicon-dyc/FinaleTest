"""LLM 客户端抽象基类。

所有 provider 适配器实现统一的 chat() 接口，业务层无感知具体格式。
默认走 Anthropic 消息格式，同时兼容 Qwen / DeepSeek。
"""
from __future__ import annotations

import abc
from dataclasses import dataclass
from typing import Any


@dataclass
class Message:
    role: str  # "system" | "user" | "assistant"
    content: str


class LLMClient(abc.ABC):
    """统一的 LLM 调用接口。url / api_key / model 来自 config.yaml。"""

    def __init__(self, base_url: str, api_key: str, model: str, timeout: int = 60, max_tokens: int = 2048):
        self.base_url = base_url.rstrip("/")
        self.api_key = api_key
        self.model = model
        self.timeout = timeout
        self.max_tokens = max_tokens

    @abc.abstractmethod
    async def chat(self, messages: list[Message], temperature: float = 0.2, **kwargs: Any) -> str:
        """发送消息列表，返回纯文本回复。"""
        raise NotImplementedError

    async def ask(self, system: str, user: str, temperature: float = 0.2) -> str:
        """便捷封装：单轮 system+user 提问。"""
        msgs = []
        if system:
            msgs.append(Message("system", system))
        msgs.append(Message("user", user))
        return await self.chat(msgs, temperature=temperature)
