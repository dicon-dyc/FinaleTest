"""配置加载 —— 从 config.yaml 读取，代码不硬编码 url/key。"""
from __future__ import annotations

import os
from functools import lru_cache
from typing import List

import yaml
from pydantic import BaseModel, Field


class LLMConfig(BaseModel):
    provider: str = "anthropic"
    base_url: str = ""
    api_key: str = ""
    model: str = ""
    timeout: int = 60
    max_tokens: int = 2048


class DatabaseConfig(BaseModel):
    path: str = "data.db"


class ServerConfig(BaseModel):
    host: str = "127.0.0.1"
    port: int = 8000
    cors_origins: List[str] = Field(default_factory=list)


class Settings(BaseModel):
    llm: LLMConfig = Field(default_factory=LLMConfig)
    database: DatabaseConfig = Field(default_factory=DatabaseConfig)
    server: ServerConfig = Field(default_factory=ServerConfig)

    @property
    def db_path(self) -> str:
        p = self.database.path
        if not os.path.isabs(p):
            p = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), p)
        return p


def _load_raw() -> dict:
    backend_dir = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    cfg_path = os.path.join(backend_dir, "config.yaml")
    if not os.path.exists(cfg_path):
        cfg_path = os.path.join(backend_dir, "config.example.yaml")
    with open(cfg_path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f) or {}


@lru_cache
def get_settings() -> Settings:
    return Settings(**_load_raw())


def reload_settings() -> Settings:
    get_settings.cache_clear()
    return get_settings()
