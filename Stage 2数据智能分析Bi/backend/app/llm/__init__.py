"""LLM 中转抽象层 —— 统一接口，按 provider 路由到不同中转格式。"""
from .base import LLMClient, Message
from .factory import get_llm_client

__all__ = ["LLMClient", "Message", "get_llm_client"]
