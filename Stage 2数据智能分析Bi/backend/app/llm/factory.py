"""LLM 客户端工厂 —— 按 config 中的 provider 路由。"""
from __future__ import annotations

from functools import lru_cache

from ..config import get_settings
from .anthropic_client import AnthropicClient
from .base import LLMClient
from .deepseek_client import DeepSeekClient
from .qwen_client import QwenClient

_REGISTRY = {
    "anthropic": AnthropicClient,
    "qwen": QwenClient,
    "deepseek": DeepSeekClient,
}


@lru_cache
def get_llm_client() -> LLMClient:
    cfg = get_settings().llm
    cls = _REGISTRY.get(cfg.provider.lower())
    if cls is None:
        raise ValueError(f"不支持的 LLM provider: {cfg.provider}，可选: {list(_REGISTRY)}")
    return cls(
        base_url=cfg.base_url,
        api_key=cfg.api_key,
        model=cfg.model,
        timeout=cfg.timeout,
        max_tokens=cfg.max_tokens,
    )
