"""
Fudan University - CS50020.01 Artificial Intelligence
Project 3: Multi-Agent Werewolf Simulation (CAMEL-based)

File: config.py

Author: DISC Lab
Year: 2025

LLM backend configuration.
"""

from __future__ import annotations

import os
from typing import Dict, Any

from camel.types import ModelPlatformType, ModelType
from camel.configs import ChatGPTConfig


# ==========================
# 1. API Key & Base URL
# ==========================

# 推荐从环境变量读取：
#   export OPENAI_API_KEY="sk-xxx"
#   export OPENAI_API_BASE_URL="https://api.openai.com/v1" 
OPENAI_API_KEY: str = os.getenv("OPENAI_API_KEY", "")

# 如果你用官方 OpenAI，保持默认即可；
# 如果你用代理 / OpenRouter / one-api 等，在环境变量或者这里改掉即可。
OPENAI_API_BASE_URL: str = os.getenv(
    "OPENAI_API_BASE_URL", "https://api.openai.com/v1"
)


# ==========================
# 2. 模型平台 & 类型
# ==========================

# 对于官方 OpenAI：
MODEL_PLATFORM: ModelPlatformType = ModelPlatformType.OPENAI
# MODEL_TYPE: ModelType = ModelType.GPT_4O
MODEL_TYPE: str = os.getenv("MODEL_TYPE", "qwen3-max")

# ==========================
# 3. 提供给 ModelFactory 的参数
# ==========================

def get_model_kwargs(temperature: float = 1.0) -> Dict[str, Any]:
    """
    返回一套可以直接喂给 ModelFactory.create(...) 的 kwargs。

    用法示例（在 camel_agent.py 中）：
        from config import get_model_kwargs
        from camel.models import ModelFactory

        model_kwargs = get_model_kwargs(temperature=0.2)
        model = ModelFactory.create(**model_kwargs)
    """
    cfg = ChatGPTConfig(temperature=temperature, max_tokens=4096).as_dict()

    kwargs: Dict[str, Any] = {
        "model_platform": MODEL_PLATFORM,
        "model_type": MODEL_TYPE,
        "model_config_dict": cfg,
    }

    # 如果你通过环境变量提供了 key / base_url，就一起传给 ModelFactory
    # CAMEL 的 ModelFactory.create 支持 api_key / url 参数。 [oai_citation:0‡GitHub](https://github.com/camel-ai/camel/issues/3334?utm_source=chatgpt.com)
    if OPENAI_API_KEY:
        kwargs["api_key"] = OPENAI_API_KEY
    if OPENAI_API_BASE_URL:
        kwargs["url"] = OPENAI_API_BASE_URL

    return kwargs