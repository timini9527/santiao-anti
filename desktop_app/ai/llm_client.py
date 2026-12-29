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


# 对话请求连接超时（秒）与隐式防死链读超时兜底（秒）：
# 日常等待时长完全交由上游模型/网关决定，仅保留 30 分钟工程兜底避免 TCP 半开死链永久挂起
CHAT_CONNECT_TIMEOUT_SEC = 15
CHAT_READ_GUARD_TIMEOUT_SEC = 1800


def build_chat_completions_url(base_url: str) -> str:
    """将用户输入的 Base URL 规范化为标准 /chat/completions 接口地址。"""
    clean = (base_url or "").strip().rstrip("/")
    if not clean:
        raise AiClientError("请先在顶部模型配置中填写 API Base URL。")
    if clean.endswith("/chat/completions"):
        return clean
    return f"{clean}/chat/completions"


def build_chat_url_candidates(base_url: str) -> List[str]:
    """生成 /chat/completions 候选地址：始终优先按用户原地址直连，仅遇 404/HTML 时回退补全 /v1。"""
    clean = (base_url or "").strip().rstrip("/")
    if not clean:
        raise AiClientError("请先在顶部模型配置中填写 API Base URL。")
    if clean.endswith("/chat/completions"):
        return [clean]
    if clean.endswith("/v1") or "/v1/" in clean:
        return [f"{clean}/chat/completions"]
    return [f"{clean}/chat/completions", f"{clean}/v1/chat/completions"]


def encode_image_to_data_url(image_path: str, max_side: int = 1440, quality: int = 85) -> str:
    """将本地图片等比缩放并编码为 OpenAI Vision 兼容的 base64 Data URL。"""
    if not image_path or not os.path.isfile(image_path):
        raise AiClientError(f"图片文件不存在：{image_path}")

    with Image.open(image_path) as img:
        if img.mode in ("RGBA", "LA") or (img.mode == "P" and "transparency" in img.info):
            rgba = img.convert("RGBA")
            white_bg = Image.new("RGB", rgba.size, (255, 255, 255))
            white_bg.paste(rgba, mask=rgba.getchannel("A"))
            rgb = white_bg
        else:
            rgb = img.convert("RGB")
        w, h = rgb.size
        longest = max(w, h)
        if longest > max_side and longest > 0:
            scale = max_side / float(longest)
            rgb = rgb.resize((max(1, int(w * scale)), max(1, int(h * scale))), Image.Resampling.LANCZOS)

        buf = io.BytesIO()
        rgb.save(buf, format="JPEG", quality=quality, optimize=True)
        b64 = base64.b64encode(buf.getvalue()).decode("ascii")
        return f"data:image/jpeg;base64,{b64}"


def build_user_message(text: str, image_paths: Optional[List[str]] = None) -> Dict[str, Any]:
    """构造纯文本或图文混合 user 消息体（不限制图片张数，按张数自适应压缩以兼顾清晰度与请求体积）。"""
    valid_images = [p for p in (image_paths or []) if p and os.path.isfile(p)]
    if not valid_images:
        return {"role": "user", "content": text}

    count = len(valid_images)
    if count <= 3:
        max_side, quality = 1280, 82
    elif count <= 7:
        max_side, quality = 1024, 78
    elif count <= 12:
        max_side, quality = 832, 72
    else:
        max_side, quality = 720, 68

    parts: List[Dict[str, Any]] = [{"type": "text", "text": text}]
    for img_path in valid_images:
        data_url = encode_image_to_data_url(img_path, max_side=max_side, quality=quality)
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


def _extract_inline_error(obj: Any) -> str:
    """提取 HTTP 200 SSE/JSON 响应体内嵌的 error 错误信息（兼容 OneAPI / NewAPI / 代理网关）。"""
    if not isinstance(obj, dict):
        return ""
    err = obj.get("error")
    if isinstance(err, dict):
        msg = str(err.get("message") or err.get("detail") or err.get("code") or "").strip()
        return msg or json.dumps(err, ensure_ascii=False)[:240]
    if isinstance(err, str) and err.strip():
        return err.strip()
    if obj.get("object") == "error" and obj.get("message"):
        return str(obj.get("message")).strip()
    return ""


def _extract_content_field(val: Any) -> str:
    if isinstance(val, str):
        return val
    if isinstance(val, list):
        parts: List[str] = []
        for part in val:
            if isinstance(part, str):
                parts.append(part)
            elif isinstance(part, dict):
                txt = part.get("text") or part.get("content") or ""
                if isinstance(txt, str):
                    parts.append(txt)
        return "".join(parts)
    return ""


def _extract_delta_text(chunk_obj: Dict[str, Any]) -> str:
    """兼容标准 OpenAI delta.content、delta.text、非流式 message.content 与 Responses output_text。"""
    if not isinstance(chunk_obj, dict):
        return ""
    choices = chunk_obj.get("choices")
    if isinstance(choices, list) and choices:
        first = choices[0]
        if isinstance(first, dict):
            delta = first.get("delta")
            if isinstance(delta, dict):
                txt = _extract_content_field(delta.get("content"))
                if txt:
                    return txt
                if isinstance(delta.get("text"), str) and delta["text"]:
                    return delta["text"]
            message = first.get("message")
            if isinstance(message, dict):
                txt = _extract_content_field(message.get("content"))
                if txt:
                    return txt
            if isinstance(first.get("text"), str) and first["text"]:
                return first["text"]
    if isinstance(chunk_obj.get("output_text"), str) and chunk_obj["output_text"]:
        return chunk_obj["output_text"]
    return ""


def _extract_reasoning_text(chunk_obj: Dict[str, Any]) -> str:
    """检测深度思考模型（DeepSeek-R1 / V4 等）是否输出了 reasoning_content。"""
    if not isinstance(chunk_obj, dict):
        return ""
    choices = chunk_obj.get("choices")
    if not isinstance(choices, list) or not choices or not isinstance(choices[0], dict):
        return ""
    first = choices[0]
    for container_key in ("delta", "message"):
        box = first.get(container_key)
        if isinstance(box, dict):
            rc = box.get("reasoning_content") or box.get("reasoning")
            if isinstance(rc, str) and rc:
                return rc
    return ""


def _execute_chat_request(
    url: str,
    headers: Dict[str, str],
    payload: Dict[str, Any],
    timeout_tuple: Tuple[int, int],
    on_chunk: Optional[Callable[[str], None]],
    cancel_event: Optional[threading.Event],
) -> Tuple[str, str, str, int, str]:
    """
    执行单次对话请求（流式或非流式），返回:
    (正文内容, 思考过程文本, Content-Type, HTTP状态码, 原始非SSE响应前240字摘要)。
    """
    chunks: List[str] = []
    reasoning_chunks: List[str] = []
    raw_preview_lines: List[str] = []

    with requests.post(
        url,
        headers=headers,
        json=payload,
        stream=bool(payload.get("stream", True)),
        timeout=timeout_tuple,
    ) as resp:
        status_code = resp.status_code
        content_type = (resp.headers.get("Content-Type") or "").lower()
        if status_code != 200:
            raise AiClientError(_format_http_error(resp))

        if not payload.get("stream", True) or (
            "application/json" in content_type and "text/event-stream" not in content_type
        ):
            raw_body = resp.text or ""
            try:
                data = resp.json()
            except Exception:
                return "", "", content_type, status_code, raw_body[:240].strip()
            inline_err = _extract_inline_error(data)
            if inline_err:
                raise AiClientError(f"模型接口返回业务错误：{inline_err}")
            text = _extract_delta_text(data)
            rc = _extract_reasoning_text(data)
            if text:
                chunks.append(text)
                if on_chunk:
                    on_chunk(text)
            if rc:
                reasoning_chunks.append(rc)
            return "".join(chunks), "".join(reasoning_chunks), content_type, status_code, raw_body[:240].strip()

        resp.encoding = "utf-8"
        saw_sse = False
        for raw_line in resp.iter_lines(decode_unicode=True):
            if cancel_event is not None and cancel_event.is_set():
                break
            if not raw_line:
                continue
            line = raw_line.strip()
            if len(raw_preview_lines) < 8:
                raw_preview_lines.append(line)
            if not line.startswith("data:"):
                continue
            saw_sse = True
            data_str = line[5:].strip()
            if not data_str or data_str == "[DONE]":
                if data_str == "[DONE]":
                    break
                continue
            try:
                chunk_obj = json.loads(data_str)
            except json.JSONDecodeError:
                continue
            inline_err = _extract_inline_error(chunk_obj)
            if inline_err:
                raise AiClientError(f"模型流式响应返回错误：{inline_err}")
            delta_text = _extract_delta_text(chunk_obj)
            if delta_text:
                chunks.append(delta_text)
                if on_chunk:
                    on_chunk(delta_text)
            rc = _extract_reasoning_text(chunk_obj)
            if rc:
                reasoning_chunks.append(rc)

        raw_preview = "\n".join(raw_preview_lines).strip()
        # 兼容部分代理网关虽然带 stream=True，但实际直接返回一整段 JSON 且未设 application/json 头
        if not saw_sse and raw_preview.startswith("{"):
            try:
                data = json.loads(raw_preview)
                inline_err = _extract_inline_error(data)
                if inline_err:
                    raise AiClientError(f"模型接口返回错误：{inline_err}")
                text = _extract_delta_text(data)
                if text:
                    chunks.append(text)
                    if on_chunk:
                        on_chunk(text)
                rc = _extract_reasoning_text(data)
                if rc:
                    reasoning_chunks.append(rc)
            except AiClientError:
                raise
            except Exception:
                pass

        return "".join(chunks), "".join(reasoning_chunks), content_type, status_code, raw_preview[:240]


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
    自动兼容不含 /v1 的本地网关根地址、非流式 JSON 降级，以及内嵌错误与空响应诊断。
    """
    valid_images = [p for p in (image_paths or []) if p and os.path.isfile(p)]
    model = settings.resolve_model(need_vision=bool(valid_images))
    if not model:
        raise AiClientError("请先在顶部模型配置中填写模型名称（例如 qwen-plus / deepseek-chat）。")

    url_candidates = build_chat_url_candidates(settings.base_url)
    base_payload: Dict[str, Any] = {
        "model": model,
        "messages": [
            {"role": "system", "content": system_prompt},
            build_user_message(user_text, valid_images),
        ],
        "temperature": float(settings.temperature),
        "max_tokens": int(max_tokens),
        "stream": True,
    }
    headers = _build_headers(settings)
    # 读超时不设业务限流，交由上游网关/模型决定（底层保留 15s 建连与 30 分钟防死链兜底）
    timeout_tuple = (CHAT_CONNECT_TIMEOUT_SEC, CHAT_READ_GUARD_TIMEOUT_SEC)

    last_diag = ""
    last_http_err: Optional[AiClientError] = None
    last_reasoning = ""

    for idx, url in enumerate(url_candidates):
        if cancel_event is not None and cancel_event.is_set():
            return ""
        try:
            text, reasoning, ctype, status_code, preview = _execute_chat_request(
                url=url,
                headers=headers,
                payload=dict(base_payload, stream=True),
                timeout_tuple=timeout_tuple,
                on_chunk=on_chunk,
                cancel_event=cancel_event,
            )
            if text.strip():
                return text
            if cancel_event is not None and cancel_event.is_set():
                return text
            if reasoning.strip():
                last_reasoning = reasoning

            # 若返回 HTML（常见于缺少 /v1 命中前端页面），直接尝试下一个候选地址
            is_html = "text/html" in ctype or preview.lstrip().lower().startswith(("<!doctype", "<html"))
            if is_html and idx + 1 < len(url_candidates):
                last_diag = f"地址 {url} 返回了网页 HTML（疑似缺少 /v1），已尝试下一候选地址"
                continue

            # 部分本地代理对 stream=True 支持不完整，非 HTML 空响应时自动降级重试一次非流式请求
            if not is_html:
                non_stream_headers = dict(headers)
                non_stream_headers["Accept"] = "application/json"
                text2, reasoning2, ctype2, status2, preview2 = _execute_chat_request(
                    url=url,
                    headers=non_stream_headers,
                    payload=dict(base_payload, stream=False),
                    timeout_tuple=timeout_tuple,
                    on_chunk=on_chunk,
                    cancel_event=cancel_event,
                )
                if text2.strip():
                    return text2
                if reasoning2.strip():
                    last_reasoning = reasoning2
                last_diag = f"URL={url} | HTTP {status2} | Content-Type={ctype2 or '未知'} | 响应片段: {preview2 or '(空响应)'}"
            else:
                last_diag = f"URL={url} | HTTP {status_code} | Content-Type={ctype or '未知'} | 响应片段: {preview or '(空响应)'}"
        except AiClientError as exc:
            last_http_err = exc
            if idx + 1 < len(url_candidates) and ("404" in str(exc) or "不存在" in str(exc)):
                continue
            raise
        except requests.exceptions.Timeout as exc:
            img_tip = (
                f"\n💡 当前附带了 {len(valid_images)} 张图片，可检查上游网关响应状态或适当精简非关键截图后重试。"
                if valid_images
                else "\n💡 请检查上游模型服务或本地代理网关响应状态后重试。"
            )
            raise AiClientError(
                f"请求模型超时（模型：{model}），上游长时间未返回响应：{exc}{img_tip}"
            ) from exc
        except requests.exceptions.ConnectionError as exc:
            raise AiClientError(f"无法连接到模型接口（{url}），请检查 Base URL、本地服务状态或网络代理：{exc}") from exc
        except requests.exceptions.RequestException as exc:
            raise AiClientError(f"调用模型接口发生网络异常：{exc}") from exc

    if cancel_event is not None and cancel_event.is_set():
        return ""
    if last_reasoning.strip():
        raise AiClientError(
            f"模型 [{model}] 仅返回了思考过程（reasoning_content），未输出最终正文内容。\n"
            f"请确认网关是否正确转发该模型的 content 字段，或切换为非思考模型重试。\n思考片段：{last_reasoning[:220]}"
        )
    if last_http_err is not None:
        raise last_http_err
    raise AiClientError(
        f"模型 [{model}] 返回空内容，未能生成结果。\n"
        f"请检查顶部 API Base URL 是否需要补全 `/v1`（例如 `http://127.0.0.1:3425/v1`），或点击「测试连通」排查。\n"
        f"诊断详情：{last_diag or '服务端返回 0 字符'}"
    )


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
    """轻量测试模型配置连通性（自动探测含/不含 /v1 地址），返回 (是否成功, 简体中文反馈文案)。"""
    model = settings.resolve_model(need_vision=False)
    if not model:
        return False, "请先填写文本模型名称。"
    try:
        candidates = build_chat_url_candidates(settings.base_url)
    except AiClientError as exc:
        return False, str(exc)

    payload = {
        "model": model,
        "messages": [{"role": "user", "content": "请只回复 OK"}],
        "max_tokens": 16,
        "temperature": 0.0,
        "stream": False,
    }
    headers = _build_headers(settings)
    headers["Accept"] = "application/json"
    last_err = ""
    for idx, url in enumerate(candidates):
        try:
            resp = requests.post(url, headers=headers, json=payload, timeout=(10, 20))
            if resp.status_code != 200:
                last_err = _format_http_error(resp)
                if resp.status_code == 404 and idx + 1 < len(candidates):
                    continue
                return False, last_err
            try:
                data = resp.json()
            except Exception:
                last_err = f"接口 {url} 返回了非 JSON 内容（疑似缺少 /v1）：{(resp.text or '')[:120].strip()}"
                if idx + 1 < len(candidates):
                    continue
                return False, last_err
            inline_err = _extract_inline_error(data)
            if inline_err:
                return False, f"模型接口返回错误：{inline_err}"
            reply = _extract_delta_text(data).strip() or _extract_reasoning_text(data).strip()
            if not reply:
                return False, f"接口 {url} 返回 HTTP 200 但正文为空，请检查模型名 [{model}] 是否有效。"
            return True, f"连接成功！模型 [{model}] 响应正常：{reply}"
        except requests.exceptions.Timeout:
            return False, "连接超时（20s），请检查网络代理或 Base URL。"
        except requests.exceptions.ConnectionError as exc:
            return False, f"无法连接到 {url}：{exc}"
        except Exception as exc:
            last_err = f"连通性测试异常：{exc}"
    return False, last_err or "连通性测试失败，请检查 Base URL 与 API Key。"

