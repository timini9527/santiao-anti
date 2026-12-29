# -*- coding: utf-8 -*-
"""
AI 助手模型配置与本机密钥隔离存储模块：
1. 非敏感配置（供应商预设、Base URL、文本/视觉模型名、超时与温度）保存在 desktop_settings.json；
2. API Key 严格隔离存储于本机用户目录 ~/SantiaoAutoTest/ai_secret.json，绝不写入项目仓库或打包目录。
"""
from __future__ import annotations

import json
import os
from dataclasses import dataclass, field
from typing import Any, Dict, List

from desktop_app.config import desktop_config

AI_SECRET_DIR = os.path.join(os.path.expanduser("~"), "SantiaoAutoTest")
AI_SECRET_FILE = os.path.join(AI_SECRET_DIR, "ai_secret.json")

AI_PROVIDER_PRESETS: List[Dict[str, Any]] = [
    {
        "id": "deepseek",
        "label": "DeepSeek 官方",
        "base_url": "https://api.deepseek.com/v1",
        "text_model": "deepseek-chat",
        "vision_model": "",
        "text_models": ["deepseek-chat", "deepseek-reasoner"],
        "vision_models": [],
        "hint": "DeepSeek 文本性价比极高；如需看截图/操作真机，可在视觉模型栏填兼容多模态网关或切通义千问。",
    },
    {
        "id": "qwen",
        "label": "通义千问 (阿里云百炼)",
        "base_url": "https://dashscope.aliyuncs.com/compatible-mode/v1",
        "text_model": "qwen-plus",
        "vision_model": "qwen-vl-max",
        "text_models": ["qwen-plus", "qwen-max", "qwen-turbo", "qwen-long"],
        "vision_models": ["qwen-vl-max", "qwen-vl-plus", "qwen2.5-vl-72b-instruct"],
        "hint": "原生同时支持文本与看图（qwen-vl-max），适合国内直连。",
    },
    {
        "id": "openai",
        "label": "OpenAI 官方",
        "base_url": "https://api.openai.com/v1",
        "text_model": "gpt-4o-mini",
        "vision_model": "gpt-4o",
        "text_models": ["gpt-4o-mini", "gpt-4o", "gpt-4.1", "gpt-4.1-mini"],
        "vision_models": ["gpt-4o", "gpt-4o-mini", "gpt-4.1"],
        "hint": "标准 OpenAI 接口，支持文本与视觉多模态。",
    },
    {
        "id": "custom",
        "label": "自定义 OpenAI 兼容网关",
        "base_url": "",
        "text_model": "",
        "vision_model": "",
        "text_models": [],
        "vision_models": [],
        "hint": "支持 OneAPI / NewAPI / LiteLLM / 公司内网兼容 /v1/chat/completions 的任意网关，填好 Base URL 后可点击【拉取模型】自动获取列表。",
    },
]


@dataclass
class AiSettings:
    """AI 模型运行时配置实体"""

    provider: str = "qwen"
    base_url: str = "https://dashscope.aliyuncs.com/compatible-mode/v1"
    text_model: str = "qwen-plus"
    vision_model: str = "qwen-vl-max"
    api_key: str = ""
    timeout_sec: int = 90
    temperature: float = 0.2
    cached_models: List[str] = field(default_factory=list)

    def resolve_model(self, need_vision: bool = False) -> str:
        """按是否包含图片输入选择最终模型名，视觉模型未单独填写时自动回退文本模型。"""
        if need_vision and self.vision_model.strip():
            return self.vision_model.strip()
        return self.text_model.strip() or self.vision_model.strip()


def get_provider_preset(provider_id: str) -> Dict[str, Any]:
    """根据供应商 ID 获取预设信息，未命中时回退自定义网关预设。"""
    for item in AI_PROVIDER_PRESETS:
        if item["id"] == provider_id:
            return item
    return AI_PROVIDER_PRESETS[-1]


def _load_secret_map() -> Dict[str, str]:
    """从本机用户目录安全读取按 provider 分组保存的 API Key 映射。"""
    if not os.path.exists(AI_SECRET_FILE):
        return {}
    try:
        with open(AI_SECRET_FILE, "r", encoding="utf-8") as f:
            raw = json.load(f)
        if isinstance(raw, dict):
            return {str(k): str(v) for k, v in raw.items() if isinstance(v, str)}
    except Exception:
        pass
    return {}


def _save_secret_map(secret_map: Dict[str, str]) -> None:
    """将 API Key 映射写入本机用户目录，避免写入项目仓库造成密钥泄漏。"""
    os.makedirs(AI_SECRET_DIR, exist_ok=True)
    with open(AI_SECRET_FILE, "w", encoding="utf-8") as f:
        json.dump(secret_map, f, ensure_ascii=False, indent=2)
    if os.name != "nt":
        try:
            os.chmod(AI_SECRET_FILE, 0o600)
        except Exception:
            pass


def load_ai_settings() -> AiSettings:
    """加载合并后的 AI 配置（非敏感项来自 desktop_settings.json，密钥来自本机独立密钥文件）。"""
    sec: Dict[str, Any] = desktop_config.get_section("ai") or {}
    provider = str(sec.get("provider") or "qwen").strip()
    preset = get_provider_preset(provider)

    base_url = str(sec.get("base_url") or preset.get("base_url") or "").strip()
    text_model = str(sec.get("text_model") or preset.get("text_model") or "").strip()
    vision_model = str(
        sec.get("vision_model") if "vision_model" in sec else preset.get("vision_model", "")
    ).strip()

    try:
        timeout_sec = max(15, min(300, int(sec.get("timeout_sec", 90))))
    except Exception:
        timeout_sec = 90
    try:
        temperature = max(0.0, min(1.5, float(sec.get("temperature", 0.2))))
    except Exception:
        temperature = 0.2

    secret_map = _load_secret_map()
    api_key = secret_map.get(provider, "") or secret_map.get("default", "")
    raw_cached = sec.get("cached_models")
    cached_models = [str(m).strip() for m in raw_cached if str(m).strip()] if isinstance(raw_cached, list) else []

    return AiSettings(
        provider=provider,
        base_url=base_url,
        text_model=text_model,
        vision_model=vision_model,
        api_key=api_key,
        timeout_sec=timeout_sec,
        temperature=temperature,
        cached_models=cached_models,
    )


def load_provider_api_key(provider: str) -> str:
    """读取指定供应商已保存的本机 API Key。"""
    secret_map = _load_secret_map()
    return secret_map.get(provider, "")


def save_ai_settings(settings: AiSettings) -> None:
    """持久化保存 AI 非敏感配置及本机隔离 API Key。"""
    desktop_config.set("ai", "provider", settings.provider.strip())
    desktop_config.set("ai", "base_url", settings.base_url.strip())
    desktop_config.set("ai", "text_model", settings.text_model.strip())
    desktop_config.set("ai", "vision_model", settings.vision_model.strip())
    desktop_config.set("ai", "timeout_sec", int(settings.timeout_sec))
    desktop_config.set("ai", "temperature", float(settings.temperature))
    desktop_config.set("ai", "cached_models", [str(m).strip() for m in settings.cached_models if str(m).strip()])

    secret_map = _load_secret_map()
    secret_map[settings.provider.strip()] = settings.api_key.strip()
    secret_map["default"] = settings.api_key.strip()
    _save_secret_map(secret_map)


def reset_ai_settings() -> AiSettings:
    """将 AI 参数配置一键重置为出厂默认值，并清空本机隔离保存的 API Key 与模型缓存。"""
    default_settings = AiSettings()
    desktop_config.set("ai", "provider", default_settings.provider)
    desktop_config.set("ai", "base_url", default_settings.base_url)
    desktop_config.set("ai", "text_model", default_settings.text_model)
    desktop_config.set("ai", "vision_model", default_settings.vision_model)
    desktop_config.set("ai", "timeout_sec", default_settings.timeout_sec)
    desktop_config.set("ai", "temperature", default_settings.temperature)
    desktop_config.set("ai", "cached_models", [])
    _save_secret_map({})
    return default_settings

