# -*- coding: utf-8 -*-
"""
统一 OpenAI 兼容协议大模型客户端：
1. 零重型 SDK 依赖，直接基于 requests 支持文本与多模态图文请求；
2. 支持 SSE 流式增量回调与 threading.Event 即时中止；
3. 自动压缩大图以控制多模态 Token 与网络耗时，并对 HTTP/网络错误输出清晰中文诊断。
"""
from __future__ import annotations

import base64
import io
import json
import os
import threading
from typing import Any, Callable, Dict, List, Optional, Tuple

import requests
from PIL import Image

from desktop_app.ai.config_store import AiSettings


class AiClientError(RuntimeError):
    """AI 接口调用可预期异常，携带面向用户的清晰中文诊断文案。"""


def build_chat_completions_url(base_url: str) -> str:
    """将用户输入的 Base URL 规范化为标准 /chat/completions 接口地址。"""
    clean = (base_url or "").strip().rstrip("/")
    if not clean:
        raise AiClientError("请先在顶部模型配置中填写 API Base URL。")
    if clean.endswith("/chat/completions"):
        return clean
    return f"{clean}/chat/completions"


def encode_image_to_data_url(image_path: str, max_side: int = 1440) -> str:
    """将本地图片等比缩放并编码为 OpenAI Vision 兼容的 base64 Data URL。"""
    if not image_path or not os.path.isfile(image_path):
        raise AiClientError(f"图片文件不存在：{image_path}")

    with Image.open(image_path) as img:
        rgb = img.convert("RGB")
        w, h = rgb.size
        longest = max(w, h)
        if longest > max_side and longest > 0:
            scale = max_side / float(longest)
            rgb = rgb.resize((max(1, int(w * scale)), max(1, int(h * scale))), Image.Resampling.LANCZOS)

        buf = io.BytesIO()
        rgb.save(buf, format="JPEG", quality=85, optimize=True)
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        return f"data:image/jpeg;base64,{b64}"


def build_user_message(text: str, image_paths: Optional[List[str]] = None) -> Dict[str, Any]:
    """构造纯文本或图文混合 user 消息体。"""
    valid_images = [p for p in (image_paths or []) if p and os.path.isfile(p)]
    if not valid_images:
        return {"role": "user", "content": text}

    parts: List[Dict[str, Any]] = [{"type": "text", "text": text}]
    for img_path in valid_images[:4]:
        data_url = encode_image_to_data_url(img_path)
        parts.append({
            "type": "image_url",
            "image_url": {"url": data_url},
        })
    return {"role": "user", "content": parts}


def _build_headers(settings: AiSettings) -> Dict[str, str]:
    headers = {
        "Content-Type": "application/json",
        "Accept": "text/event-stream, application/json",
    }
    api_key = (settings.api_key or "").strip()
    if api_key:
        headers["Authorization"] = f"Bearer {api_key}"
    return headers


def _format_http_error(resp: requests.Response) -> str:
    """将常见模型接口 HTTP 错误码翻译为易懂排查提示。"""
    code = resp.status_code
    detail = ""
    try:
        err_json = resp.json()
        if isinstance(err_json, dict):
            err_obj = err_json.get("error")
            if isinstance(err_obj, dict):
                detail = str(err_obj.get("message") or err_obj.get("code") or "")
            else:
                detail = str(err_json.get("message") or err_json.get("detail") or "")
    except Exception:
        detail = (resp.text or "")[:240].strip()

    hint_map = {
        400: "请求参数被拒（请检查模型名称是否正确，或当前模型是否支持图片输入）",
        401: "鉴权失败（API Key 无效或未填写）",
        403: "无权访问该模型或账号余额/权限受限",
        404: "接口地址或模型名不存在（请确认 Base URL 是否需要带 /v1）",
        429: "触发限流或配额不足，请稍后重试",
        500: "模型服务端内部错误",
        502: "模型网关上游异常",
        503: "模型服务暂不可用或繁忙",
    }
    prefix = hint_map.get(code, f"模型接口返回异常状态码 HTTP {code}")
    return f"{prefix}\n详细信息：{detail}" if detail else prefix


def _extract_delta_text(chunk_obj: Dict[str, Any]) -> str:
    """兼容标准 OpenAI delta.content 与部分推理模型返回结构，提取增量文本。"""
    choices = chunk_obj.get("choices")
    if not isinstance(choices, list) or not choices:
        return ""
    first = choices[0]
    if not isinstance(first, dict):
        return ""

    delta = first.get("delta")
    if isinstance(delta, dict):
        content = delta.get("content")
        if isinstance(content, str):
            return content
        if isinstance(content, list):
            return "".join(
                str(part.get("text", ""))
                for part in content
                if isinstance(part, dict)
            )
    message = first.get("message")
    if isinstance(message, dict):
        content = message.get("content")
        if isinstance(content, str):
            return content
    return ""


def stream_chat_completion(
    settings: AiSettings,
    system_prompt: str,
    user_text: str,
    image_paths: Optional[List[str]] = None,
    on_chunk: Optional[Callable[[str], None]] = None,
    cancel_event: Optional[threading.Event] = None,
    max_tokens: int = 4096,
) -> str:
    """
    发起流式对话请求并实时回调输出片段，返回完整合并后的回复文本。
    若 cancel_event 在过程中被置位，立即关闭连接并返回已生成的部分内容。
    """
    valid_images = [p for p in (image_paths or []) if p and os.path.isfile(p)]
    model = settings.resolve_model(need_vision=bool(valid_images))
    if not model:
        raise AiClientError("请先在顶部模型配置中填写模型名称（例如 qwen-plus / deepseek-chat）。")

    url = build_chat_completions_url(settings.base_url)
    payload: Dict[str, Any] = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            build_user_message(user_text, valid_images),
        ],
        "temperature": float(settings.temperature),
        "max_tokens": int(max_tokens),
        "stream": True,
    }

    timeout_tuple = (15, max(15, int(settings.timeout_sec)))
    chunks: List[str] = []

    try:
        with requests.post(
            url,
            headers=_build_headers(settings),
            json=payload,
            stream=True,
            timeout=timeout_tuple,
        ) as resp:
            if resp.status_code != 200:
                raise AiClientError(_format_http_error(resp))

            content_type = (resp.headers.get("Content-Type") or "").lower()
            if "application/json" in content_type and "text/event-stream" not in content_type:
                data = resp.json()
                text = _extract_delta_text(data)
                if text:
                    chunks.append(text)
                    if on_chunk:
                        on_chunk(text)
                return "".join(chunks)

            resp.encoding = "utf-8"
            for raw_line in resp.iter_lines(decode_unicode=True):
                if cancel_event is not None and cancel_event.is_set():
                    break
                if not raw_line:
                    continue
                line = raw_line.strip()
                if not line.startswith("data:"):
                    continue
                data_str = line[5:].strip()
                if not data_str or data_str == "[DONE]":
                    if data_str == "[DONE]":
                        break
                    continue
                try:
                    chunk_obj = json.loads(data_str)
                except json.JSONDecodeError:
                    continue
                delta_text = _extract_delta_text(chunk_obj)
                if delta_text:
                    chunks.append(delta_text)
                    if on_chunk:
                        on_chunk(delta_text)
    except AiClientError:
        raise
    except requests.exceptions.Timeout as exc:
        raise AiClientError(f"请求模型超时（>{settings.timeout_sec}s），请检查网络代理或调大超时时间：{exc}") from exc
    except requests.exceptions.ConnectionError as exc:
        raise AiClientError(f"无法连接到模型接口（{url}），请检查 Base URL、本地服务状态或网络代理：{exc}") from exc
    except requests.exceptions.RequestException as exc:
        raise AiClientError(f"调用模型接口发生网络异常：{exc}") from exc

    return "".join(chunks)


def _extract_model_ids_from_payload(payload: Any) -> List[str]:
    """兼容 OpenAI /models ({data:[{id}]})、Ollama ({models:[{name}]}) 及纯列表响应，提取去重排序后的模型 ID。"""
    raw_items: List[Any] = []
    if isinstance(payload, dict):
        if isinstance(payload.get("data"), list):
            raw_items = payload["data"]
        elif isinstance(payload.get("models"), list):
            raw_items = payload["models"]
    elif isinstance(payload, list):
        raw_items = payload

    seen = set()
    result: List[str] = []
    for item in raw_items:
        mid = ""
        if isinstance(item, str):
            mid = item.strip()
        elif isinstance(item, dict):
            mid = str(item.get("id") or item.get("name") or item.get("model") or "").strip()
        if mid and mid not in seen:
            seen.add(mid)
            result.append(mid)
    result.sort()
    return result


def fetch_available_models(settings: AiSettings) -> Tuple[bool, List[str], str, str]:
    """
    从当前 OpenAI 兼容网关动态拉取可用模型列表。
    自动兼容用户输入不含 /v1 的根地址（如 http://127.0.0.1:3425）：
    依次探测 {base_url}/models 与 {base_url}/v1/models。
    返回 (是否成功, 模型 ID 列表, 规范化后的 Base URL, 简体中文提示文案)。
    """
    clean_base = (settings.base_url or "").strip().rstrip("/")
    if not clean_base:
        return False, [], "", "请先填写 API Base URL。"
    if clean_base.endswith("/chat/completions"):
        clean_base = clean_base[: -len("/chat/completions")].rstrip("/")

    candidates: List[Tuple[str, str]] = [(f"{clean_base}/models", clean_base)]
    if not clean_base.endswith("/v1") and "/v1/" not in clean_base:
        candidates.append((f"{clean_base}/v1/models", f"{clean_base}/v1"))

    headers = _build_headers(settings)
    headers["Accept"] = "application/json"
    last_err = ""

    for models_url, norm_base in candidates:
        try:
            resp = requests.get(models_url, headers=headers, timeout=(8, 15))
            if resp.status_code == 200:
                try:
                    data = resp.json()
                except Exception:
                    last_err = f"接口 {models_url} 返回的不是合法 JSON。"
                    continue
                models = _extract_model_ids_from_payload(data)
                if models:
                    fixed_note = (
                        f"（已自动补全 Base URL 为 {norm_base}）" if norm_base != clean_base else ""
                    )
                    return True, models, norm_base, f"成功拉取 {len(models)} 个可用模型{fixed_note}。"
                last_err = f"接口 {models_url} 响应正常，但返回的模型列表为空。"
            elif resp.status_code == 404:
                last_err = _format_http_error(resp)
                continue
            else:
                return False, [], clean_base, _format_http_error(resp)
        except requests.exceptions.Timeout:
            return False, [], clean_base, f"拉取模型超时（15s），请检查接口 {models_url} 是否可达。"
        except requests.exceptions.ConnectionError as exc:
            return False, [], clean_base, f"无法连接到 {models_url}：{exc}"
        except Exception as exc:
            last_err = f"拉取模型异常：{exc}"

    return False, [], clean_base, last_err or "未能从接口获取到可用模型列表，可直接在下拉框中手动输入模型名。"


def test_ai_connection(settings: AiSettings) -> Tuple[bool, str]:
    """轻量测试模型配置连通性，返回 (是否成功, 简体中文反馈文案)。"""
    model = settings.resolve_model(need_vision=False)
    if not model:
        return False, "请先填写文本模型名称。"
    try:
        url = build_chat_completions_url(settings.base_url)
    except AiClientError as exc:
        return False, str(exc)

    payload = {
        "model": model,
        "messages": [{"role": "user", "content": "请只回复 OK"}],
        "max_tokens": 16,
        "temperature": 0.0,
        "stream": False,
    }
    try:
        resp = requests.post(
            url,
            headers=_build_headers(settings),
            json=payload,
            timeout=(10, 20),
        )
        if resp.status_code != 200:
            return False, _format_http_error(resp)
        data = resp.json()
        reply = _extract_delta_text(data).strip()
        return True, f"连接成功！模型 [{model}] 响应正常：{reply or 'OK'}"
    except requests.exceptions.Timeout:
        return False, "连接超时（20s），请检查网络代理或 Base URL。"
    except requests.exceptions.ConnectionError as exc:
        return False, f"无法连接到 {url}：{exc}"
    except Exception as exc:
        return False, f"连通性测试异常：{exc}"

