# -*- coding: utf-8 -*-
"""三条 IM 多会话并发客户端与高并发压测引擎（工业级多端统一实现）
======================================================
核心定位：
  为自研三条 IM 提供统一的高性能消息发送引擎。
  全面支持：
    1. 单目标压测：向特定好友（如 A0110）进行单条验证与百万级极限压测；
    2. 多会话并发/广播：同时向界面中多个活跃会话（单聊、群聊混合）并行发送消息；
    3. 动态会话感知：支持从客户端底层数据库自动扫描当前主页会话列表（自适应抓取）；
    4. 百万级多会话流式压测：轮询调度并发打向图中各个会话，测试会话列表排序与并发性能。

设计原则与工程约束：
  1. 免 UI 交互：严禁使用 Appium、UIAutomator2 点击元素，杜绝界面渲染与动画耗时；
  2. 免 ADB 模拟：严禁使用 adb shell input 模拟按键，杜绝跨进程输入法抖动；
  3. 原生协议直通：单聊（chatType=1）、群聊（chatType=2）自动按协议分发路由；
  4. 真机活动长连接复用（AppRuntimeBridge）：
     直连设备上三条 App 已与网关保持活动 TCP 握手与心跳认证的 WebSocketManager 单例，
     直接调用底层协议管理器 sendTextMessage，100% 确保服务端网关实时路由；
  5. 生产者-消费者流式队列引擎：内存常驻 < 25MB，彻底杜绝 OOM。

依赖项：
  pip install frida frida-tools requests websockets
"""

import argparse
import asyncio
import concurrent.futures
import csv
from dataclasses import dataclass
from enum import IntEnum
import json
import os
from pathlib import Path
import re
import socket
import sqlite3
import subprocess
import sys
import threading
import time
from typing import Any, Callable, Dict, Iterable, List, Optional, Set, Tuple, Union

import requests

# 动态确保项目根目录在 sys.path 中，以便直接运行脚本并复用框架现有模块
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from utils.file_reader.data_loader import find_file, load_csv_data, load_yaml_data

# Frida 延迟加载缓存（避免仅执行配置/会话发现或在未安装 Frida 环境导入时直接崩溃）
_FRIDA_MOD: Optional[Any] = None
_FRIDA_TOOLS_MOD: Optional[Any] = None


def _require_frida() -> Any:
    """按需延迟导入 frida，缺失时给出明确安装指引。"""
    global _FRIDA_MOD
    if _FRIDA_MOD is None:
        try:
            import frida as _frida_mod

            _FRIDA_MOD = _frida_mod
        except ImportError as exc:
            raise RuntimeError("未检测到 frida 依赖，请先执行: pip install frida frida-tools") from exc
    return _FRIDA_MOD


def _require_frida_tools() -> Any:
    """按需延迟导入 frida_tools（Frida 17+ 加载 java.js 桥接库使用）。"""
    global _FRIDA_TOOLS_MOD
    if _FRIDA_TOOLS_MOD is None:
        try:
            import frida_tools as _frida_tools_mod

            _FRIDA_TOOLS_MOD = _frida_tools_mod
        except ImportError as exc:
            raise RuntimeError("未检测到 frida-tools 依赖，请先执行: pip install frida-tools") from exc
    return _FRIDA_TOOLS_MOD


# ---------------------------------------------------------------------------
# 0. 数据驱动：基于 data_loader 的真实消息文件语料池（支持多文件按需缓存）
# ---------------------------------------------------------------------------
_CORPUS_CACHE: Dict[Tuple[str, bool, bool], List[str]] = {}
_CORPUS_TEXT_KEYS: Tuple[str, ...] = ("context", "content", "message", "text", "payload")


def _extract_row_text(row: Any, include_case_id: bool = True) -> str:
    """从单条数据记录中提取消息原文（默认保留 case_id 前缀），过滤空值与 NUL 字符。"""
    if isinstance(row, str):
        return row.replace("\x00", "").strip()
    if not isinstance(row, dict):
        return ""

    raw_text: Any = None
    for key in _CORPUS_TEXT_KEYS:
        val = row.get(key)
        if val is not None and str(val).strip() and str(val).strip().lower() != "nan":
            raw_text = val
            break
    if raw_text is None:
        return ""

    clean_text = str(raw_text).replace("\x00", "").strip()
    if not clean_text:
        return ""

    if include_case_id:
        case_id = row.get("case_id")
        if case_id is not None and str(case_id).strip():
            return f"{str(case_id).strip()}:{clean_text}"
    return clean_text


def _read_xlsx_records_stdlib(xlsx_path: Path) -> List[Dict[str, str]]:
    """零第三方依赖解析 .xlsx 首张工作表为字典列表（兼容打包版排除 pandas/openpyxl 场景）。"""
    import xml.etree.ElementTree as ET
    import zipfile

    with zipfile.ZipFile(xlsx_path, "r") as zf:
        shared_strings: List[str] = []
        if "xl/sharedStrings.xml" in zf.namelist():
            ss_root = ET.fromstring(zf.read("xl/sharedStrings.xml"))
            for si in ss_root.iter():
                if si.tag.endswith("}si") or si.tag == "si":
                    parts = [
                        t.text or ""
                        for t in si.iter()
                        if t.tag.endswith("}t") or t.tag == "t"
                    ]
                    shared_strings.append("".join(parts))

        sheet_name = "xl/worksheets/sheet1.xml"
        if sheet_name not in zf.namelist():
            sheet_candidates = sorted(
                n for n in zf.namelist()
                if n.startswith("xl/worksheets/sheet") and n.endswith(".xml")
            )
            if not sheet_candidates:
                return []
            sheet_name = sheet_candidates[0]

        sheet_root = ET.fromstring(zf.read(sheet_name))

    def _col_to_idx(ref: str, fallback: int) -> int:
        m = re.match(r"([A-Za-z]+)", ref or "")
        if not m:
            return fallback
        idx = 0
        for ch in m.group(1).upper():
            idx = idx * 26 + (ord(ch) - 64)
        return idx - 1

    rows: List[List[str]] = []
    for row_el in sheet_root.iter():
        if not (row_el.tag.endswith("}row") or row_el.tag == "row"):
            continue
        cells: Dict[int, str] = {}
        seq_idx = 0
        for c_el in row_el:
            if not (c_el.tag.endswith("}c") or c_el.tag == "c"):
                continue
            col_idx = _col_to_idx(c_el.attrib.get("r", ""), seq_idx)
            seq_idx = col_idx + 1
            ctype = c_el.attrib.get("t", "")
            val = ""
            if ctype == "inlineStr":
                val = "".join(
                    t.text or ""
                    for t in c_el.iter()
                    if t.tag.endswith("}t") or t.tag == "t"
                )
            else:
                v_el = next((ch for ch in c_el if ch.tag.endswith("}v") or ch.tag == "v"), None)
                if v_el is not None and v_el.text is not None:
                    if ctype == "s":
                        try:
                            val = shared_strings[int(v_el.text)]
                        except (ValueError, IndexError):
                            val = v_el.text
                    else:
                        val = v_el.text
            cells[col_idx] = val
        if cells:
            max_c = max(cells.keys()) + 1
            row_vals = [cells.get(i, "") for i in range(max_c)]
            if any(v.strip() for v in row_vals):
                rows.append(row_vals)

    if len(rows) < 2:
        return []
    headers = [h.strip() for h in rows[0]]
    records: List[Dict[str, str]] = []
    for r in rows[1:]:
        rec: Dict[str, str] = {}
        for idx, key in enumerate(headers):
            if key:
                rec[key] = r[idx] if idx < len(r) else ""
        if rec:
            records.append(rec)
    return records


def _load_raw_corpus_items(file_name: str) -> List[Any]:
    """按文件后缀自适应读取消息文件原始记录，优先复用项目 data_loader。"""
    path_obj = Path(file_name)
    suffix = path_obj.suffix.lower()

    resolved = path_obj if (path_obj.is_absolute() or path_obj.exists()) else find_file(file_name)
    if resolved is None:
        raise FileNotFoundError(f"未找到消息文件: {file_name}")

    if suffix == ".csv":
        if path_obj.is_absolute() or path_obj.exists():
            with open(resolved, "r", encoding="utf-8-sig") as f:
                return list(csv.DictReader(f))
        return load_csv_data(file_name)

    if suffix == ".xlsx":
        return _read_xlsx_records_stdlib(Path(resolved))

    if suffix == ".xls":
        try:
            import pandas as pd

            return pd.read_excel(resolved).to_dict("records")
        except ImportError as exc:
            raise RuntimeError("当前环境未安装旧版 .xls 解析库，请先将语料文件另存为 .xlsx 或 .csv 格式") from exc

    if suffix in (".yaml", ".yml"):
        data = load_yaml_data(file_name)
        return data if isinstance(data, list) else []

    with open(resolved, "r", encoding="utf-8-sig") as f:
        return f.read().splitlines()


def get_chat_message_corpus(
    file_name: str = "chat/chat_messages.csv",
    *,
    include_case_id: bool = True,
    deduplicate: bool = False,
) -> List[str]:
    """加载并缓存指定消息文件中的消息内容列表。

    默认提取文件中的 case_id 与正文内容（形如 case_id:context），不再叠加额外的人工序号前缀，
    支持 .csv / .xlsx / .txt / .yaml 格式并按参数维度隔离缓存。

    Args:
        file_name: 消息文件路径（相对 data/ 或绝对路径），默认 'chat/chat_messages.csv'
        include_case_id: 是否前置保留 case_id（默认 True，格式为 case_id:原文）
        deduplicate: 是否去重（默认 False，保留文件原始顺序与分布）
    Returns:
        List[str]: 解析提取出的消息列表。
    """
    cache_key = (file_name, include_case_id, deduplicate)
    cached = _CORPUS_CACHE.get(cache_key)
    if cached:
        return cached

    try:
        raw_items = _load_raw_corpus_items(file_name)
        messages: List[str] = []
        seen: Optional[Set[str]] = set() if deduplicate else None
        for row in raw_items:
            clean_text = _extract_row_text(row, include_case_id=include_case_id)
            if not clean_text:
                continue
            if seen is not None:
                if clean_text in seen:
                    continue
                seen.add(clean_text)
            messages.append(clean_text)

        if messages:
            _CORPUS_CACHE[cache_key] = messages
            print(f"📚 [语料加载] 已加载消息文件 {file_name} | 有效消息: {len(messages):,} 条")
            return messages
        raise ValueError(f"消息文件 {file_name} 中未解析到任何有效正文内容")
    except Exception as e:
        print(f"⚠️ [数据驱动] 加载消息文件 {file_name} 失败: {e}，将采用备用样本")

    fallback = ["三条 IM 自动化高并发测试消息通道连接正常"]
    _CORPUS_CACHE[cache_key] = fallback
    return fallback


# ---------------------------------------------------------------------------
# 1. 协议枚举与会话目标模型
# ---------------------------------------------------------------------------
class ChatType(IntEnum):
    """聊天会话类型枚举（与三条 IM 协议底层严格对齐）"""
    SYSTEM = 0            # 系统通知
    SINGLE = 1            # 单聊 (私聊)
    GROUP = 2             # 群聊 (多播)
    CUSTOMER_SERVICE = 3  # 客服消息


@dataclass(frozen=True)
class SessionTarget:
    """多会话压测目标实体"""
    name: str                             # 会话展示名称（如 "测试群001", "A0110"）
    chat_type: Union[int, ChatType] = ChatType.SINGLE  # 1 为单聊，2 为群聊
    to_cust_id: str = "0"                 # 接收方 CustID（单聊填目标用户 CustID，群聊填 "0"）
    chat_id: str = "0"                    # 会话 ID（单聊填 "0"，群聊填群真实 GroupID）
    is_top: bool = False                  # 是否置顶会话
    is_muted: bool = False                # 是否免打扰


# 批次元素：(会话目标, 文本内容)
BatchItem = Tuple[SessionTarget, str]


# ---------------------------------------------------------------------------
# 2. 真机底层长连接协议桥接驱动 (AppRuntimeBridge)
# ---------------------------------------------------------------------------
_GADGET_REMOTE_PORT: int = 27042


def _pick_free_local_port() -> int:
    """向操作系统申请一个本机空闲 TCP 端口，避免多台真机 Gadget 转发端口冲突。"""
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as sock:
        sock.bind(("127.0.0.1", 0))
        return int(sock.getsockname()[1])


def _release_gadget_forward(device_id: str, local_port: Optional[int]) -> None:
    """清理指定设备建立的 ADB Gadget 端口转发。"""
    if not local_port:
        return
    try:
        subprocess.run(
            ["adb", "-s", device_id, "forward", "--remove", f"tcp:{local_port}"],
            capture_output=True,
            timeout=2.0,
        )
    except Exception:
        pass


def _is_device_adb_root(device_id: str, try_enable: bool = False) -> bool:
    """检查目标设备当前 adb shell 是否拥有真正的 Root (uid=0) 权限。"""
    def _check_uid0() -> bool:
        try:
            res = subprocess.run(
                ["adb", "-s", device_id, "shell", "id"],
                capture_output=True,
                text=True,
                errors="replace",
                timeout=3.0,
            )
            return res.returncode == 0 and "uid=0(" in (res.stdout or "")
        except Exception:
            return False

    if _check_uid0():
        return True
    if not try_enable:
        return False
    try:
        subprocess.run(["adb", "-s", device_id, "root"], capture_output=True, timeout=3.0)
        time.sleep(0.3)
    except Exception:
        return False
    return _check_uid0()


def _kill_non_root_frida_server(device_id: str) -> bool:
    """清理未 Root 设备上残留的非 Root frida-server 进程，释放被占用的 27042 端口。"""
    try:
        ps_res = subprocess.run(
            ["adb", "-s", device_id, "shell", "ps -A"],
            capture_output=True,
            text=True,
            errors="replace",
            timeout=3.0,
        )
        pids: List[str] = []
        for line in (ps_res.stdout or "").splitlines():
            if "frida-server" in line:
                parts = line.split()
                if len(parts) >= 2 and parts[1].isdigit():
                    pids.append(parts[1])
        if not pids:
            return False
        kill_cmd = f"pkill -9 -f frida-server 2>/dev/null; kill -9 {' '.join(pids)} 2>/dev/null || true"
        subprocess.run(
            ["adb", "-s", device_id, "shell", kill_cmd],
            capture_output=True,
            timeout=3.0,
        )
        time.sleep(0.3)
        return True
    except Exception:
        return False


def _attach_via_frida_gadget(
    device_id: str,
    remote_port: int = _GADGET_REMOTE_PORT,
) -> Tuple[Any, int]:
    """免 Root 真机 Frida Gadget 降级连接：建立 ADB 端口转发并附加到进程内 Gadget。"""
    frida_mod = _require_frida()
    local_port = _pick_free_local_port()
    fwd = subprocess.run(
        ["adb", "-s", device_id, "forward", f"tcp:{local_port}", f"tcp:{remote_port}"],
        capture_output=True,
        text=True,
        errors="replace",
        timeout=4.0,
    )
    if fwd.returncode != 0:
        raise RuntimeError(f"ADB Gadget 端口转发失败: {fwd.stderr or fwd.stdout}")
    try:
        remote_dev = frida_mod.get_device_manager().add_remote_device(f"127.0.0.1:{local_port}")
        try:
            session = remote_dev.attach("Gadget")
        except Exception:
            procs = remote_dev.enumerate_processes()
            if not procs:
                raise
            session = remote_dev.attach(procs[0].pid)
        return session, local_port
    except Exception:
        _release_gadget_forward(device_id, local_port)
        raise


class AppRuntimeBridge:
    """真机进程内活动协议长连接桥接驱动
    通过轻量级微秒 RPC 桥，直连真机运行时中已与长连接网关保持活动 TCP 握手与心跳认证的
    WebSocketManager 单例。
    优势：
      - 彻底绕过外部未授权拦截；
      - 自动完成底层消息封包、seq 递增、时间戳及异或校验和；
      - 纯协议层直接投递入 Netty Channel，单机吞吐达数千 QPS。
    """

    # 注入到 App 运行时的微秒级发送桥接脚本（通用支持单聊与群聊）
    _BRIDGE_JS = """
    var WebSocketMgr = null;
    var SocketClientPendingField = null;
    var _MapCls = null;
    var _skipSendDbWrite = false;
    var _origNetworkLogEnabled = null;
    var _sendTextArity = 0;

    // 极速免落库热旁路状态（零 .implementation Hook，彻底规避 Frida 17 + Android 12~17 ART 闪退）
    // 内嵌 1492 字节纯 Java DEX（min-api 26，由 javac --release 8 + d8 --release 编译）：
    //   1. com.santiao.bench.NoopPrepareSend(Object result) implements kotlin.jvm.functions.Function3
    //      -> invoke(a, b, c) 直接返回预置空 AtMetadata，跳过 ReliableSocketBinding.freeze 查库校验同时保留 MessageExt 编码
    //   2. com.santiao.bench.NoopSendStatusListener(Object unit) implements com.network.lib.socket.IMessageSendStatusListener
    //      -> onMessageSendStatus / onMessageSendFailed 直接返回 Unit.INSTANCE，跳过 ACK 写库与重试协程
    var _NOOP_STUBS_DEX_B64 =
        'ZGV4CjAzOAA3DL4cNbyBbmEnHEUL82FJ6iSSJZqMf97UBQAAcAAAAHhWNBIAAAAAAAAAADQFAAAWAAAAcAAAAAoAAADIAAAABQAAAPAAAAAC' +
        'AAAALAEAAAYAAAA8AQAAAgAAAGwBAAAoBAAArAEAAIoCAACSAgAAmAIAAJ8CAADUAgAA/AIAADQDAABZAwAAhQMAAJkDAACtAwAAzwMAAPED' +
        'AAAHBAAAJAQAACcEAAArBAAAMwQAAEgEAABdBAAAZQQAAGsEAAADAAAABAAAAAUAAAAGAAAABwAAAAgAAAAJAAAACgAAAAsAAAAOAAAAAQAA' +
        'AAUAAABgAgAAAQAAAAUAAABsAgAAAgAAAAUAAAB4AgAADgAAAAkAAAAAAAAADwAAAAkAAACEAgAAAwAFABMAAAAEAAUAFAAAAAMABAAAAAAA' +
        'AwABABAAAAAEAAQAAAAAAAQAAgARAAAABAAAABIAAAAFAAMAAAAAAAMAAAARAAAABQAAAFACAAAMAAAAAAAAAA0FAAAAAAAABAAAABEAAAAF' +
        'AAAAWAIAAA0AAAAAAAAAHQUAAAAAAAAEAAQAAAAAACwCAAADAAAAVAEAABEBAAACAAIAAQAAADMCAAAGAAAAcBAFAAAAWwEAAA4ABQAFAAAA' +
        'AAA5AgAAAwAAAFQBAQARAQAABAAEAAAAAABBAgAAAwAAAFQBAQARAQAAAgACAAEAAABIAgAABgAAAHAQBQAAAFsBAQAOAAoDAAAADgAFAQAOP' +
        'AARBAAAAAAOAA0DAAAADgAIAQAOPAAAAAEAAAAIAAAAAQAAAAAAAAADAAAAAQACAAcAAAADAAAABQAFAAUAAAAEAAAABgAGAAYABwABAAAAB' +
        'QAGPGluaXQ+AARMTExMAAVMTExMTAAzTGNvbS9uZXR3b3JrL2xpYi9zb2NrZXQvSU1lc3NhZ2VTZW5kU3RhdHVzTGlzdGVuZXI7ACZMY29tL2' +
        '5ldHdvcmsvbGliL3NvY2tldC9JbUJhc2VNZXNzYWdlOwA2TGNvbS9uZXR3b3JrL2xpYi9zb2NrZXQvbWVzc2FnZWhlbHAvTXNnVGFsa1NlbmR' +
        'TdGF0dXM7ACNMY29tL3NhbnRpYW8vYmVuY2gvTm9vcFByZXBhcmVTZW5kOwAqTGNvbS9zYW50aWFvL2JlbmNoL05vb3BTZW5kU3RhdHVzTGlz' +
        'dGVuZXI7ABJMamF2YS9sYW5nL09iamVjdDsAEkxqYXZhL2xhbmcvU3RyaW5nOwAgTGtvdGxpbi9jb3JvdXRpbmVzL0NvbnRpbnVhdGlvbjsAI' +
        'Exrb3RsaW4vanZtL2Z1bmN0aW9ucy9GdW5jdGlvbjM7ABROb29wUHJlcGFyZVNlbmQuamF2YQAbTm9vcFNlbmRTdGF0dXNMaXN0ZW5lci5qYX' +
        'ZhAAFWAAJWTAAGaW52b2tlABNvbk1lc3NhZ2VTZW5kRmFpbGVkABNvbk1lc3NhZ2VTZW5kU3RhdHVzAAZyZXN1bHQABHVuaXQAnwF+fkQ4eyJ' +
        'iYWNrZW5kIjoiZGV4IiwiY29tcGlsYXRpb24tbW9kZSI6InJlbGVhc2UiLCJoYXMtY2hlY2tzdW1zIjpmYWxzZSwibWluLWFwaSI6MjYsInNo' +
        'YS0xIjoiYTdhZDE4YTcwNDYwYjc5OWQwNDgyZTQ5N2MxMDlhNzViZjdmOTFkZSIsInZlcnNpb24iOiI4LjEwLjktZGV2In0AAAEBAQASAIGAB' +
        'MQDAQGsAwABAQIBEgKBgASQBAMB4AMBAfgDAAAADQAAAAAAAAABAAAAAAAAAAEAAAAWAAAAcAAAAAIAAAAKAAAAyAAAAAMAAAAFAAAA8AAAAA' +
        'QAAAACAAAALAEAAAUAAAAGAAAAPAEAAAYAAAACAAAAbAEAAAEgAAAFAAAArAEAAAMgAAAFAAAALAIAAAEQAAAGAAAAUAIAAAIgAAAWAAAAigI' +
        'AAAAgAAACAAAADQUAAAAQAAABAAAANAUAAA==';

    var _noopStubLoader = null;
    var _noopPrepareSend = null;
    var _noopPrepareSendChecked = false;
    var _noopSendStatusListener = null;
    var _savedDressUpValid = false;
    var _savedDressUpProvider = null;
    var _savedSensitiveValid = false;
    var _savedSensitiveListener = null;
    var _savedReliablePrepares = [];
    var _savedAckTargets = [];

    function _detectSendTextArity() {
        if (_sendTextArity > 0 || !WebSocketMgr || !WebSocketMgr.sendTextMessage) {
            return _sendTextArity;
        }
        try {
            var ovs = WebSocketMgr.sendTextMessage.overloads;
            for (var oi = 0; oi < ovs.length; oi++) {
                var n = ovs[oi].argumentTypes.length;
                if (n === 11 || n === 12) {
                    _sendTextArity = n;
                    break;
                }
            }
        } catch (e) {}
        if (_sendTextArity === 0) {
            _sendTextArity = 12;
        }
        return _sendTextArity;
    }

    function _newSingleArgInstance(clsObj, argObj) {
        var Collections = Java.use('java.util.Collections');
        var ctor = clsObj.getDeclaredConstructors()[0];
        ctor.setAccessible(true);
        var singleton = Collections.singletonList(argObj);
        var argsArr = singleton.toArray.overload().call(singleton);
        return Java.retain(ctor.newInstance(argsArr));
    }

    function _ensureNoopStubs() {
        if (!_noopStubLoader && WebSocketMgr) {
            try {
                var Base64 = Java.use('android.util.Base64');
                var ByteBuffer = Java.use('java.nio.ByteBuffer');
                var InMemoryDexClassLoader = Java.use('dalvik.system.InMemoryDexClassLoader');
                var appLoader = WebSocketMgr.getClass().getClassLoader();
                var dexBytes = Base64.decode.overload('java.lang.String', 'int').call(Base64, _NOOP_STUBS_DEX_B64, 0);
                var dexBuf = ByteBuffer.wrap.overload('[B').call(ByteBuffer, dexBytes);
                _noopStubLoader = Java.retain(
                    InMemoryDexClassLoader.$new.overload('java.nio.ByteBuffer', 'java.lang.ClassLoader').call(
                        InMemoryDexClassLoader, dexBuf, appLoader
                    )
                );
            } catch (eLoader) {
                console.log("[Bridge] 加载纯 Java 内存 Stub DEX 异常: " + eLoader.toString());
            }
        }
        if (!_noopPrepareSend && !_noopPrepareSendChecked && _noopStubLoader) {
            _noopPrepareSendChecked = true;
            var hasReliableBinding = false;
            try {
                Java.use('com.network.lib.socket.ReliableSocketBinding');
                hasReliableBinding = true;
            } catch (_noRsb) {}

            if (hasReliableBinding) {
                var AtMetadata = null;
                try {
                    AtMetadata = Java.use('com.network.lib.message.AtMetadata');
                } catch (_noAt) {
                    console.log("[Bridge] 当前 App 版本未包含 AtMetadata，跳过 reliableFreeze 旁路");
                }
                if (AtMetadata) {
                    try {
                        var Collections = Java.use('java.util.Collections');
                        var emptyAt = AtMetadata.$new.overload('boolean', 'java.util.Collection').call(
                            AtMetadata, false, Collections.emptyList()
                        );
                        var prepCls = _noopStubLoader.loadClass('com.santiao.bench.NoopPrepareSend');
                        _noopPrepareSend = _newSingleArgInstance(prepCls, emptyAt);
                    } catch (ePrep) {
                        console.log("[Bridge] 初始化 NoopPrepareSend 异常: " + ePrep.toString());
                    }
                }
            }
        }
        if (!_noopSendStatusListener && _noopStubLoader) {
            try {
                var UnitCls = Java.use('kotlin.Unit');
                var ackCls = _noopStubLoader.loadClass('com.santiao.bench.NoopSendStatusListener');
                _noopSendStatusListener = _newSingleArgInstance(ackCls, UnitCls.INSTANCE.value);
            } catch (eAck) {
                console.log("[Bridge] 初始化 NoopSendStatusListener 异常: " + eAck.toString());
            }
        }
    }

    function _collectReliableBindings(sc) {
        var list = [];
        if (!sc) return list;
        var scCls = Java.use('com.network.lib.socket.SocketClient');
        try {
            var rbField = scCls.class.getDeclaredField('reliableBinding');
            rbField.setAccessible(true);
            var rb = rbField.get(sc);
            if (rb) list.push(rb);
        } catch (_e1) {}
        try {
            var chField = scCls.class.getDeclaredField('channel');
            chField.setAccessible(true);
            var chRaw = chField.get(sc);
            var keyField = scCls.class.getDeclaredField('reliableChannelKey');
            keyField.setAccessible(true);
            var keyRaw = keyField.get(sc);
            if (chRaw && keyRaw) {
                var ch = Java.cast(chRaw, Java.use('io.netty.channel.Channel'));
                var key = Java.cast(keyRaw, Java.use('io.netty.util.AttributeKey'));
                var attr = ch.attr(key);
                var rb2 = attr ? attr.get() : null;
                if (rb2) {
                    var dup = false;
                    for (var k = 0; k < list.length; k++) {
                        if (list[k].equals(rb2)) {
                            dup = true;
                            break;
                        }
                    }
                    if (!dup) list.push(rb2);
                }
            }
        } catch (_e2) {}
        return list;
    }

    function applySkipDbBypass(enable) {
        Java.perform(function() {
            _ensurePendingField();
            var sc = (WebSocketMgr && WebSocketMgr.socketClient) ? WebSocketMgr.socketClient.value : null;

            if (enable) {
                _ensureNoopStubs();
                var activeTags = ['prepareNotified'];

                // 1. 旁路气泡装扮 Protobuf 反射（UserDressUpProvider.provider == null 时 inject 直接原样返回）
                try {
                    var dressCls = Java.use('com.network.lib.socket.sendMessage.UserDressUpProvider');
                    var provField = dressCls.class.getDeclaredField('provider');
                    provField.setAccessible(true);
                    if (!_savedDressUpValid) {
                        var curProv = provField.get(null);
                        _savedDressUpProvider = curProv ? Java.retain(curProv) : null;
                        _savedDressUpValid = true;
                    }
                    provField.set(null, null);
                    activeTags.push('dressUp');
                } catch (e1) {
                    console.log("[Bridge] 装扮字段旁路跳过: " + e1.toString());
                }

                // 2. 旁路敏感词评估（WebSocketManager.sensitiveRemindCheckListener == null 时直接发原文）
                try {
                    var wsmCls = Java.use('com.network.lib.socket.WebSocketManager');
                    var sensField = wsmCls.class.getDeclaredField('sensitiveRemindCheckListener');
                    sensField.setAccessible(true);
                    if (!_savedSensitiveValid) {
                        var curSens = sensField.get(null);
                        _savedSensitiveListener = curSens ? Java.retain(curSens) : null;
                        _savedSensitiveValid = true;
                    }
                    sensField.set(null, null);
                    activeTags.push('sensitive');
                } catch (e2) {
                    console.log("[Bridge] 敏感词字段旁路跳过: " + e2.toString());
                }

                // 3. 旁路新版可靠发送落库强校验（原地替换 ReliableSocketBinding.prepareSend 为纯 Java Stub）
                //    保留原 ReliableSocketBinding 实例、sendOwner 与 MessageExtCodec 协议编码，仅跳过本地查库
                if (sc && _noopPrepareSend) {
                    try {
                        var rsbCls = Java.use('com.network.lib.socket.ReliableSocketBinding');
                        var prepField = rsbCls.class.getDeclaredField('prepareSend');
                        prepField.setAccessible(true);
                        var bindings = _collectReliableBindings(sc);
                        var swappedFreeze = 0;
                        for (var bi = 0; bi < bindings.length; bi++) {
                            var b = bindings[bi];
                            var curPrep = prepField.get(b);
                            if (curPrep && curPrep.getClass().getName() === 'com.santiao.bench.NoopPrepareSend') {
                                swappedFreeze++;
                                continue;
                            }
                            _savedReliablePrepares.push({
                                binding: Java.retain(b),
                                field: Java.retain(prepField),
                                orig: curPrep ? Java.retain(curPrep) : null
                            });
                            prepField.set(b, _noopPrepareSend);
                            swappedFreeze++;
                        }
                        if (swappedFreeze > 0) {
                            activeTags.push('reliableFreeze(' + swappedFreeze + ')');
                        }
                    } catch (e3) {
                        console.log("[Bridge] 可靠发送字段旁路跳过: " + e3.toString());
                    }
                }

                // 4. 旁路 ACK 回执查库与重试协程（原地替换 wrapMessageSendStatusListener$1.$listener 与 rawMessageSendStatusListener）
                //    SocketClientHandler.handleMessage 在触发监听器前已清理 pendingMessages/pendingMessageDetails，在途计数不受影响
                if (sc && _noopSendStatusListener) {
                    try {
                        var scCls = Java.use('com.network.lib.socket.SocketClient');
                        var swappedAck = 0;
                        try {
                            var wrapField = scCls.class.getDeclaredField('messageSendStatusListener');
                            wrapField.setAccessible(true);
                            var wrapped = wrapField.get(sc);
                            if (wrapped) {
                                var innerHandled = false;
                                try {
                                    var innerField = wrapped.getClass().getDeclaredField('$listener');
                                    innerField.setAccessible(true);
                                    var curInner = innerField.get(wrapped);
                                    if (!curInner || curInner.getClass().getName() !== 'com.santiao.bench.NoopSendStatusListener') {
                                        _savedAckTargets.push({
                                            obj: Java.retain(wrapped),
                                            field: Java.retain(innerField),
                                            orig: curInner ? Java.retain(curInner) : null
                                        });
                                        innerField.set(wrapped, _noopSendStatusListener);
                                    }
                                    swappedAck++;
                                    innerHandled = true;
                                } catch (_noWrap) {}

                                if (!innerHandled) {
                                    if (wrapped.getClass().getName() !== 'com.santiao.bench.NoopSendStatusListener') {
                                        _savedAckTargets.push({
                                            obj: Java.retain(sc),
                                            field: Java.retain(wrapField),
                                            orig: Java.retain(wrapped)
                                        });
                                        wrapField.set(sc, _noopSendStatusListener);
                                    }
                                    swappedAck++;
                                    // 旧版未包装监听器时，同步替换当前活跃 Netty SocketClientHandler 持有的监听器字段
                                    try {
                                        var chF = scCls.class.getDeclaredField('channel');
                                        chF.setAccessible(true);
                                        var chObj = chF.get(sc);
                                        if (chObj) {
                                            var ch = Java.cast(chObj, Java.use('io.netty.channel.Channel'));
                                            var handlerCls = Java.use('com.network.lib.socket.netty.SocketClientHandler');
                                            var pipe = ch.pipeline();
                                            var hObj = pipe.get.overload('java.lang.Class').call(pipe, handlerCls.class);
                                            if (hObj) {
                                                var hf = handlerCls.class.getDeclaredField('messageSendStatusListener');
                                                hf.setAccessible(true);
                                                var curH = hf.get(hObj);
                                                if (!curH || curH.getClass().getName() !== 'com.santiao.bench.NoopSendStatusListener') {
                                                    _savedAckTargets.push({
                                                        obj: Java.retain(hObj),
                                                        field: Java.retain(hf),
                                                        orig: curH ? Java.retain(curH) : null
                                                    });
                                                    hf.set(hObj, _noopSendStatusListener);
                                                }
                                            }
                                        }
                                    } catch (_hErr) {}
                                }
                            }
                        } catch (_wErr) {}

                        try {
                            var rawField = scCls.class.getDeclaredField('rawMessageSendStatusListener');
                            rawField.setAccessible(true);
                            var curRaw = rawField.get(sc);
                            if (curRaw) {
                                if (curRaw.getClass().getName() !== 'com.santiao.bench.NoopSendStatusListener') {
                                    _savedAckTargets.push({
                                        obj: Java.retain(sc),
                                        field: Java.retain(rawField),
                                        orig: Java.retain(curRaw)
                                    });
                                    rawField.set(sc, _noopSendStatusListener);
                                }
                                swappedAck++;
                            }
                        } catch (_rErr) {}

                        if (swappedAck > 0) {
                            activeTags.push('ackListener(' + swappedAck + ')');
                        }
                    } catch (e4) {
                        console.log("[Bridge] ACK 监听器字段旁路跳过: " + e4.toString());
                    }
                }

                console.log("[Bridge] 零 Hook 免落库热旁路已激活: " + activeTags.join(", "));
            } else {
                // 还原所有暂存的原始字段引用，保证压测结束后 App 正常收发聊天无任何副作用
                var restored = 0;
                if (_savedDressUpValid) {
                    try {
                        var dressClsR = Java.use('com.network.lib.socket.sendMessage.UserDressUpProvider');
                        var provFieldR = dressClsR.class.getDeclaredField('provider');
                        provFieldR.setAccessible(true);
                        provFieldR.set(null, _savedDressUpProvider);
                        restored++;
                    } catch (_re1) {}
                    _savedDressUpProvider = null;
                    _savedDressUpValid = false;
                }
                if (_savedSensitiveValid) {
                    try {
                        var wsmClsR = Java.use('com.network.lib.socket.WebSocketManager');
                        var sensFieldR = wsmClsR.class.getDeclaredField('sensitiveRemindCheckListener');
                        sensFieldR.setAccessible(true);
                        sensFieldR.set(null, _savedSensitiveListener);
                        restored++;
                    } catch (_re2) {}
                    _savedSensitiveListener = null;
                    _savedSensitiveValid = false;
                }
                for (var ri = 0; ri < _savedReliablePrepares.length; ri++) {
                    try {
                        var rec = _savedReliablePrepares[ri];
                        rec.field.set(rec.binding, rec.orig);
                        restored++;
                    } catch (_re3) {}
                }
                _savedReliablePrepares = [];

                for (var ai = 0; ai < _savedAckTargets.length; ai++) {
                    try {
                        var arec = _savedAckTargets[ai];
                        arec.field.set(arec.obj, arec.orig);
                        restored++;
                    } catch (_re4) {}
                }
                _savedAckTargets = [];

                if (restored > 0) {
                    console.log("[Bridge] 零 Hook 免落库热旁路已完整还原 (" + restored + " 项)");
                }
            }
        });
    }

    function setNetworkLogSuppressed(suppress) {
        Java.perform(function() {
            try {
                var logger = Java.use('com.network.lib.util.NetworkLogger').INSTANCE.value;
                if (!logger) return;
                if (suppress) {
                    if (_origNetworkLogEnabled === null) {
                        _origNetworkLogEnabled = logger.isLogEnabled();
                    }
                    logger.setLogEnabled(false);
                } else if (_origNetworkLogEnabled !== null) {
                    logger.setLogEnabled(_origNetworkLogEnabled);
                    _origNetworkLogEnabled = null;
                }
            } catch (e) {}
        });
    }

    function _ensurePendingField() {
        if (!WebSocketMgr) {
            var mgr = Java.use('com.network.lib.socket.WebSocketManager').INSTANCE.value;
            if (mgr) {
                WebSocketMgr = Java.retain(mgr);
            }
        }
        if (!SocketClientPendingField) {
            var field = Java.use('com.network.lib.socket.SocketClient').class.getDeclaredField('pendingMessages');
            field.setAccessible(true);
            SocketClientPendingField = Java.retain(field);
        }
        if (!_MapCls) {
            _MapCls = Java.use('java.util.Map');
        }
    }

    function _readPendingCountInPerform() {
        try {
            _ensurePendingField();
            if (WebSocketMgr && WebSocketMgr.socketClient) {
                var sc = WebSocketMgr.socketClient.value;
                if (sc) {
                    var map = Java.cast(SocketClientPendingField.get(sc), _MapCls);
                    return map.size();
                }
            }
        } catch (e) {}
        return 0;
    }

    function getPendingCount() {
        var count = 0;
        Java.perform(function() {
            count = _readPendingCountInPerform();
        });
        return count;
    }

    function isChannelReady() {
        var ready = false;
        Java.perform(function() {
            try {
                if (!WebSocketMgr) {
                    _ensurePendingField();
                }
                if (WebSocketMgr) {
                    ready = Boolean(WebSocketMgr.isConnected() && WebSocketMgr.isAuthenticated());
                }
            } catch (e) {}
        });
        return ready;
    }

    rpc.exports = {
        init: function() {
            var ok = false;
            Java.perform(function() {
                try {
                    _ensurePendingField();
                    ok = WebSocketMgr != null;
                } catch (e) {
                    console.log("[Bridge] 初始化 WebSocketManager 异常: " + e.toString());
                }
            });
            return ok;
        },
        // 获取底层 SocketClient 当前在途等待服务端 ACK 的消息总数
        getInflightCount: function() {
            return getPendingCount();
        },
        // 探测底层 WebSocket 长连接是否处于已连接且已完成登录鉴权的可写状态
        isReady: function() {
            return isChannelReady();
        },
        // 开关：压测发消息时启用全链路免落库极速模式（零 .implementation Hook 纯字段热旁路，关闭时原样还原）
        setSkipDbWrite: function(enabled) {
            _skipSendDbWrite = !!enabled;
            applySkipDbBypass(_skipSendDbWrite);
            setNetworkLogSuppressed(_skipSendDbWrite);
            return _skipSendDbWrite;
        },
        // 批量管道高速发送接口：按 16 条分片进出 Java.perform，及时释放 JNI LocalFrame，规避 ART MarkCompact GC 崩溃
        sendBatchTextMessage: function(messagesJson) {
            var list = JSON.parse(messagesJson);
            var len = list.length;
            var result = {rejected: [], unknown: [], inflight: 0};
            var skipPrepare = _skipSendDbWrite;
            var chunkSize = 16;
            var idx = 0;
            var stopped = false;

            while (idx < len && !stopped) {
                var end = Math.min(idx + chunkSize, len);
                Java.perform(function() {
                    var i = idx;
                    try {
                        if (!WebSocketMgr) {
                            _ensurePendingField();
                        }
                        if (WebSocketMgr) {
                            var sendArity = _detectSendTextArity();
                            for (; i < end; i++) {
                                var item = list[i];
                                var ok;
                                if (sendArity === 11) {
                                    ok = WebSocketMgr.sendTextMessage(
                                        item.chatId,
                                        item.chatType,
                                        item.fromCustId,
                                        item.fromCustName,
                                        item.toCustId,
                                        item.content,
                                        null, null, null, skipPrepare, false
                                    );
                                } else {
                                    ok = WebSocketMgr.sendTextMessage(
                                        item.chatId,
                                        item.chatType,
                                        item.fromCustId,
                                        item.fromCustName,
                                        item.toCustId,
                                        item.content,
                                        0, null, null, null, skipPrepare, false
                                    );
                                }
                                if (!ok) {
                                    stopped = true;
                                    break;
                                }
                            }
                        } else {
                            stopped = true;
                        }
                    } catch (e) {
                        console.log("[Bridge] 批量管道发送底层异常: " + e.toString());
                        result.unknown.push(i);
                        i++;
                        stopped = true;
                    }
                    idx = i;
                    if (stopped || idx >= len) {
                        result.inflight = _readPendingCountInPerform();
                    }
                });
            }
            for (var r = idx; r < len; r++) {
                result.rejected.push(r);
            }
            return result;
        }
    };
    """

    def __init__(self, device_id: str = "emulator-5562", package_name: str = "com.santiaotalk.im") -> None:
        self.device_id: str = device_id
        self.package_name: str = package_name
        self._session: Optional[Any] = None
        self._script: Optional[Any] = None
        self._is_ready: bool = False
        self._skip_db_write_enabled: bool = False
        self._gadget_local_port: Optional[int] = None
        self._lock: asyncio.Lock = asyncio.Lock()
        # 核心架构优化：为每台物理/虚拟设备配置独立的私有线程池，彻底杜绝全局默认线程池饥饿导致的设备排队串行！
        self._executor: concurrent.futures.ThreadPoolExecutor = concurrent.futures.ThreadPoolExecutor(
            max_workers=30,
            thread_name_prefix=f"frida-{device_id}",
        )

    def _assemble_script_source(self) -> str:
        """自适应 Frida 16/17 组装桥接脚本：16 直接使用内置 Java，17 注入 frida_tools 的 java.js。"""
        frida_mod = _require_frida()
        major_ver = int(str(getattr(frida_mod, "__version__", "17")).split(".")[0])
        if major_ver < 17:
            return self._BRIDGE_JS

        frida_tools_mod = _require_frida_tools()
        bridges_dir = Path(frida_tools_mod.__file__).parent / "bridges"
        java_js_file = bridges_dir / "java.js"
        if not java_js_file.exists():
            raise FileNotFoundError(f"未找到 Frida Java 桥接库: {java_js_file}")
        java_core = java_js_file.read_text(encoding="utf-8")
        # 通过函数参数注入局部 Java，避免覆盖只读全局属性导致 TypeError
        return f"{java_core}\n;\n(function(Java) {{\n{self._BRIDGE_JS}\n}})(bridge);"

    _frida_cache_lock: threading.Lock = threading.Lock()

    @staticmethod
    def _detect_device_frida_abi_for(device_id: str) -> str:
        """基于 ro.product.cpu.abi 精准识别设备真实架构，避免模拟器 uname -m 伪装导致推错二进制。"""
        try:
            proc = subprocess.run(
                ["adb", "-s", device_id, "shell", "getprop", "ro.product.cpu.abi"],
                capture_output=True,
                text=True,
                timeout=3.0,
            )
            abi = proc.stdout.strip().lower()
        except Exception:
            abi = ""
        mapping = {
            "x86_64": "x86_64",
            "arm64-v8a": "arm64",
            "x86": "x86",
            "armeabi-v7a": "arm",
            "armeabi": "arm",
        }
        return mapping.get(abi, "x86_64")

    def _detect_device_frida_abi(self) -> str:
        """基于 ro.product.cpu.abi 精准识别当前设备真实架构。"""
        return self._detect_device_frida_abi_for(self.device_id)

    @classmethod
    def _ensure_local_frida_cache(cls, expected_ver: str, frida_abi: str) -> Optional[Path]:
        """确保项目内缓存目录存在对应版本与架构的 frida-server 二进制缓存，缺失时自动拉取解压。"""
        try:
            from config import LOG_DIR
            cache_dir = LOG_DIR / "frida_cache"
        except Exception:
            cache_dir = Path(__file__).resolve().parent.parent / "logs" / "frida_cache"
        cache_dir.mkdir(parents=True, exist_ok=True)
        cache_path = cache_dir / f"frida-server-{expected_ver}-{frida_abi}"
        with cls._frida_cache_lock:
            if cache_path.exists() and cache_path.stat().st_size > 10_000_000:
                return cache_path
            try:
                import lzma
                url = (
                    f"https://github.com/frida/frida/releases/download/"
                    f"{expected_ver}/frida-server-{expected_ver}-android-{frida_abi}.xz"
                )
                resp = requests.get(url, timeout=60, stream=True)
                resp.raise_for_status()
                raw_bytes = lzma.decompress(resp.content)
                tmp_path = cache_path.with_suffix(".tmp")
                tmp_path.write_bytes(raw_bytes)
                tmp_path.replace(cache_path)
                return cache_path
            except Exception as e:
                print(f"⚠️ [协议桥接] 自动下载 frida-server {expected_ver} ({frida_abi}) 失败: {e}")
                return None

    @staticmethod
    def _read_remote_frida_version_for(device_id: str, remote_path: str) -> str:
        """安全读取设备上指定 frida-server 路径的版本号，文件不存在或损坏时返回空串。"""
        try:
            proc = subprocess.run(
                ["adb", "-s", device_id, "shell", f"{remote_path} --version 2>/dev/null"],
                capture_output=True,
                text=True,
                timeout=3.0,
            )
            if proc.returncode == 0:
                return proc.stdout.strip().splitlines()[0].strip() if proc.stdout.strip() else ""
        except Exception:
            pass
        return ""

    def _read_remote_frida_version(self, remote_path: str) -> str:
        """安全读取当前设备上指定 frida-server 路径的版本号。"""
        return self._read_remote_frida_version_for(self.device_id, remote_path)

    @classmethod
    def ensure_device_frida_server(cls, device_id: str) -> Tuple[bool, bool]:
        """检查设备 Root 状态与 frida-server（供发消息与建群协议桥共用）：
        - 未 Root 设备严禁拉起 frida-server，且自动清理残留非 Root frida-server 以释放 27042 端口；
        - 已 Root 设备按本机 Frida 版本自动校验、下载推送并无缝切换重启。
        返回 (is_root, killed_stale_frida_server)。
        """
        if not _is_device_adb_root(device_id, try_enable=True):
            killed = _kill_non_root_frida_server(device_id)
            if killed:
                print(
                    f"🧹 [协议桥接] 检测到未 Root 设备 {device_id} 残留非 Root frida-server，"
                    f"已自动清理以释放 {_GADGET_REMOTE_PORT} 端口"
                )
            return False, killed

        frida_mod = _require_frida()
        expected_ver = str(getattr(frida_mod, "__version__", "")).strip()
        major_ver = expected_ver.split(".")[0] if expected_ver else "16"
        versioned_remote = f"/data/local/tmp/frida-server-{major_ver}"
        active_remote = "/data/local/tmp/frida-server"

        try:
            ps_out = subprocess.check_output(
                ["adb", "-s", device_id, "shell", "ps -A"],
                text=True,
                stderr=subprocess.DEVNULL,
                timeout=3.0,
            )
            is_running = "frida-server" in ps_out
            current_ver = cls._read_remote_frida_version_for(device_id, active_remote)

            need_switch = bool(expected_ver and current_ver != expected_ver)
            if is_running and not need_switch:
                return True, False

            if need_switch:
                print(
                    f"🔄 [协议桥接] 设备 {device_id} frida-server 版本不一致 "
                    f"(当前={current_ver or '未知'}, 目标={expected_ver})，正在自动切换..."
                )
                subprocess.run(
                    ["adb", "-s", device_id, "shell", "pkill -9 -f frida-server 2>/dev/null || true"],
                    capture_output=True,
                    timeout=3.0,
                )
                # 优先检查设备本地是否已存有匹配版本的实体文件
                cached_ver = cls._read_remote_frida_version_for(device_id, versioned_remote)
                if cached_ver != expected_ver:
                    frida_abi = cls._detect_device_frida_abi_for(device_id)
                    local_bin = cls._ensure_local_frida_cache(expected_ver, frida_abi)
                    if local_bin and local_bin.exists():
                        subprocess.run(
                            ["adb", "-s", device_id, "push", str(local_bin), versioned_remote],
                            capture_output=True,
                            timeout=30.0,
                        )
                subprocess.run(
                    [
                        "adb", "-s", device_id, "shell",
                        f"chmod 755 {versioned_remote} && ln -sf {versioned_remote} {active_remote}",
                    ],
                    capture_output=True,
                    timeout=3.0,
                )
            else:
                subprocess.run(
                    ["adb", "-s", device_id, "shell", f"chmod 755 {active_remote}"],
                    capture_output=True,
                    timeout=2.0,
                )

            # 彻底隔离标准输入输出管道，杜绝 Windows 控制台句柄继承导致终端卡死
            subprocess.Popen(
                ["adb", "-s", device_id, "shell", f"{active_remote} -D"],
                stdin=subprocess.DEVNULL,
                stdout=subprocess.DEVNULL,
                stderr=subprocess.DEVNULL,
            )
            time.sleep(0.8)
        except Exception as e:
            print(f"⚠️ [协议桥接] 设备 {device_id} 自愈拉起 frida-server 异常: {e}")
        return True, False

    def _ensure_frida_server_running(self) -> Tuple[bool, bool]:
        """检查当前设备 Root 状态与 frida-server 版本并自愈。"""
        return self.ensure_device_frida_server(self.device_id)

    def _find_target_pid(self) -> Optional[int]:
        """优先通过 ADB 原生 pidof 精准获取目标 PID，彻底规避模拟器中进程名乱码问题；多级降级检索。"""
        # 1. 原生 pidof 精准匹配 (超时 2 秒)
        try:
            cmd = f"adb -s {self.device_id} shell pidof {self.package_name}"
            out = subprocess.check_output(cmd, shell=True, text=True, stderr=subprocess.DEVNULL, timeout=2.0).strip()
            if out:
                return int(out.split()[0])
        except Exception:
            pass

        # 2. 原生 ps -A 匹配 (超时 2 秒)
        try:
            cmd = f"adb -s {self.device_id} shell ps -A"
            out = subprocess.check_output(cmd, shell=True, text=True, stderr=subprocess.DEVNULL, timeout=2.0)
            for line in out.splitlines():
                if self.package_name in line:
                    parts = line.split()
                    if len(parts) >= 2 and parts[1].isdigit():
                        return int(parts[1])
        except Exception:
            pass

        # 3. Frida 自身枚举降级 (超时 2 秒)
        try:
            device = _require_frida().get_device_manager().get_device(self.device_id, timeout=2)
            for p in device.enumerate_processes():
                if p.name == self.package_name or p.name == "3T":
                    return p.pid
        except Exception:
            pass

        return None

    def _on_session_detached(self, reason: str, *args: Any) -> None:
        """Frida 会话断开回调（App 闪退、被杀或重启时触发）。"""
        self._is_ready = False
        self._script = None
        print(f"⚠️ [协议桥接] 设备 {self.device_id} 会话已断开 ({reason})")

    def _on_script_message(self, message: Dict[str, Any], data: Any) -> None:
        """透传 Frida 脚本异常堆栈，便于直接定位 JS 侧加载或运行期错误。"""
        if message.get("type") == "error":
            desc = message.get("description") or message.get("stack") or str(message)
            print(f"❌ [协议桥接] 设备 {self.device_id} 脚本异常: {desc}")

    def _cleanup_session(self) -> None:
        """仅清理 Frida 会话与脚本句柄，保留线程池以支持原地重连自愈。"""
        self._is_ready = False
        if self._script:
            try:
                self._script.unload()
            except Exception:
                pass
            self._script = None
        if self._session:
            try:
                self._session.detach()
            except Exception:
                pass
            self._session = None
        if self._gadget_local_port:
            _release_gadget_forward(self.device_id, self._gadget_local_port)
            self._gadget_local_port = None

    def _launch_target_app(self, wait_timeout: float = 8.0) -> Optional[int]:
        """当设备上三条 IM 未运行时，自动通过 ADB 拉起前台 Activity 并等待进程就绪。"""
        print(f"🚀 [协议桥接] 设备 {self.device_id} 未检测到三条 IM 进程，正在自动拉起 {self.package_name}...")
        subprocess.run(
            [
                "adb", "-s", self.device_id, "shell",
                "am", "start", "-n", f"{self.package_name}/com.vvchat.vcapp.activity.MainActivity",
            ],
            capture_output=True,
            timeout=5.0,
        )
        deadline = time.time() + wait_timeout
        while time.time() < deadline:
            pid = self._find_target_pid()
            if pid is not None:
                time.sleep(1.5)  # 预留冷启动初始化 WebSocketManager 与登录态的缓冲
                return pid
            time.sleep(0.5)
        return None

    def connect(self) -> bool:
        """连接目标设备上的三条 IM 进程并初始化注入桥（Root 设备走 frida-server，未 Root 真机直连免 Root Gadget）。"""
        try:
            self._cleanup_session()
            is_root, killed_stale = self._ensure_frida_server_running()
            if killed_stale:
                # 此前残留的非 Root frida-server 占用了 27042，需重启 App 让内置 Gadget 重新绑定端口
                subprocess.run(
                    ["adb", "-s", self.device_id, "shell", "am", "force-stop", self.package_name],
                    capture_output=True,
                    timeout=5.0,
                )
                time.sleep(0.5)

            target_pid = self._find_target_pid()
            if target_pid is None:
                target_pid = self._launch_target_app()
            if target_pid is None:
                raise ProcessLookupError(f"设备 {self.device_id} 上未找到三条 IM 运行进程 ({self.package_name})，请确认 App 前台处于运行状态")

            if not is_root:
                try:
                    self._session, self._gadget_local_port = _attach_via_frida_gadget(self.device_id)
                    print(
                        f"✨ [协议桥接] 已通过免 Root Frida Gadget 通道连接真机 {self.device_id} "
                        f"(127.0.0.1:{self._gadget_local_port} -> {_GADGET_REMOTE_PORT})"
                    )
                except Exception as gadget_err:
                    raise RuntimeError(
                        f"未 Root 真机免 Root Gadget 通道未就绪 ({gadget_err})。"
                        f"请确认设备已安装注入包并在前台运行（注包命令：python tools/patch_apk_frida_gadget.py --from-device {self.device_id}）"
                    ) from gadget_err
            else:
                try:
                    device = _require_frida().get_device_manager().get_device(self.device_id, timeout=3)
                    self._session = device.attach(target_pid)
                except Exception as attach_err:
                    try:
                        self._session, self._gadget_local_port = _attach_via_frida_gadget(self.device_id)
                        print(
                            f"✨ [协议桥接] 已通过免 Root Frida Gadget 通道连接真机 {self.device_id} "
                            f"(127.0.0.1:{self._gadget_local_port} -> {_GADGET_REMOTE_PORT})"
                        )
                    except Exception as gadget_err:
                        raise RuntimeError(
                            f"{attach_err}；免 Root Gadget 通道亦未就绪 ({gadget_err})"
                        ) from attach_err

            self._session.on("detached", self._on_session_detached)
            full_source = self._assemble_script_source()
            self._script = self._session.create_script(full_source)
            self._script.on("message", self._on_script_message)
            self._script.load()
            time.sleep(0.3)

            self._is_ready = bool(self._script.exports_sync.init())
            if self._is_ready and self._skip_db_write_enabled:
                self._script.exports_sync.set_skip_db_write(True)
            return self._is_ready
        except Exception as e:
            print(f"[协议桥接] 连接设备 {self.device_id} 运行时异常: {e}")
            self._is_ready = False
            return False

    async def reconnect(self, timeout: float = 20.0) -> bool:
        """当 App 进程崩溃重启或脚本销毁后，等待新进程拉起并自动重建注入桥。"""
        async with self._lock:
            self._cleanup_session()
            loop = asyncio.get_running_loop()
            start = time.time()
            launched = False
            while time.time() - start < timeout:
                pid = await loop.run_in_executor(self._executor, self._find_target_pid)
                if pid is not None:
                    await asyncio.sleep(1.5)  # 预留新进程初始化 WebSocketManager 的缓冲
                    ok = await loop.run_in_executor(self._executor, self.connect)
                    if ok:
                        return True
                elif not launched and time.time() - start >= 3.0:
                    launched = True
                    # 若系统未自动重启 App，通过 monkey 主动唤醒拉起
                    try:
                        await loop.run_in_executor(
                            self._executor,
                            lambda: subprocess.run(
                                f"adb -s {self.device_id} shell monkey -p {self.package_name} -c android.intent.category.LAUNCHER 1",
                                shell=True,
                                capture_output=True,
                                timeout=4.0,
                            ),
                        )
                    except Exception:
                        pass
                await asyncio.sleep(1.0)
            return False

    async def ensure_connected(self) -> None:
        """异步确保桥接连接处于就绪状态。"""
        if not self._is_ready:
            async with self._lock:
                if not self._is_ready:
                    loop = asyncio.get_running_loop()
                    ok = await loop.run_in_executor(self._executor, self.connect)
                    if not ok:
                        raise RuntimeError(f"无法建立与设备 {self.device_id} 运行时长连接的注入桥接")

    async def get_inflight(self) -> int:
        """获取底层长连接当前在途未确认消息数（服务端 ACK 尚未返回的队列大小）。"""
        await self.ensure_connected()
        assert self._script is not None

        def _invoke() -> int:
            return int(self._script.exports_sync.get_inflight_count())

        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(self._executor, _invoke)

    async def is_channel_ready(self) -> bool:
        """探测底层 WebSocket 长连接是否已连接且完成鉴权。"""
        await self.ensure_connected()
        assert self._script is not None

        def _invoke() -> bool:
            return bool(self._script.exports_sync.is_ready())

        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(self._executor, _invoke)

    async def set_skip_db_write(self, enabled: bool) -> bool:
        """设置压测发消息时是否跳过本地 WCDB 落库（仅对当前发送线程生效）。"""
        self._skip_db_write_enabled = bool(enabled)
        await self.ensure_connected()
        assert self._script is not None

        def _invoke() -> bool:
            return bool(self._script.exports_sync.set_skip_db_write(enabled))

        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(self._executor, _invoke)

    async def send_batch_text(self, items: List[Dict[str, Any]]) -> Tuple[List[int], List[int], int]:
        """通过 App 运行时活动长连接批量高速管道投递消息（单次 RPC 传输）。
        Args:
            items: 消息字典列表，每一项包含 chatId, chatType, fromCustId, fromCustName, toCustId, content
        Returns:
            Tuple[List[int], List[int], int]: (同步拒收索引, 抛异常未知索引, 最新在途未确认消息数)
        """
        if not items:
            return [], [], 0
        await self.ensure_connected()
        assert self._script is not None

        def _invoke() -> Tuple[List[int], List[int], int]:
            payload_json = json.dumps(items, ensure_ascii=False)
            res: Dict[str, Any] = self._script.exports_sync.send_batch_text_message(payload_json)
            rejected = [int(i) for i in res.get("rejected", [])]
            unknown = [int(i) for i in res.get("unknown", [])]
            inflight = int(res.get("inflight", 0))
            return rejected, unknown, inflight

        loop = asyncio.get_running_loop()
        return await loop.run_in_executor(self._executor, _invoke)

    def close(self) -> None:
        """关闭会话释放桥接资源，安全取消任务避免 Windows 后台非守护线程卡死解释器退出。"""
        try:
            self._cleanup_session()
            self._executor.shutdown(wait=False, cancel_futures=True)
        except Exception:
            pass


# ---------------------------------------------------------------------------
# 3. 工业级多会话统一 IM 客户端核心 (IMClient)
# ---------------------------------------------------------------------------
class IMClient:
    """工业级类微信 IM 客户端
    
    统一聚合：
      - 单目标 / 多目标矩阵管理：同时支持单聊、群聊及混合会话目标池；
      - 真机原生底层协议桥通道（AppRuntimeBridge）：100% 真实到达且支撑百万压测；
      - 百万级流式调度压测引擎（send_stream / send_matrix）：批处理并发打散，保障各会话均衡承载。
    """

    def __init__(
        self,
        device_id: str = "emulator-5562",
        *,
        sender_cust_id: str = "1158096069641277440",
        sender_name: str = "008628100000423",
        targets: Optional[List[SessionTarget]] = None,
        max_inflight: int = 200,
    ) -> None:
        self.device_id: str = device_id
        self.sender_cust_id: str = sender_cust_id
        self.sender_name: str = sender_name
        self.targets: List[SessionTarget] = targets or []
        self.bridge: AppRuntimeBridge = AppRuntimeBridge(device_id=device_id)
        self._sem: asyncio.Semaphore = asyncio.Semaphore(max_inflight)
        self._is_started: bool = False

    async def start(self) -> bool:
        """启动客户端并建立与真机运行时的协议桥接通道。"""
        print(f"[IM 客户端] 正在连接设备 【{self.device_id}】 上的三条 IM 进程协议栈...")
        ok = await asyncio.to_thread(self.bridge.connect)
        if ok:
            self._is_started = True
            print(f"[IM 客户端] ✅ 成功挂接真机活动长连接通道 (WebSocketManager 就绪)")
            return True
        else:
            print(f"[IM 客户端] ❌ 无法挂接真机进程，请确认 App 前台运行且 frida-server 已启动！")
            return False

    async def stop(self) -> None:
        """关闭客户端并释放资源。"""
        self.bridge.close()
        self._is_started = False

    async def wait_for_ack_window(self, low_watermark: int = 35, timeout: float = 2.0) -> int:
        """非阻塞等待服务端 ACK 回流释放发送窗口（在途降至低水位以下）。"""
        start = time.time()
        while time.time() - start < timeout:
            inflight = await self.bridge.get_inflight()
            if inflight <= low_watermark:
                return inflight
            await asyncio.sleep(0.06)
        return await self.bridge.get_inflight()

    async def wait_for_channel_ready(self, timeout: float = 30.0, poll_interval: float = 0.5) -> bool:
        """断线自愈闸门：检测到长连接断开时暂停投递并轮询等待 App 自动重连与鉴权恢复。"""
        if await self.bridge.is_channel_ready():
            return True
        print(f"⏳ [📱 {self.sender_name} | {self.device_id}] 检测到长连接已断开或未鉴权，暂停发送并等待自动重连 (最长 {timeout:.0f}s)...")
        start = time.time()
        while time.time() - start < timeout:
            await asyncio.sleep(poll_interval)
            if await self.bridge.is_channel_ready():
                # 通道重连成功后预留 0.3s 让底层状态机与离线补偿平稳切换
                await asyncio.sleep(0.3)
                print(f"✅ [📱 {self.sender_name} | {self.device_id}] 长连接已重连就绪 (耗时 {time.time() - start:.1f}s)，恢复发送")
                return True
        print(f"❌ [📱 {self.sender_name} | {self.device_id}] 等待 {timeout:.0f}s 后长连接仍未恢复，请检查网络或服务端状态")
        return False

    async def drain_offline_sync(self, quiet_duration: float = 2.5, max_timeout: float = 15.0) -> bool:
        """【离线消息收敛静默排空闸门】
        在压测开始前，等待后台正在拉取的历史离线消息彻底落库收敛并确认完毕，
        确保网络通道和本地 WCDB 数据库写锁完全空闲，杜绝前后台写锁争用碰撞与主键冲突。
        """
        print(f"[📱 {self.sender_name} | {self.device_id}] ⏳ 正在探测与排空后台离线同步队列...")
        start = time.time()
        stable_start: Optional[float] = None

        while time.time() - start < max_timeout:
            inflight = await self.bridge.get_inflight()
            if inflight == 0:
                if stable_start is None:
                    stable_start = time.time()
                elif time.time() - stable_start >= quiet_duration:
                    print(f"[📱 {self.sender_name} | {self.device_id}] ✅ 离线同步已收敛，通道完全静止就绪 (耗时: {time.time() - start:.1f}s)")
                    return True
            else:
                stable_start = None
            await asyncio.sleep(0.5)

        curr = await self.bridge.get_inflight()
        print(f"[📱 {self.sender_name} | {self.device_id}] ⏱️ 离线排空达到超时门限 ({max_timeout:.0f}s)，当前在途: {curr}，平滑放行")
        return False

    async def send_batch_to_targets(
        self, items: List[BatchItem]
    ) -> Tuple[List[BatchItem], List[BatchItem], List[BatchItem], int]:
        """向批量会话目标投递消息（批处理管道，逐条回执与在途感知）。
        Args:
            items: 元素为 (SessionTarget, 文本内容) 的批次列表
        Returns:
            Tuple: (成功入队列表, 同步拒收可安全重发列表, 结果未知禁止重放列表, 最新在途未确认数)。
        """
        if not items:
            return [], [], [], 0
        rpc_items = []
        for tgt, text in items:
            rpc_items.append({
                "chatId": "0" if tgt.chat_type == ChatType.SINGLE else tgt.chat_id,
                "chatType": int(tgt.chat_type),
                "fromCustId": self.sender_cust_id,
                "fromCustName": self.sender_name,
                "toCustId": tgt.to_cust_id if tgt.chat_type == ChatType.SINGLE else "0",
                "content": text,
            })
        await self._sem.acquire()
        try:
            rejected_idx, unknown_idx, inflight = await self.bridge.send_batch_text(rpc_items)
        finally:
            self._sem.release()
        rejected_set, unknown_set = set(rejected_idx), set(unknown_idx)
        succeeded = [it for i, it in enumerate(items) if i not in rejected_set and i not in unknown_set]
        return succeeded, [items[i] for i in rejected_idx], [items[i] for i in unknown_idx], inflight

    async def send_stream(
        self,
        messages: Optional[Union[int, Iterable[str]]] = None,
        *,
        messages_per_target: Optional[int] = None,
        targets: Optional[List[SessionTarget]] = None,
        concurrency: int = 20,
        batch_size: int = 50,
        report_interval: int = 1000,
        delay_between_msg: float = 0.0,
        use_csv_data: bool = True,
        corpus_file: str = "chat/chat_messages.csv",
        corpus_offset: int = 0,
        shard_targets_corpus: bool = False,
        include_case_id: bool = True,
        include_seq_prefix: bool = False,
        max_retries: int = 4,
        retry_backoff: float = 0.2,
        max_pace: float = 1.0,
        high_watermark: int = 25,
        low_watermark: int = 10,
        enforce_fifo_order: bool = True,
        skip_local_db: bool = False,
        persist_first_message: bool = True,
        progress_callback: Optional[Callable[[Dict[str, Any]], None]] = None,
    ) -> Dict[str, Any]:
        """【多会话流式并发压测引擎】全面支持批量高速管道、总量轮询打散与齐步等量并发。
        
        Args:
            messages: 总消息数（如 100,000）或消息文本可迭代集合（总量轮询打散模式）。
            messages_per_target: 每个目标会话独立发送的消息总数（多会话齐步等量并发模式）。
            targets: 压测目标会话池。
            concurrency: 并发协程数量（批量管道模式下 15~20 即可吃满通道）。
            batch_size: 批处理管道大小（单次 RPC 注入的消息数量，默认 50，大幅降低 IPC 开销）。
            report_interval: 统计聚合打点间隔。
            delay_between_msg: 批次间额外延时（压测通常设为 0）。
            use_csv_data: 是否从消息文件加载真实业务语料。
            corpus_file: 消息文件路径（相对 data/ 或绝对路径），默认 'chat/chat_messages.csv'。
            corpus_offset: 语料起始游标偏移量（默认 0，严格从消息表第 1 条开始顺序发送）。
            shard_targets_corpus: 同一设备多目标之间是否微错开语料游标（默认 False，所有会话均从头严格按表顺序发送）。
            include_case_id: 是否在消息正文前附加 case_id（默认 True，格式为 case_id:原文）。
            include_seq_prefix: 是否在消息正文前附加 [#SEQ0001] 序号前缀（默认 False）。
            max_retries: 同步拒收消息的最大重发次数（仅重发未进入 Netty 的消息，结果未知的消息禁止重放）。
            retry_backoff: 重发指数退避基数（秒），第 n 次重发等待 retry_backoff * 2^(n-1)，上限 max_pace。
            max_pace: 自适应批次间隔上限（秒），拒收时间隔翻倍、顺畅时每批加性回落 10ms 至 delay_between_msg（标准 AIMD）。
            high_watermark: 底层长连接在途消息高水位线（默认 80），达到该阈值主动收油门等待服务端 ACK。
            low_watermark: 底层长连接在途消息低水位线（默认 35），排空至该值后继续全速推进。
            enforce_fifo_order: 是否开启单会话严格保序屏障（默认 True，通过网络排空门禁防跨批超车）。
            skip_local_db: 是否开启免落库极速模式（默认 False）。
            persist_first_message: 在 skip_local_db=True 时，是否先完整落库并展示每个会话的第 1 条消息以生成会话列表条目（默认 True），其余消息全速免落库。
        """
        active_targets = targets or self.targets
        if not active_targets:
            raise ValueError("未指定任何会话目标，无法启动流式压测")

        corpus = (
            get_chat_message_corpus(corpus_file, include_case_id=include_case_id)
            if use_csv_data
            else []
        )
        corpus_len = len(corpus) if corpus else 0
        num_targets = len(active_targets)
        custom_messages: Optional[List[str]] = (
            list(messages) if (messages is not None and not isinstance(messages, int)) else None
        )

        # 计算预期发送总数与压测模式
        if messages_per_target is not None:
            per_target_quota = max(0, messages_per_target)
            total_count = num_targets * per_target_quota
            mode_desc = f"多会话齐步同频并发 (每个会话发送 {per_target_quota:,} 条消息文件原文，总计 {total_count:,} 条 | 批处理管道 Batch={batch_size})"
        elif isinstance(messages, int):
            per_target_quota = max(1, messages // num_targets)
            total_count = per_target_quota * num_targets
            mode_desc = f"总量按会话顺序切分投递 (总计 {total_count:,} 条，每会话依次发送 {per_target_quota:,} 条 | 批处理管道 Batch={batch_size})"
        elif custom_messages is not None:
            per_target_quota = len(custom_messages)
            total_count = per_target_quota * num_targets
            mode_desc = f"自定义消息集按会话依次投递 (每会话发送 {per_target_quota:,} 条，总计 {total_count:,} 条 | 批处理管道 Batch={batch_size})"
        elif use_csv_data and corpus_len > 0:
            per_target_quota = corpus_len
            total_count = per_target_quota * num_targets
            mode_desc = f"消息文件全量按会话依次发送 (每会话发送 {per_target_quota:,} 条，总计 {total_count:,} 条 | 批处理管道 Batch={batch_size})"
        else:
            per_target_quota = 0
            total_count = 100000
            mode_desc = f"流式压测 (批处理管道 Batch={batch_size})"

        need_first_persist = bool(skip_local_db and persist_first_message and per_target_quota >= 1)
        start_idx = 1 if need_first_persist else 0

        queue: asyncio.Queue[Optional[List[Tuple[SessionTarget, str]]]] = asyncio.Queue(maxsize=concurrency * 4)
        sent_count = 0
        success_count = 0
        fail_count = 0
        retry_count = 0
        # AIMD 自适应节奏：拒收即乘性放大间隔让 ACK 回流排空窗口，顺畅后渐进回落到基础节奏
        pace = max(0.0, delay_between_msg)
        target_success_map: Dict[str, int] = {t.name: 0 for t in active_targets}
        target_seq_map: Dict[str, int] = {t.name: 0 for t in active_targets} if include_seq_prefix else {}

        start_time = time.time()
        last_report_time = start_time
        last_report_count = 0

        batch_buffer: List[Tuple[SessionTarget, str]] = []

        async def flush_buffer() -> None:
            nonlocal batch_buffer
            if batch_buffer:
                await queue.put(list(batch_buffer))
                batch_buffer.clear()

        def format_item_text(tgt: SessionTarget, text: str) -> str:
            """按需附加视觉序号前缀；默认直接返回消息原文，零拷贝开销。"""
            if not include_seq_prefix:
                return text
            seq = target_seq_map[tgt.name] + 1
            target_seq_map[tgt.name] = seq
            return f"[#SEQ{seq:04d}] {text}"

        async def emit_item(tgt: SessionTarget, text: str) -> None:
            nonlocal sent_count
            sent_count += 1
            final_text = format_item_text(tgt, text)
            if batch_size > 1:
                batch_buffer.append((tgt, final_text))
                if len(batch_buffer) >= batch_size:
                    await flush_buffer()
            else:
                await queue.put([(tgt, final_text)])

        def pick_raw_message(seq_idx: int, tgt_idx: int, tgt: SessionTarget) -> str:
            """统一按索引与目标生成当条发送文本，优先采用自定义消息或消息文件语料。"""
            if custom_messages is not None and len(custom_messages) > 0:
                return custom_messages[seq_idx % len(custom_messages)]
            if use_csv_data and corpus_len > 0:
                target_shift = tgt_idx if shard_targets_corpus else 0
                return corpus[(corpus_offset + seq_idx + target_shift) % corpus_len]
            if messages_per_target is not None:
                return f"并发压测第 {seq_idx + 1}/{per_target_quota} 条 ({time.strftime('%H:%M:%S')})"
            return f"[{tgt.name}] 消息第 {seq_idx + 1}/{per_target_quota} 条 ({time.strftime('%H:%M:%S')})"

        async def producer() -> None:
            if messages_per_target is not None:
                # 所有会话按轮次齐步推进，默认严格从消息文件顺序逐条发送；若首条已预热落库则从第 2 条开始
                for round_idx in range(start_idx, per_target_quota):
                    for tgt_idx, tgt in enumerate(active_targets):
                        await emit_item(tgt, pick_raw_message(round_idx, tgt_idx, tgt))
            elif per_target_quota > 0:
                for tgt_idx, tgt in enumerate(active_targets):
                    for msg_idx in range(start_idx, per_target_quota):
                        await emit_item(tgt, pick_raw_message(msg_idx, tgt_idx, tgt))
                    if batch_size > 1:
                        await flush_buffer()

            if batch_size > 1:
                await flush_buffer()

            # 放入结束标记
            for _ in range(concurrency):
                await queue.put(None)

        trigger_limit = low_watermark if enforce_fifo_order else high_watermark

        async def deliver_batch(pending: List[BatchItem], current_inflight: int, apply_pace: bool = True) -> int:
            """执行单批消息投递、断线/进程崩溃自愈重连、同步拒收重发与弹性背压控制。"""
            nonlocal success_count, fail_count, retry_count, pace, last_report_time, last_report_count
            reconnect_left = 2
            while pending:
                try:
                    for attempt in range(max_retries + 1):
                        succeeded, rejected, unknown, current_inflight = await self.send_batch_to_targets(pending)
                        success_count += len(succeeded)
                        fail_count += len(unknown)
                        for tgt, _ in succeeded:
                            target_success_map[tgt.name] = target_success_map.get(tgt.name, 0) + 1
                        pending = rejected
                        if not rejected:
                            # 2. 动态自适应弹性背压流控 (Elastic Backpressure Controller)
                            if current_inflight <= low_watermark:
                                pace = max(delay_between_msg, pace - 0.015)
                            else:
                                pace = min(max_pace, max(pace * 1.3, 0.08))
                            if current_inflight >= trigger_limit:
                                current_inflight = await self.wait_for_ack_window(low_watermark=low_watermark, timeout=3.0)
                            break

                        pace = min(max_pace, max(pace * 2.0, 0.15))
                        if attempt == max_retries:
                            fail_count += len(rejected)
                            pending = []
                            break

                        retry_count += len(rejected)
                        # 若底层长连接已断开，先暂停等待自动重连完成，避免在断线窗口内白白耗尽重试次数
                        if not await self.bridge.is_channel_ready():
                            recovered = await self.wait_for_channel_ready(timeout=30.0, poll_interval=0.5)
                            if not recovered:
                                fail_count += len(rejected)
                                pending = []
                                break
                            pace = max(pace, 0.2)
                        else:
                            await asyncio.sleep(min(max_pace, retry_backoff * (2 ** attempt)))
                            current_inflight = await self.wait_for_ack_window(low_watermark=low_watermark, timeout=1.5)
                    break
                except Exception as e:
                    err_msg = str(e).lower()
                    is_frida_crash = any(
                        k in err_msg for k in ("destroyed", "detached", "terminated", "session", "unable to find process")
                    )
                    if is_frida_crash and reconnect_left > 0:
                        reconnect_left -= 1
                        print(f"🔄 [📱 {self.sender_name} | {self.device_id}] 检测到进程崩溃/脚本销毁 ({e})，等待 App 重启并恢复注入桥接...")
                        if await self.bridge.reconnect(timeout=20.0) and await self.wait_for_channel_ready(timeout=25.0):
                            current_inflight = 0
                            pace = max(pace, 0.2)
                            print(f"✅ [📱 {self.sender_name} | {self.device_id}] 进程注入与长连接已自愈恢复，继续发送剩余 {len(pending)} 条")
                            continue
                    fail_count += len(pending)
                    print(f"❌ [📱 {self.sender_name} | {self.device_id}] 批次投递异常: {e}")
                    break

            if apply_pace and pace > 0:
                await asyncio.sleep(pace)

            completed = success_count + fail_count
            if report_interval > 0 and (
                (completed - last_report_count >= report_interval)
                or (last_report_count == 0 and completed > 0)
                or (completed >= total_count)
            ):
                now = time.time()
                elapsed_total = max(0.001, now - start_time)
                elapsed_interval = max(0.001, now - last_report_time)
                interval_items = max(1, completed - last_report_count)
                instant_tps = interval_items / elapsed_interval
                pct = (completed / total_count * 100) if total_count > 0 else 0.0
                total_str = f"/{total_count:,}" if total_count > 0 else ""
                print(
                    f"[📱 {self.sender_name} | {self.device_id}] 进度: {completed:,}{total_str} ({pct:5.1f}%) | "
                    f"瞬时吞吐: {instant_tps:,.0f} msg/s | 在途: {current_inflight:2d} | 累计成功: {success_count:,} | "
                    f"失败: {fail_count} | 重发: {retry_count} | 节奏: {pace * 1000:.0f}ms | 总耗时: {elapsed_total:.2f}s"
                )
                if progress_callback is not None:
                    try:
                        progress_callback({
                            "device_id": self.device_id,
                            "completed": completed,
                            "total": total_count,
                            "success": success_count,
                            "fail": fail_count,
                            "retried": retry_count,
                            "tps": round(instant_tps, 1),
                            "inflight": current_inflight,
                            "elapsed": round(elapsed_total, 2),
                        })
                    except Exception:
                        pass
                last_report_time = now
                last_report_count = completed
            return current_inflight

        async def worker() -> None:
            current_inflight = 0
            while True:
                if current_inflight >= trigger_limit:
                    try:
                        current_inflight = await self.wait_for_ack_window(low_watermark=low_watermark, timeout=3.0)
                    except Exception:
                        current_inflight = 0

                batch_items = await queue.get()
                if batch_items is None:
                    queue.task_done()
                    break
                try:
                    current_inflight = await deliver_batch(batch_items, current_inflight, apply_pace=True)
                finally:
                    queue.task_done()

        # 第一阶段（可选）：免落库模式下先正常发送每个会话的第 1 条并等其落库完成，使模拟器列表出现对应会话
        if need_first_persist:
            await self.bridge.set_skip_db_write(False)
            first_items: List[BatchItem] = []
            for tgt_idx, tgt in enumerate(active_targets):
                sent_count += 1
                first_items.append((tgt, format_item_text(tgt, pick_raw_message(0, tgt_idx, tgt))))
            step = max(1, batch_size)
            inflight_first = 0
            for pos in range(0, len(first_items), step):
                inflight_first = await deliver_batch(first_items[pos:pos + step], inflight_first, apply_pace=False)
            # 等待首条消息 ACK 返回及后台协程完成本地会话库写入后再切入极速免落库模式
            await self.wait_for_ack_window(low_watermark=0, timeout=2.0)
            await asyncio.sleep(0.15)
            await self.bridge.set_skip_db_write(True)
            print(
                f"[📱 {self.sender_name} | {self.device_id}] ⚡ [极速压测模式] "
                f"已为 {len(first_items)} 个会话落库展示第 1 条消息，剩余消息已切换零 Hook 全链路免落库热旁路"
            )
        elif skip_local_db:
            await self.bridge.set_skip_db_write(True)
            print(f"[📱 {self.sender_name} | {self.device_id}] ⚡ [极速压测模式] 已开启零 Hook 全链路免落库热旁路（跳过本地 DB 读写、同步阻塞准备、敏感词/装扮检查、可靠发送查库、ACK 写库与调试日志）")

        producer_task = asyncio.create_task(producer())
        workers = [asyncio.create_task(worker()) for _ in range(concurrency)]

        try:
            await producer_task
            await queue.join()
            await asyncio.gather(*workers)
        finally:
            if skip_local_db:
                try:
                        # 等待尾部在途免落库消息发完并消化 ACK 后再还原原始监听器与可靠发送校验，防止尾包触发查库异常
                    await self.wait_for_ack_window(low_watermark=0, timeout=3.0)
                except Exception:
                    pass
                try:
                    await self.bridge.set_skip_db_write(False)
                except Exception:
                    pass

        total_time = max(0.001, time.time() - start_time)
        avg_tps = sent_count / total_time
        summary = {
            "mode": mode_desc,
            "targets_count": num_targets,
            "total_sent": sent_count,
            "success": success_count,
            "fail": fail_count,
            "retried": retry_count,
            "duration_seconds": round(total_time, 2),
            "average_tps": round(avg_tps, 1),
            "distribution": target_success_map,
        }
        
        print("\n==================================================")
        print("🎉 [多会话海量压测圆满完成看板]")
        print(f"  📊 涉及目标: {num_targets} 个会话 (单聊+群聊混合)")
        print(f"  🎯 压测模式: {mode_desc}")
        print(f"  📦 发送总量: {sent_count:,} 条")
        print(f"  ✅ 成功到达: {success_count:,} 条")
        print(f"  ❌ 发送受阻: {fail_count:,} 条")
        print(f"  🔁 拒收重发: {retry_count:,} 次")
        print(f"  ⏱️ 执行总耗时: {total_time:.2f} 秒")
        print(f"  ⚡ 综合平均吞吐 (TPS): {avg_tps:,.1f} msg/s")
        print(f"  📋 各会话到达分布:")
        for t_name, count in target_success_map.items():
            expected_info = f" (预期: {messages_per_target:,} 条)" if messages_per_target is not None else ""
            print(f"    - 【{t_name}】: {count:,} 条{expected_info}")
        print("==================================================")
        print(f"✅ [📱 {self.sender_name} | {self.device_id}] 本机全部会话配额投递完毕，等待集群汇总战报...\n")
        return summary

    async def send_matrix(
        self,
        count_per_target: int = 100,
        *,
        targets: Optional[List[SessionTarget]] = None,
        concurrency: int = 20,
        batch_size: int = 50,
        report_interval: int = 1000,
        delay_between_msg: float = 0.0,
        max_pace: float = 0.3,
        high_watermark: int = 300,
        low_watermark: int = 150,
        use_csv_data: bool = True,
        corpus_file: str = "chat/chat_messages.csv",
        corpus_offset: int = 0,
        shard_targets_corpus: bool = False,
        include_case_id: bool = True,
        include_seq_prefix: bool = False,
        enforce_fifo_order: bool = True,
        skip_local_db: bool = False,
        persist_first_message: bool = True,
        custom_messages: Optional[List[str]] = None,
        progress_callback: Optional[Callable[[Dict[str, Any]], None]] = None,
    ) -> Dict[str, Any]:
        """【模式三：多会话齐步并行等量压测】同时对所有指定会话各自发送相同数量的消息。
        
        Args:
            count_per_target: 每个会话各自需要发送的消息总数（例如每个会话各发 100 条）。
            targets: 压测目标会话池。
            concurrency: 并发协程数量。
            batch_size: 批处理管道大小（单次 RPC 注入的消息数量，默认 50，提升上百倍吞吐）。
            report_interval: 统计聚合打点间隔。
            delay_between_msg: 消息间隔。
            max_pace: 自适应批次间隔上限（秒）。
            high_watermark: 底层长连接在途消息高水位线。
            low_watermark: 底层长连接在途消息低水位线。
            use_csv_data: 是否从消息文件提取真实业务语料。
            corpus_file: 消息文件路径（默认 'chat/chat_messages.csv'）。
            corpus_offset: 语料起始游标偏移量（默认 0）。
            shard_targets_corpus: 同设备多目标之间是否微错开语料游标（默认 False，严格按表顺序发送）。
            include_case_id: 是否前置拼接 case_id（默认 True，格式为 case_id:原文）。
            include_seq_prefix: 是否前置拼接 [#SEQ0001] 序号前缀（默认 False）。
            enforce_fifo_order: 是否开启单会话严格保序屏障（默认 True）。
            skip_local_db: 是否开启免落库极速模式（默认 False）。
            persist_first_message: 在 skip_local_db=True 时，是否先正常落库并展示每个会话的第 1 条消息以生成会话列表条目（默认 True）。
        """
        return await self.send_stream(
            messages=custom_messages,
            messages_per_target=count_per_target,
            targets=targets,
            concurrency=concurrency,
            batch_size=batch_size,
            report_interval=report_interval,
            delay_between_msg=delay_between_msg,
            max_pace=max_pace,
            high_watermark=high_watermark,
            low_watermark=low_watermark,
            use_csv_data=use_csv_data,
            corpus_file=corpus_file,
            corpus_offset=corpus_offset,
            shard_targets_corpus=shard_targets_corpus,
            include_case_id=include_case_id,
            include_seq_prefix=include_seq_prefix,
            enforce_fifo_order=enforce_fifo_order,
            skip_local_db=skip_local_db,
            persist_first_message=persist_first_message,
            progress_callback=progress_callback,
        )


@dataclass(frozen=True)
class DeviceAccountConfig:
    """集群设备与账号绑定配置实体"""
    device_id: str                          # 模拟器或真机 ADB 设备标识
    sender_cust_id: str                     # 账号底层真实 CustID
    sender_name: str                        # 账号昵称或用户名
    mobile: str = ""                        # 登录手机号
    dedicated_group: Optional[SessionTarget] = None  # 该设备专属绑定的群聊目标 (设备1->群001, 设备2->群002...)


# ---------------------------------------------------------------------------
# 4. 多模拟器分布式集群压测协同器 (IMClientCluster)
# ---------------------------------------------------------------------------
class IMClientCluster:
    """多模拟器/多端分布式 IM 客户端集群协调器
    
    统一编排调度多台设备上的独立真实账号，同时挂接各自真机长连接 Netty 通道，
    支持【专属群聊独立绑定 + 公共单聊智能分流】，以同频齐步方式向指定会话池并发倾泻海量消息流。
    """

    def __init__(
        self,
        device_configs: List[DeviceAccountConfig],
        common_targets: Optional[List[SessionTarget]] = None,
        concurrency_per_device: int = 20,
        shard_group_targets: bool = False,
    ) -> None:
        """初始化集群。

        Args:
            device_configs: 设备与账号绑定配置列表。
            common_targets: 公共会话目标池。
            concurrency_per_device: 单设备并发协程数。
            shard_group_targets: 是否按设备分片公共群聊（True 时每个群仅由 1 台设备发送，
                消除同群多发送者的服务端 seq 锁冲突；单聊目标不分片）。默认 False，保持原有全量行为。
        """
        self.device_configs = device_configs
        self.common_targets = common_targets or []
        self.concurrency_per_device = concurrency_per_device
        self.shard_group_targets = shard_group_targets
        self.clients: List[IMClient] = []

        # 分片模式：公共群聊按设备序号连续切块（如 50 群 / 5 台 → 每台 10 个群）
        common_groups = [t for t in self.common_targets if t.chat_type == ChatType.GROUP]
        chunk = -(-len(common_groups) // len(device_configs)) if device_configs else 0

        # 为每台设备动态装配专属的目标会话矩阵
        for idx, cfg in enumerate(device_configs):
            device_targets: List[SessionTarget] = []
            # 1. 挂接该设备独占的专属群聊目标
            if cfg.dedicated_group:
                device_targets.append(cfg.dedicated_group)

            # 2. 挂接公共目标（智能过滤自己发给自己的单聊情况）
            if shard_group_targets:
                device_targets.extend(common_groups[idx * chunk:(idx + 1) * chunk])
                device_targets.extend(
                    t for t in self.common_targets
                    if t.chat_type != ChatType.GROUP and t.to_cust_id != cfg.sender_cust_id
                )
            else:
                for t in self.common_targets:
                    if t.to_cust_id != cfg.sender_cust_id:
                        device_targets.append(t)

            self.clients.append(
                IMClient(
                    device_id=cfg.device_id,
                    sender_cust_id=cfg.sender_cust_id,
                    sender_name=cfg.sender_name,
                    targets=device_targets,
                    max_inflight=concurrency_per_device,
                )
            )

    async def start(self) -> bool:
        """多设备并行挂接各自真机活动长连接通道。"""
        print(f"\n==================================================")
        print(f"🚀 [集群初始化] 正在连接 {len(self.clients)} 台设备的底层 Netty 协议通道...")
        for i, (cfg, client) in enumerate(zip(self.device_configs, self.clients), 1):
            group_name = cfg.dedicated_group.name if cfg.dedicated_group else "无专属群"
            print(f"   {i}. 设备: 【{cfg.device_id}】 -> 账号: 【{cfg.sender_name}】 | 专属群: 【{group_name}】 (目标总数: {len(client.targets)} 个)")
        print("==================================================")

        async def _safe_start(c: IMClient) -> bool:
            try:
                # 20 秒挂接超时：兼顾首次版本切换推送 frida-server，同时杜绝离线设备无限期卡死主事件循环
                return await asyncio.wait_for(c.start(), timeout=20.0)
            except Exception as e:
                print(f"[IM 客户端] ⚠️ 设备 【{c.device_id}】 挂接超时或异常: {e}，自动隔离跳过")
                return False

        tasks = [_safe_start(c) for c in self.clients]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        ready_clients = [c for c, r in zip(self.clients, results) if r is True]
        print(f"📊 集群通道就绪结果: {len(ready_clients)}/{len(self.clients)} 台设备挂接成功\n")
        return len(ready_clients) > 0

    async def drain_all_offline_sync(self, quiet_duration: float = 2.5, max_timeout: float = 15.0) -> None:
        """【全集群离线消息收敛排空闸门】
        为所有就绪设备并发执行离线消息排空收敛预热，确保开火前历史离线同步全部确认落库，
        彻底杜绝压测刚启动时前后台并发抢夺 WCDB 数据库写锁导致的 UNIQUE constraint 崩溃。
        """
        active_clients = [c for c in self.clients if c._is_started and c.bridge._is_ready]
        if not active_clients:
            return
        print("==================================================")
        print(f"🛡️ [离线消息排空预热闸门] 正在为 {len(active_clients)} 台设备排空历史同步队列...")
        print(f"   ⏳ 目标: 等待通道在途归零且持续静止 {quiet_duration}s (上限: {max_timeout:.0f}s)")
        print("==================================================")
        await asyncio.gather(*(c.drain_offline_sync(quiet_duration, max_timeout) for c in active_clients))
        print("🚀 全集群离线排空预热完毕，网络与数据库写锁已处于空闲最佳状态！\n")

    async def send_matrix(
        self,
        count_per_target: int = 100,
        batch_size: int = 20,
        report_interval: int = 1000,
        delay_between_batches: float = 0.02,
        max_pace: float = 0.3,
        high_watermark: int = 300,
        low_watermark: int = 150,
        use_csv_data: bool = True,
        corpus_file: str = "chat/chat_messages.csv",
        shard_corpus: bool = False,
        include_case_id: bool = True,
        include_seq_prefix: bool = False,
        enforce_fifo_order: bool = True,
        skip_local_db: bool = False,
        persist_first_message: bool = True,
        custom_messages: Optional[List[str]] = None,
        progress_callback: Optional[Callable[[Dict[str, Any]], None]] = None,
    ) -> List[Dict[str, Any]]:
        """【多设备集群齐步等量并行压测】
        
        所有参战模拟器设备【完全同时同频】向各自配置的目标会话池齐步发射：
        - 自动隔离 offline 异常设备，仅对健康就绪的客户端投递任务；
        - 每台设备各自向自己的专属群与单聊目标发送 count_per_target 条；
        - 总计投递量由实际在线的设备装配会话相加计算。
        - 开启 batch_size 极速管道 + delay_between_batches 批次微延时，彻底规避原生 socket 冲垮。
        - 默认加载 corpus_file 消息文件（保留 case_id:正文 格式，不强加 [#SEQ] 前缀），并严格按表从头顺序发送。
        - shard_corpus=True 时才按设备索引错开语料起始游标；默认 False（例如发 10 条即发送前 10 条）。
        """
        active_clients = [c for c in self.clients if c._is_started and c.bridge._is_ready]
        if not active_clients:
            print("❌ 当前集群中没有就绪的活动客户端，请确认模拟器处于在线状态且 App 正在运行。")
            return []

        corpus = (
            get_chat_message_corpus(corpus_file, include_case_id=include_case_id)
            if use_csv_data
            else []
        )
        corpus_len = len(corpus)
        step = max(1, corpus_len // len(active_clients)) if (shard_corpus and corpus_len > 0) else 0

        total_cluster_msgs = sum(len(c.targets) * count_per_target for c in active_clients)
        content_mode = (
            f"消息文件原文 ({corpus_file}, 共 {corpus_len:,} 条)"
            if use_csv_data
            else "内置测试标头"
        )
        prefix_tags = []
        if include_case_id:
            prefix_tags.append("case_id")
        if include_seq_prefix:
            prefix_tags.append("#SEQ")
        prefix_desc = f"附加前缀: {'+'.join(prefix_tags)}" if prefix_tags else "纯正原文 (无人工前缀)"

        print(f"💥 [多机集群协同开火] {len(active_clients)} 台健康设备启动齐步矩阵压测！")
        print(f"   🎯 调度模式: 设备专属群聊对齐 + 公共单聊并发 (已自动隔离离线设备)")
        print(f"   📂 消息内容数据源: {content_mode} | {prefix_desc} | 集群分片错峰: {'开启' if (shard_corpus and use_csv_data) else '关闭'}")
        print(f"   🚀 批处理管道: 开启 (Batch={batch_size} 条/RPC, 批次间防爆微延时: {delay_between_batches*1000:.0f}ms)")
        print(f"   🛡️ 会话保序屏障: {'开启 (在途排空防超车)' if enforce_fifo_order else '关闭'}")
        print(f"   📦 单机单会话配额: {count_per_target:,} 条")
        print(f"   🌊 全集群总消息投放量: {total_cluster_msgs:,} 条真实消息")
        print("--------------------------------------------------")

        start_time = time.time()
        tasks = [
            c.send_matrix(
                count_per_target=count_per_target,
                concurrency=self.concurrency_per_device,
                batch_size=batch_size,
                report_interval=report_interval,
                delay_between_msg=delay_between_batches,
                max_pace=max_pace,
                high_watermark=high_watermark,
                low_watermark=low_watermark,
                use_csv_data=use_csv_data,
                corpus_file=corpus_file,
                corpus_offset=(idx * step) % corpus_len if (shard_corpus and corpus_len > 0) else 0,
                shard_targets_corpus=shard_corpus,
                include_case_id=include_case_id,
                include_seq_prefix=include_seq_prefix,
                enforce_fifo_order=enforce_fifo_order,
                skip_local_db=skip_local_db,
                persist_first_message=persist_first_message,
                custom_messages=custom_messages,
                progress_callback=progress_callback,
            )
            for idx, c in enumerate(active_clients)
        ]
        results = await asyncio.gather(*tasks, return_exceptions=True)
        total_time = max(0.001, time.time() - start_time)

        # 聚合全集群战报看板
        total_sent = 0
        total_success = 0
        total_fail = 0
        for i, r in enumerate(results):
            if isinstance(r, Exception):
                print(f"❌ [集群异常] 设备任务 {i + 1} 发生异常: {r}")
            elif isinstance(r, dict):
                total_sent += r.get("total_sent", 0)
                total_success += r.get("success", 0)
                total_fail += r.get("fail", 0)

        cluster_tps = total_sent / total_time
        print("\n==================================================")
        print("🏆 [多设备分布式集群协同压测总战报]")
        print(f"  📱 参战设备总数: {len(self.clients)} 台模拟器集群")
        print(f"  🎯 压测运行模式: 设备专属群独立映射 + 公共会话齐步并行")
        print(f"  📦 集群投放总量: {total_sent:,} 条")
        print(f"  ✅ 协议到达总量: {total_success:,} 条")
        print(f"  ❌ 发送受阻总量: {total_fail:,} 条")
        print(f"  ⏱️ 集群总运行时长: {total_time:.2f} 秒")
        print(f"  ⚡ 集群综合并发吞吐 (TPS): {cluster_tps:,.1f} msg/s")
        print("==================================================")
        return results

    async def stop(self) -> None:
        """关闭集群并断开所有设备的 Frida 注入长连接桥。"""
        await asyncio.gather(*(c.stop() for c in self.clients))


# ---------------------------------------------------------------------------
# 5. 会话目标统一管理中心 (SessionTargetManager)
# ---------------------------------------------------------------------------
class SessionTargetManager:
    """压测会话策略与目标配置智能管理器 (基于框架统一 data_loader 驱动与 SQLite 动态自发现)."""

    CONFIG_FILE_NAME: str = "im_targets.yaml"

    @classmethod
    def _get_online_adb_devices(cls) -> Set[str]:
        """获取当前在线 (device 状态) 的 ADB 设备 ID 集合，避免阻塞探测离线设备。"""
        try:
            res = subprocess.run(["adb", "devices"], capture_output=True, timeout=3.0)
            out = res.stdout.decode("utf-8", errors="replace")
            online: Set[str] = set()
            for line in out.splitlines()[1:]:
                parts = line.strip().split()
                if len(parts) >= 2 and parts[1] == "device":
                    online.add(parts[0])
            return online
        except Exception:
            return set()

    @classmethod
    def _get_active_meta_db_path(cls, device_id: str) -> str:
        """定位设备当前最新活跃账号对应的本地 SQLite meta 数据库路径。"""
        find_cmd = (
            f"adb -s {device_id} shell \"ls -dt /data/data/com.santiaotalk.im/databases/IM_Data/*/meta-wal "
            f"/data/data/com.santiaotalk.im/databases/IM_Data/*/meta 2>/dev/null\""
        )
        res = subprocess.run(find_cmd, shell=True, capture_output=True, timeout=3.0)
        for line in res.stdout.decode("utf-8", errors="replace").splitlines():
            p = line.strip()
            if p:
                return p[:-4] if p.endswith("-wal") else p
        return ""

    @classmethod
    def find_local_exported_meta_db(
        cls,
        device_id: str,
        base_dir: Optional[Path] = None,
    ) -> Optional[Path]:
        """定位由 export_im_database.py 导出至 local_databases/<UDID>/ 的主活跃账号 meta 数据库。"""
        safe_udid = re.sub(r'[\x00-\x1f\\/:*?"<>|\r\n\t]+', "_", str(device_id or "").strip()).strip(" .")
        if not safe_udid:
            return None
        if base_dir is not None:
            candidate_roots = [base_dir.resolve()]
        else:
            candidate_roots = []
            try:
                from config import WRITABLE_ROOT as _WRITABLE_ROOT  # type: ignore
                w_db = (Path(_WRITABLE_ROOT) / "local_databases").resolve()
                candidate_roots.append(w_db)
            except Exception:
                pass
            p_db = (PROJECT_ROOT / "local_databases").resolve()
            if p_db not in candidate_roots:
                candidate_roots.append(p_db)

        priority_globs = (
            "用户账号数据/当前活跃账号_*/通讯录与好友会话.db",
            "用户账号数据/当前活跃账号_*/原始命名库/meta.db",
            "用户账号数据/*/通讯录与好友会话.db",
            "用户账号数据/*/原始命名库/meta.db",
            "原始沙盒全量备份/IM_Data/*/meta",
            "raw_databases/IM_Data/*/meta",
        )
        for db_root in candidate_roots:
            dev_dir = db_root / safe_udid
            if not dev_dir.is_dir():
                continue
            for pat in priority_globs:
                hits = sorted(
                    (p for p in dev_dir.glob(pat) if p.is_file()),
                    key=lambda p: p.stat().st_mtime,
                    reverse=True,
                )
                if hits:
                    return hits[0]
        return None

    _run_as_meta_cache: Dict[str, Tuple[float, Path]] = {}

    @staticmethod
    def _decode_open_id_to_chat_id(open_id: str) -> str:
        """将 group_table.group_id (32 位 Base64URL DES-CBC 密文) 精确还原为 sendTextMessage 所需的 19 位数字 chat_id。

        算法与客户端 com.network.lib.mobile.LocalIdentityConverter 完全一致：
        DES/CBC/PKCS5Padding (key=iv=b"klohjmz_")，解密后每位数字字节 (0x00~0x09) 与 0x30 异或还原为 ASCII 数字。
        """
        s = (open_id or "").strip()
        if not s:
            return ""
        if s.isdigit():
            return s
        des_cls = None
        try:
            from Crypto.Cipher import DES as _DES  # type: ignore
            des_cls = _DES
        except ImportError:
            try:
                from Cryptodome.Cipher import DES as _DES  # type: ignore
                des_cls = _DES
            except ImportError:
                return ""
        try:
            import base64
            raw = base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))
            if not raw or len(raw) % 8 != 0:
                return ""
            key = b"klohjmz_"
            pt = des_cls.new(key, des_cls.MODE_CBC, iv=key).decrypt(raw)
            pad_len = pt[-1]
            if 1 <= pad_len <= 8 and pt[-pad_len:] == bytes([pad_len]) * pad_len:
                pt = pt[:-pad_len]
            if pt and all(b <= 9 for b in pt):
                return bytes(b | 0x30 for b in pt).decode("ascii")
            txt = pt.decode("utf-8", errors="ignore").strip()
            return txt if txt.isdigit() else ""
        except Exception:
            return ""

    @classmethod
    def _query_local_sqlite_file(cls, db_path: Path, sql: str) -> List[str]:
        """使用 Python 标准库 sqlite3 只读查询本地数据库文件，返回按 | 分隔的行列表。"""
        try:
            conn = sqlite3.connect(f"file:{db_path.resolve()}?mode=ro", uri=True, timeout=3.0)
            try:
                cur = conn.cursor()
                cur.execute(sql.strip().rstrip(";"))
                rows = cur.fetchall()
            finally:
                conn.close()
            return ["|".join("" if col is None else str(col) for col in row) for row in rows]
        except Exception as exc:
            print(f"⚠️ [本地库查询] 查询 {db_path.name} 失败: {exc}")
            return []

    @classmethod
    def _pull_live_meta_db_via_run_as(
        cls,
        device_id: str,
        package: str = "com.santiaotalk.im",
        ttl_sec: float = 10.0,
    ) -> Optional[Path]:
        """免 Root debuggable 真机实时拉取当前活跃账号 meta 库（含 -wal/-shm）到临时目录，确保与当前登录号 100% 同步。"""
        now = time.time()
        cached = cls._run_as_meta_cache.get(device_id)
        if cached and (now - cached[0]) < ttl_sec and cached[1].is_file():
            return cached[1]

        ls_res = subprocess.run(
            [
                "adb", "-s", device_id, "shell",
                f"run-as {package} sh -c 'ls -t databases/IM_Data/*/meta-wal databases/IM_Data/*/meta 2>/dev/null'",
            ],
            capture_output=True,
            timeout=4.0,
        )
        if ls_res.returncode != 0:
            return None
        rel_meta = ""
        for line in ls_res.stdout.decode("utf-8", errors="replace").splitlines():
            p = line.strip()
            if p and p.startswith("databases/IM_Data/"):
                rel_meta = p[:-4] if p.endswith("-wal") else p
                break
        if not rel_meta:
            return None

        import tempfile
        safe_udid = re.sub(r'[\x00-\x1f\\/:*?"<>|\r\n\t]+', "_", str(device_id or "").strip()).strip(" .")
        tmp_dir = Path(tempfile.gettempdir()) / "santiao_live_meta" / safe_udid
        tmp_dir.mkdir(parents=True, exist_ok=True)
        local_meta = tmp_dir / "meta"

        # 拉取主库与 WAL/SHM 附属文件（避免漏掉未 checkpoint 的最新登录账号与群聊）
        pulled_main = False
        for suffix in ("", "-wal", "-shm"):
            target_file = tmp_dir / f"meta{suffix}"
            res = subprocess.run(
                ["adb", "-s", device_id, "exec-out", f"run-as {package} cat {rel_meta}{suffix}"],
                capture_output=True,
                timeout=8.0,
            )
            if res.returncode == 0 and res.stdout:
                if suffix == "" and not res.stdout.startswith(b"SQLite format 3\x00"):
                    return None
                target_file.write_bytes(res.stdout)
                if suffix == "":
                    pulled_main = True
            elif target_file.exists():
                try:
                    target_file.unlink()
                except OSError:
                    pass

        if not pulled_main or not local_meta.is_file():
            return None
        cls._run_as_meta_cache[device_id] = (time.time(), local_meta)
        return local_meta

    @classmethod
    def query_local_exported_sqlite(
        cls,
        device_id: str,
        sql: str,
        base_dir: Optional[Path] = None,
    ) -> List[str]:
        """使用 Python 标准库 sqlite3 只读查询 local_databases/<UDID>/ 导出库（免 Root，与 adb sqlite3 同格式）。"""
        db_path = cls.find_local_exported_meta_db(device_id, base_dir=base_dir)
        if db_path is None:
            return []
        return cls._query_local_sqlite_file(db_path, sql)

    @classmethod
    def _query_device_sqlite_with_status(
        cls,
        device_id: str,
        sql: str,
        timeout: float = 4.0,
    ) -> Tuple[List[str], bool]:
        """在线只读查询设备活跃账号 meta 库，返回 (行列表, 在线库是否可达)。

        当在线库可达但查询 0 行时返回 ([], True)，调用方据此严禁误回退到过期旧账号的本地导出库。
        """
        db_path = cls._get_active_meta_db_path(device_id)
        if db_path:
            cmd = ["adb", "-s", device_id, "shell", f"sqlite3 {db_path}"]
            res_query = subprocess.run(
                cmd,
                input=(sql.strip().rstrip(";") + ";\n").encode("utf-8"),
                capture_output=True,
                timeout=timeout,
            )
            if res_query.returncode == 0:
                out = res_query.stdout.decode("utf-8", errors="replace").strip()
                lines = [ln.strip() for ln in out.splitlines() if ln.strip()] if out else []
                return lines, True

        live_meta = cls._pull_live_meta_db_via_run_as(device_id)
        if live_meta is not None:
            return cls._query_local_sqlite_file(live_meta, sql), True
        return [], False

    @classmethod
    def _run_device_sqlite(cls, device_id: str, sql: str, timeout: float = 4.0) -> List[str]:
        """在线只读查询设备活跃账号 meta 库：Root 设备直连 adb sqlite3，未 Root debuggable 真机自动走 run-as 实时快照。"""
        lines, _ = cls._query_device_sqlite_with_status(device_id, sql, timeout=timeout)
        return lines

    @classmethod
    def discover_current_user_from_sqlite(
        cls,
        device_id: str,
        prefer_local_db: bool = False,
    ) -> Optional[Tuple[str, str, str]]:
        """读取当前登录账号的 meta 库 user 表返回 (cust_id, name, mobile)，仅在在线库不可达时回退本地导出库。"""
        sql = "SELECT cust_id, username, mobile FROM user WHERE cust_id != '' LIMIT 1;"
        try:
            if prefer_local_db:
                lines = cls.query_local_exported_sqlite(device_id, sql)
            else:
                lines, live_ok = cls._query_device_sqlite_with_status(device_id, sql, timeout=4.0)
                if not live_ok:
                    lines = cls.query_local_exported_sqlite(device_id, sql)
            if not lines:
                return None
            parts = lines[0].split("|")
            if len(parts) >= 1 and parts[0]:
                cust_id = parts[0]
                username = parts[1] if len(parts) >= 2 else ""
                mobile = parts[2] if len(parts) >= 3 else ""
                name = username or mobile or cust_id
                return (cust_id, name, mobile or name)
            return None
        except Exception as e:
            print(f"⚠️ [账号自发现] 从设备 {device_id} 读取当前登录账号失败，将使用静态兜底: {e}")
            return None

    @classmethod
    def discover_groups_from_sqlite(
        cls,
        device_id: str = "emulator-5562",
        pattern_prefix: str = "离线群",
        max_groups: int = 50,
        prefer_local_db: bool = False,
    ) -> List[SessionTarget]:
        """合并查询 conversation (最近活跃会话) 与 group_table (全部已加入/创建群聊) 并精确还原 19 位数字 chat_id。

        - conversation 中排除 default1 / 已解散僵尸群；
        - group_table (group_status=1) 中的 32 位加密 group_id 通过 LocalIdentityConverter 同款 DES-CBC 还原为真实数字 chat_id；
        - 按真实数字 chat_id 去重，优先保留 conversation 中的活跃顺序，彻底解决新装/冷启设备会话列表群数少于通讯录群数的问题。
        """
        try:
            prefix = (pattern_prefix or "").strip()
            safe_prefix = prefix.replace("'", "''")
            conv_filter = f"conv_name LIKE '%{safe_prefix}%'" if safe_prefix else "1=1"
            gt_filter = f"group_name LIKE '%{safe_prefix}%'" if safe_prefix else "1=1"
            conv_order = "conv_name ASC" if safe_prefix else "last_msg_time DESC"
            gt_order = "group_name ASC" if safe_prefix else "updated_time DESC, id DESC"

            sql_conv = (
                f"SELECT conv_id, conv_name, is_top FROM conversation "
                f"WHERE conv_type=2 AND state=1 AND status=1 "
                f"AND conv_name != '' AND conv_name != 'default1' "
                f"AND last_msg_content NOT LIKE '%已解散该群聊%' "
                f"AND last_msg_content NOT LIKE '%移除群聊%' "
                f"AND last_msg_content NOT LIKE '%移出群%' "
                f"AND {conv_filter} "
                f"ORDER BY {conv_order} LIMIT {max_groups}"
            )
            sql_gt = (
                f"SELECT group_id, group_name, 0 FROM group_table "
                f"WHERE group_status=1 AND group_name != '' AND group_name != 'default1' "
                f"AND {gt_filter} "
                f"ORDER BY {gt_order} LIMIT {max_groups}"
            )

            if prefer_local_db:
                conv_lines = cls.query_local_exported_sqlite(device_id, sql_conv)
                gt_lines = cls.query_local_exported_sqlite(device_id, sql_gt)
            else:
                conv_lines, live_ok = cls._query_device_sqlite_with_status(device_id, sql_conv, timeout=4.0)
                if live_ok:
                    gt_lines, _ = cls._query_device_sqlite_with_status(device_id, sql_gt, timeout=4.0)
                else:
                    conv_lines = cls.query_local_exported_sqlite(device_id, sql_conv)
                    gt_lines = cls.query_local_exported_sqlite(device_id, sql_gt)

            merged: Dict[str, SessionTarget] = {}
            for item in conv_lines:
                parts = item.strip().split("|")
                if len(parts) >= 2 and parts[0] and parts[1]:
                    conv_id, conv_name = parts[0].strip(), parts[1].strip()
                    if not conv_id.isdigit():
                        continue
                    is_top = bool(int(parts[2])) if len(parts) >= 3 and parts[2].isdigit() else False
                    if conv_id not in merged:
                        merged[conv_id] = SessionTarget(
                            name=conv_name,
                            chat_type=ChatType.GROUP,
                            to_cust_id="0",
                            chat_id=conv_id,
                            is_top=is_top,
                        )

            for item in gt_lines:
                parts = item.strip().split("|")
                if len(parts) >= 2 and parts[0] and parts[1]:
                    raw_gid, group_name = parts[0].strip(), parts[1].strip()
                    chat_id = cls._decode_open_id_to_chat_id(raw_gid)
                    if not chat_id or chat_id in merged:
                        continue
                    merged[chat_id] = SessionTarget(
                        name=group_name,
                        chat_type=ChatType.GROUP,
                        to_cust_id="0",
                        chat_id=chat_id,
                        is_top=False,
                    )

            if not merged:
                return []

            targets = list(merged.values())
            if safe_prefix:
                targets.sort(
                    key=lambda t: (int(re.search(r"\d+", t.name).group()) if re.search(r"\d+", t.name) else 0, t.name)
                )
            return targets[:max_groups]
        except Exception as e:
            print(f"⚠️ [动态发现] 从设备 {device_id} 动态自发现会话失败: {e}")
            return []

    @classmethod
    def discover_friends_from_sqlite(
        cls,
        device_id: str = "emulator-5562",
        max_friends: int = 1000,
        prefer_local_db: bool = False,
    ) -> List[SessionTarget]:
        """读取 friend 表提取全部有效好友作为单聊目标（在线库可达时不串读过期导出库）。"""
        try:
            sql = (
                "SELECT cust_id, username, remark_name, mobile FROM friend "
                "WHERE relation_status=1 AND black_status=0 AND cust_id != '10000' AND length(cust_id) > 5 "
                f"ORDER BY cust_id ASC LIMIT {max_friends}"
            )
            if prefer_local_db:
                lines = cls.query_local_exported_sqlite(device_id, sql)
            else:
                lines, live_ok = cls._query_device_sqlite_with_status(device_id, sql, timeout=5.0)
                if not live_ok:
                    lines = cls.query_local_exported_sqlite(device_id, sql)
            if not lines:
                return []

            targets: List[SessionTarget] = []
            for item in lines:
                parts = item.strip().split("|")
                if len(parts) >= 1 and parts[0]:
                    cust_id = parts[0]
                    disp_name = (
                        parts[2] if len(parts) >= 3 and parts[2] else (
                            parts[1] if len(parts) >= 2 and parts[1] else (
                                parts[3] if len(parts) >= 4 and parts[3] else cust_id
                            )
                        )
                    )
                    targets.append(
                        SessionTarget(
                            name=disp_name,
                            chat_type=ChatType.SINGLE,
                            to_cust_id=cust_id,
                            chat_id="0",
                            is_top=False,
                        )
                    )
            return targets
        except Exception as e:
            print(f"⚠️ [动态发现] 从设备 {device_id} 动态自发现好友失败: {e}")
            return []

    @classmethod
    def resolve_manual_target(
        cls,
        raw_input: str,
        chat_type_str: str,
        device_id: str,
        remark_name: str = "",
    ) -> Tuple[Optional[SessionTarget], str]:
        """解析手动单目标输入：支持 19 位数字 ID、32 位加密 OpenID 或直接填群名称/好友昵称。"""
        query = (raw_input or "").strip()
        is_group = (chat_type_str or "").strip().upper() == "GROUP"
        if not query:
            return None, "手动目标模式下必须填写目标群名称/好友昵称，或 19 位数字 ID。"

        # 1. 纯数字直接按协议 ID 放行
        if query.isdigit():
            disp = (remark_name or "").strip() or query
            if is_group:
                return SessionTarget(name=disp, chat_type=ChatType.GROUP, to_cust_id="0", chat_id=query), ""
            return SessionTarget(name=disp, chat_type=ChatType.SINGLE, to_cust_id=query, chat_id="0"), ""

        # 2. 兼容 32 位 Base64URL OpenID，自动解密为真实 19 位数字 ID
        decoded_id = cls._decode_open_id_to_chat_id(query) if len(query) >= 20 and query.isascii() else ""
        if decoded_id and decoded_id.isdigit():
            disp = (remark_name or "").strip() or query
            if is_group:
                return SessionTarget(name=disp, chat_type=ChatType.GROUP, to_cust_id="0", chat_id=decoded_id), ""
            return SessionTarget(name=disp, chat_type=ChatType.SINGLE, to_cust_id=decoded_id, chat_id="0"), ""

        # 3. 群名称 -> 从设备实时数据库（conversation + group_table）反查 19 位数字 chat_id
        if is_group:
            candidates = cls.discover_groups_from_sqlite(
                device_id=device_id,
                pattern_prefix=query,
                max_groups=100,
                prefer_local_db=False,
            )
            exact = [c for c in candidates if c.name == query]
            if len(exact) == 1:
                disp = (remark_name or "").strip() or exact[0].name
                return SessionTarget(name=disp, chat_type=ChatType.GROUP, to_cust_id="0", chat_id=exact[0].chat_id), ""
            if len(exact) > 1:
                detail = "\n".join(f"   - {c.name} | chat_id: {c.chat_id}" for c in exact[:10])
                more = f"\n   ... 共 {len(exact)} 个同名群" if len(exact) > 10 else ""
                return (
                    None,
                    f"检测到 {len(exact)} 个完全同名的群聊「{query}」，为防止误发已拦截。"
                    f"请复制下方目标群的 19 位数字 chat_id 粘贴到【目标群/好友】框后再发送：\n{detail}{more}",
                )
            if len(candidates) == 1:
                disp = (remark_name or "").strip() or candidates[0].name
                return SessionTarget(name=disp, chat_type=ChatType.GROUP, to_cust_id="0", chat_id=candidates[0].chat_id), ""
            if len(candidates) > 1:
                detail = "\n".join(f"   - {c.name} | chat_id: {c.chat_id}" for c in candidates[:10])
                more = f"\n   ... 共 {len(candidates)} 个候选群" if len(candidates) > 10 else ""
                return (
                    None,
                    f"群名称「{query}」模糊命中 {len(candidates)} 个群聊，请输入完整群名称或直接粘贴 19 位数字 chat_id：\n{detail}{more}",
                )
            return (
                None,
                f"未在设备 {device_id} 当前账号的本地数据库中找到群聊「{query}」，请核对群名称或填写 19 位数字 GroupID。",
            )

        # 4. 好友昵称 / 备注名 / 手机号 -> 从设备实时数据库反查 19 位数字 cust_id（同名多命中同样拦截防误发）
        q_lower = query.lower()
        safe_q = query.replace("'", "''")
        sql_f = (
            "SELECT cust_id, username, remark_name, mobile FROM friend "
            "WHERE relation_status=1 AND black_status=0 AND cust_id != '10000' AND length(cust_id) > 5 "
            f"AND (remark_name LIKE '%{safe_q}%' OR username LIKE '%{safe_q}%' OR mobile LIKE '%{safe_q}%') "
            "LIMIT 50"
        )
        f_lines, live_ok = cls._query_device_sqlite_with_status(device_id, sql_f, timeout=4.0)
        if not live_ok:
            f_lines = cls.query_local_exported_sqlite(device_id, sql_f)

        # (cust_id, disp_name, extra_desc, is_exact)
        matched_rows: List[Tuple[str, str, str, bool]] = []
        seen_cids: Set[str] = set()
        for item in f_lines:
            parts = item.strip().split("|")
            if len(parts) < 1 or not parts[0].strip().isdigit():
                continue
            cid = parts[0].strip()
            if cid in seen_cids:
                continue
            seen_cids.add(cid)
            uname = parts[1].strip() if len(parts) >= 2 else ""
            rname = parts[2].strip() if len(parts) >= 3 else ""
            mob = parts[3].strip() if len(parts) >= 4 else ""
            disp_name = rname or uname or mob or cid
            extra_parts = [p for p in (f"备注:{rname}" if rname else "", f"昵称:{uname}" if uname else "", f"手机:{mob}" if mob else "") if p]
            is_exact = any(v.lower() == q_lower for v in (rname, uname, mob) if v)
            matched_rows.append((cid, disp_name, " / ".join(extra_parts) or disp_name, is_exact))

        if not matched_rows:
            friends = cls.discover_friends_from_sqlite(device_id=device_id, max_friends=2000, prefer_local_db=False)
            for f in friends:
                if f.to_cust_id in seen_cids:
                    continue
                if q_lower in f.name.lower():
                    seen_cids.add(f.to_cust_id)
                    matched_rows.append((f.to_cust_id, f.name, f.name, f.name.lower() == q_lower))

        exact_rows = [r for r in matched_rows if r[3]]
        if len(exact_rows) == 1:
            cid, disp_name, _, _ = exact_rows[0]
            disp = (remark_name or "").strip() or disp_name
            return SessionTarget(name=disp, chat_type=ChatType.SINGLE, to_cust_id=cid, chat_id="0"), ""
        if len(exact_rows) > 1:
            detail = "\n".join(f"   - {r[2]} | cust_id: {r[0]}" for r in exact_rows[:10])
            more = f"\n   ... 共 {len(exact_rows)} 位同名好友" if len(exact_rows) > 10 else ""
            return (
                None,
                f"检测到 {len(exact_rows)} 位完全同名的好友「{query}」，为防止误发已拦截。"
                f"请复制下方目标好友的 19 位数字 cust_id 粘贴到【目标群/好友】框后再发送：\n{detail}{more}",
            )
        if len(matched_rows) == 1:
            cid, disp_name, _, _ = matched_rows[0]
            disp = (remark_name or "").strip() or disp_name
            return SessionTarget(name=disp, chat_type=ChatType.SINGLE, to_cust_id=cid, chat_id="0"), ""
        if len(matched_rows) > 1:
            detail = "\n".join(f"   - {r[2]} | cust_id: {r[0]}" for r in matched_rows[:10])
            more = f"\n   ... 共 {len(matched_rows)} 位候选好友" if len(matched_rows) > 10 else ""
            return (
                None,
                f"好友名称「{query}」模糊命中 {len(matched_rows)} 位好友，请输入完整昵称/备注名或直接粘贴 19 位数字 cust_id：\n{detail}{more}",
            )
        return (
            None,
            f"未在设备 {device_id} 当前账号的本地数据库中找到好友「{query}」，请核对昵称/备注名或填写 19 位数字 CustID。",
        )

    @classmethod
    def load_cluster_targets(
        cls,
        config_name: Optional[str] = None,
        discovery_device_id: str = "emulator-5562",
        profile_override: Optional[str] = None,
        profile_overrides: Optional[Dict[str, Any]] = None,
    ) -> Tuple[List[DeviceAccountConfig], List[SessionTarget], bool]:
        """一站式装配集群设备与目标会话池 (复用框架统一 load_yaml_data 工具).

        Args:
            config_name: YAML 配置文件名（默认 im_targets.yaml）
            discovery_device_id: 用于动态发现群聊/好友的基准设备 ID
            profile_override: 可选临时覆盖激活的场景名（不修改 YAML 源文件）
            profile_overrides: 可选临时覆盖当前场景下的策略项（discovery_mode / pattern_prefix /
                max_groups / max_friends / shard_by_device / include_dedicated_group），仅内存生效

        Returns:
            Tuple[List[DeviceAccountConfig], List[SessionTarget], bool]:
                - device_configs: 包含或剥离专属群绑定的设备实体列表
                - common_targets: 待发送的目标会话池 (离线群/测试群/单聊)
                - shard_by_device: 是否开启多机分片发送 (每群单发送者)
        """
        # 直接复用 utils/file_reader/data_loader.py 现成工具，自动通过 find_file 在 config 目录检索加载
        file_name = config_name or cls.CONFIG_FILE_NAME
        try:
            cfg = load_yaml_data(file_name) or {}
        except Exception as e:
            print(f"⚠️ [配置管理器] 通过 load_yaml_data 加载配置失败 ({file_name}): {e}")
            cfg = {}
        active_profile_name = (profile_override or "").strip() or cfg.get("active_profile", "offline_groups")
        profiles = cfg.get("profiles", {})
        base_profile = profiles.get(active_profile_name, {})
        profile = dict(base_profile) if isinstance(base_profile, dict) else {}
        if isinstance(profile_overrides, dict):
            for k, v in profile_overrides.items():
                if v is not None:
                    profile[k] = v

        desc = profile.get("description", active_profile_name)
        mode = str(profile.get("discovery_mode", "auto") or "auto").strip().lower()
        pattern_prefix = str(profile.get("pattern_prefix", "") or "")
        max_groups = max(1, int(profile.get("max_groups", 50) or 50))
        shard_by_device = bool(profile.get("shard_by_device", True))
        include_dedicated = bool(profile.get("include_dedicated_group", False))

        print("\n==================================================")
        print(f"🎯 [会话配置中心] 当前激活场景: 【{active_profile_name}】 ({desc})")
        print(f"   ⚙️ 模式: {mode.upper()} | 前缀: '{pattern_prefix}' | 分片发送: {shard_by_device} | 包含设备专属群: {include_dedicated}")
        print("==================================================")

        # 1. 装配 5 台基准设备实体（优先从在线设备活跃 meta 库自发现当前登录账号，失败时回退静态兜底）
        dedicated_map = cfg.get("device_dedicated_groups", {})
        base_devices = [
            ("emulator-5562", "1500692599256551424", "测试050", "19200000050"),
            # ("emulator-5562", "1158096069641277440", "008628100000423", "008628100000423"),
            ("emulator-5564", "1500692599583707136", "测试051", "19200000051"),
            ("emulator-5566", "1500692599990554624", "测试052", "19200000052"),
            ("emulator-5568", "1500692600422567936", "测试053", "19200000053"),
            ("emulator-5572", "1500692600787472384", "测试054", "19200000054"),
        ]
        online_devices = cls._get_online_adb_devices()
        device_configs: List[DeviceAccountConfig] = []
        for dev_id, cust_id, name, mobile in base_devices:
            if dev_id in online_devices:
                live_user = cls.discover_current_user_from_sqlite(dev_id)
                if live_user is not None:
                    cust_id, name, mobile = live_user
                    print(f"🔄 [账号自发现] {dev_id} 已自动识别当前登录账号: {name} (CustID: {cust_id})")
            dedicated_group = None
            if include_dedicated and dev_id in dedicated_map:
                d_info = dedicated_map[dev_id]
                dedicated_group = SessionTarget(
                    name=d_info.get("name", "专属群"),
                    chat_type=ChatType.GROUP if d_info.get("chat_type") == "GROUP" else ChatType.SINGLE,
                    to_cust_id=d_info.get("to_cust_id", "0"),
                    chat_id=d_info.get("chat_id", "0"),
                    is_top=d_info.get("is_top", True),
                )
            device_configs.append(
                DeviceAccountConfig(
                    device_id=dev_id,
                    sender_cust_id=cust_id,
                    sender_name=name,
                    mobile=mobile,
                    dedicated_group=dedicated_group,
                )
            )

        # 2. 装配公共目标会话 (动态自发现/本地导出库优先，静态兜底)
        common_targets: List[SessionTarget] = []
        prefer_local = mode == "local_db"
        if active_profile_name == "single_chat" and mode in ("auto", "local_db"):
            max_friends = int(profile.get("max_friends", 1000) or 1000)
            discovered_friends = cls.discover_friends_from_sqlite(
                device_id=discovery_device_id,
                max_friends=max_friends,
                prefer_local_db=prefer_local,
            )
            if discovered_friends:
                common_targets = discovered_friends
                src_tag = "本地导出库" if prefer_local else "动态自发现"
                print(
                    f"✨ [{src_tag}] 成功从设备 【{discovery_device_id}】 提取 {len(common_targets)} 位真实好友作为单聊目标 "
                    f"(首位: {common_targets[0].name} ~ 末位: {common_targets[-1].name})"
                )
        elif mode in ("auto", "local_db"):
            discovered = cls.discover_groups_from_sqlite(
                device_id=discovery_device_id,
                pattern_prefix=pattern_prefix,
                max_groups=max_groups,
                prefer_local_db=prefer_local,
            )
            if discovered:
                common_targets = discovered
                src_tag = "本地导出库" if prefer_local else "动态自发现"
                print(
                    f"✨ [{src_tag}] 成功从设备 【{discovery_device_id}】 提取 {len(common_targets)} 个群聊最新真实 ID "
                    f"(范围: {common_targets[0].name} ~ {common_targets[-1].name})"
                )

        # 仅当显式指定 static 模式时才读取 YAML static_targets；
        # auto / local_db 未命中时严禁静默串发到旧模拟器的静态假群 ID！
        if mode == "static":
            raw_statics = cfg.get("static_targets", [])
            static_limit = (
                max(1, int(profile.get("max_friends", 1000) or 1000))
                if active_profile_name == "single_chat"
                else max_groups
            )
            for item in raw_statics:
                c_type_str = item.get("chat_type", "GROUP")
                c_type = ChatType.GROUP if c_type_str == "GROUP" else ChatType.SINGLE
                target_name = item.get("name", "")
                if pattern_prefix and c_type == ChatType.GROUP and pattern_prefix not in target_name:
                    continue
                if active_profile_name == "single_chat" and c_type != ChatType.SINGLE:
                    continue
                common_targets.append(
                    SessionTarget(
                        name=target_name,
                        chat_type=c_type,
                        to_cust_id=item.get("to_cust_id", "0"),
                        chat_id=item.get("chat_id", "0"),
                        is_top=item.get("is_top", False),
                    )
                )
                if len(common_targets) >= static_limit:
                    break
            print(f"📋 [静态配置模式] 已从 config/im_targets.yaml 装载 {len(common_targets)} 个静态目标会话")
        elif not common_targets:
            if active_profile_name != "single_chat" and pattern_prefix:
                sample_groups = cls.discover_groups_from_sqlite(
                    device_id=discovery_device_id,
                    pattern_prefix="",
                    max_groups=8,
                    prefer_local_db=prefer_local,
                )
                if sample_groups:
                    sample_names = "、".join(g.name for g in sample_groups[:6])
                    print(
                        f"⚠️ [动态发现未命中] 设备 【{discovery_device_id}】 当前账号不存在名称包含 '{pattern_prefix}' 的群聊；"
                        f"该账号真实群聊示例: [{sample_names}]。"
                        "请清空【群名匹配】或改填真实群名关键词（已拦截向 YAML 旧静态假群误发）。"
                    )
                else:
                    print(
                        f"⚠️ [动态发现未命中] 设备 【{discovery_device_id}】 当前账号未查询到任何真实群聊，"
                        "请确认设备已登录且已在群聊中（或先执行【导出本地数据库】）。"
                    )
            else:
                print(
                    f"⚠️ [动态发现未命中] 设备 【{discovery_device_id}】 未查询到匹配的真实会话"
                    "（已拦截向 YAML 旧静态假群误发）。"
                )

        return device_configs, common_targets, shard_by_device


# 惰性装配占位（避免外部模块 import im_client 时触发同步 ADB/SQLite 子进程阻塞）
CLUSTER_DEVICES: List[DeviceAccountConfig] = []
COMMON_SINGLE_TARGETS: List[SessionTarget] = []

_METRICS_LINE_PREFIX = "__IM_METRICS__"
_DISCOVER_LINE_PREFIX = "__IM_DISCOVER__"
_SUMMARY_LINE_PREFIX = "__IM_SUMMARY__"


def _emit_structured_event(prefix: str, payload: Dict[str, Any]) -> None:
    """向标准输出发射结构化 JSON 协议行（纯 ASCII 转义传输，彻底免疫 Windows 管道编码与孤立代理字符异常）。"""
    try:
        print(f"{prefix}{json.dumps(payload, ensure_ascii=True)}", flush=True)
    except Exception as exc:
        print(f"⚠️ [协议事件发射异常] {prefix}: {exc}", file=sys.stderr, flush=True)


def _discover_snapshot_json(
    profile_name: str = "",
    profile_overrides: Optional[Dict[str, Any]] = None,
    device_id: str = "",
) -> Dict[str, Any]:
    """实时扫描当前真正处于 ADB 在线状态的设备与目标会话（严禁混入未连接的固定离线模拟器）。"""
    online = sorted(
        SessionTargetManager._get_online_adb_devices(),
        key=lambda d: (d.startswith("emulator-") or d.startswith("127.0.0.1:"), d),
    )
    req_dev = device_id.strip()
    if req_dev and req_dev in online:
        discovery_dev = req_dev
    elif online:
        discovery_dev = online[0]
        if req_dev:
            print(f"🔀 [设备探测] 所选设备 {req_dev} 当前不在线，已自动切换至在线设备 {discovery_dev} 同步会话")
    else:
        discovery_dev = ""

    dev_cfg_map: Dict[str, DeviceAccountConfig] = {}
    targets: List[SessionTarget] = []
    shard_groups = False
    if discovery_dev:
        dev_cfgs, targets, shard_groups = SessionTargetManager.load_cluster_targets(
            discovery_device_id=discovery_dev,
            profile_override=profile_name or None,
            profile_overrides=profile_overrides,
        )
        dev_cfg_map = {d.device_id: d for d in dev_cfgs}

    devices_info: List[Dict[str, Any]] = []
    for dev_id in online:
        live = SessionTargetManager.discover_current_user_from_sqlite(dev_id)
        cfg_d = dev_cfg_map.get(dev_id)
        devices_info.append({
            "device_id": dev_id,
            "sender_cust_id": (live[0] if live else (cfg_d.sender_cust_id if cfg_d else "")),
            "sender_name": (live[1] if live else (cfg_d.sender_name if cfg_d else "")),
            "online": True,
            "dedicated_group": cfg_d.dedicated_group.name if (cfg_d and cfg_d.dedicated_group) else "",
        })
    return {
        "online_devices": online,
        "discovery_device": discovery_dev,
        "devices": devices_info,
        "shard_groups": shard_groups,
        "targets_count": len(targets),
        "targets_preview": [
            {
                "name": t.name,
                "chat_type": "GROUP" if t.chat_type == ChatType.GROUP else "SINGLE",
                "chat_id": t.chat_id,
                "to_cust_id": t.to_cust_id,
            }
            for t in targets[:30]
        ],
    }


async def _run_cli_task(task_cfg: Dict[str, Any]) -> int:
    """根据桌面端下发的 JSON 配置执行真实 IM 协议发消息/压测任务，并实时回报 KPI。"""
    run_mode = str(task_cfg.get("run_mode", "single")).lower()
    target_source = str(task_cfg.get("target_source", "profile")).lower()
    profile_name = str(task_cfg.get("profile", "")).strip()
    raw_profile_overrides = task_cfg.get("profile_overrides")
    profile_overrides: Optional[Dict[str, Any]] = (
        raw_profile_overrides if isinstance(raw_profile_overrides, dict) else None
    )
    device_id_override = str(task_cfg.get("device_id", "")).strip()

    content_source = str(task_cfg.get("content_source", "custom")).lower()
    custom_text_raw = str(task_cfg.get("custom_text", "")).strip()
    split_lines = bool(task_cfg.get("split_lines", False))
    corpus_file = str(task_cfg.get("corpus_file", "chat/chat_messages.csv")).strip() or "chat/chat_messages.csv"
    include_case_id = bool(task_cfg.get("include_case_id", True))
    include_seq_prefix = bool(task_cfg.get("include_seq_prefix", False))

    count_per_target = max(1, int(task_cfg.get("count_per_target", 20)))
    loop_send = bool(task_cfg.get("loop_send", False))
    loop_interval = max(0.5, float(task_cfg.get("loop_interval", 5.0)))

    batch_size = max(1, int(task_cfg.get("batch_size", 20)))
    delay_between_batches = max(0.0, float(task_cfg.get("delay_between_batches", 0.2)))
    high_watermark = max(1, int(task_cfg.get("high_watermark", 50)))
    low_watermark = max(0, min(high_watermark, int(task_cfg.get("low_watermark", 20))))
    max_pace = max(delay_between_batches, float(task_cfg.get("max_pace", 1.0)))
    skip_local_db = bool(task_cfg.get("skip_local_db", True))
    persist_first_message = bool(task_cfg.get("persist_first_message", True))
    enforce_fifo_order = bool(task_cfg.get("enforce_fifo_order", True))
    drain_offline = bool(task_cfg.get("drain_offline", True))

    # 准备发送内容（自定义文本优先于语料文件）
    use_csv_data = content_source == "corpus"
    custom_messages: Optional[List[str]] = None
    if not use_csv_data:
        if split_lines:
            lines = [ln.strip() for ln in custom_text_raw.splitlines() if ln.strip()]
            custom_messages = lines if lines else [custom_text_raw]
        else:
            custom_messages = [custom_text_raw] if custom_text_raw else []
        if not custom_messages:
            print("❌ 自定义消息内容为空，请先输入要发送的文本。", flush=True)
            return 2

    # 实时聚合各设备 KPI 回传桌面端，并采样吞吐序列供战报曲线使用
    per_device_state: Dict[str, Dict[str, Any]] = {}
    task_start = time.time()
    started_at_str = time.strftime("%Y-%m-%d %H:%M:%S")
    total_ready_devices = 0
    total_planned_devices = 1
    current_round = 1
    tps_series: List[float] = []
    peak_tps = 0.0
    total_sent_acc = 0
    total_success_acc = 0
    total_fail_acc = 0
    total_retried_acc = 0
    target_detail_rows: Dict[Tuple[str, str, str], List[int]] = {}

    def _record_tps(val: float) -> None:
        nonlocal peak_tps
        clean_v = max(0.0, round(float(val), 1))
        if clean_v > peak_tps:
            peak_tps = clean_v
        tps_series.append(clean_v)
        if len(tps_series) > 120:
            # 均匀降采样，避免超长通宵压测占用内存
            tps_series[:] = tps_series[::2]

    def _accumulate_device_result(
        dev_id: str,
        targets_list: List[SessionTarget],
        res_dict: Optional[Dict[str, Any]],
    ) -> None:
        nonlocal total_sent_acc, total_success_acc, total_fail_acc, total_retried_acc
        if not isinstance(res_dict, dict):
            return
        total_sent_acc += int(res_dict.get("total_sent", 0))
        total_success_acc += int(res_dict.get("success", 0))
        total_fail_acc += int(res_dict.get("fail", 0))
        total_retried_acc += int(res_dict.get("retried", 0))
        dist = res_dict.get("distribution") or {}
        type_map = {
            t.name: ("群聊" if t.chat_type == ChatType.GROUP else "单聊")
            for t in targets_list
        }
        seen_names: Set[str] = set()
        for t in targets_list:
            key = (dev_id, t.name, type_map.get(t.name, "会话"))
            slot = target_detail_rows.setdefault(key, [0, 0])
            slot[0] += count_per_target
            slot[1] += int(dist.get(t.name, 0))
            seen_names.add(t.name)
        for t_name, succ in dist.items():
            if t_name not in seen_names:
                key = (dev_id, str(t_name), type_map.get(str(t_name), "会话"))
                slot = target_detail_rows.setdefault(key, [0, 0])
                slot[0] += count_per_target
                slot[1] += int(succ)

    def _emit_run_summary(final_status_override: Optional[str] = None, error_note: str = "") -> None:
        elapsed_sec = max(0.01, time.time() - task_start)
        avg_tps = round(total_sent_acc / elapsed_sec, 1) if total_sent_acc > 0 else 0.0
        if avg_tps > 0 and not tps_series:
            _record_tps(avg_tps)
        success_rate = (total_success_acc / total_sent_acc * 100.0) if total_sent_acc > 0 else 0.0

        if final_status_override:
            status = final_status_override
        elif total_sent_acc == 0:
            status = "failed"
        elif total_fail_acc == 0 and total_success_acc >= total_sent_acc:
            status = "passed"
        elif total_success_acc > 0:
            status = "partial"
        else:
            status = "failed"

        if error_note:
            headline = error_note
        elif status == "passed":
            headline = (
                f"验收通过：共发送 {total_sent_acc:,} 条，全部送达（成功率 100.0%），"
                f"平均吞吐 {avg_tps:,.1f} msg/s"
            )
        elif status == "partial":
            headline = (
                f"部分失败：成功 {total_success_acc:,} / {total_sent_acc:,} 条"
                f"（失败 {total_fail_acc:,}，重试 {total_retried_acc:,}，成功率 {success_rate:.1f}%）"
            )
        else:
            headline = f"执行失败：成功 {total_success_acc:,} / {total_sent_acc:,} 条，请检查设备与日志"

        rows: List[List[Any]] = []
        for (dev_id, t_name, c_type), (exp_cnt, succ_cnt) in target_detail_rows.items():
            if succ_cnt >= exp_cnt and exp_cnt > 0:
                row_status = "通过"
            elif succ_cnt > 0:
                row_status = f"缺 {max(0, exp_cnt - succ_cnt)} 条"
            else:
                row_status = "失败"
            rows.append([dev_id, t_name, c_type, exp_cnt, succ_cnt, row_status])

        _emit_structured_event(_SUMMARY_LINE_PREFIX, {
            "tool_id": "im_send",
            "tool_name": "协议发消息压测",
            "status": status,
            "headline": headline,
            "started_at": started_at_str,
            "finished_at": time.strftime("%Y-%m-%d %H:%M:%S"),
            "duration_seconds": round(elapsed_sec, 2),
            "metrics": [
                {"label": "成功 / 总量", "value": f"{total_success_acc:,} / {total_sent_acc:,}"},
                {"label": "成功率", "value": f"{success_rate:.1f}%"},
                {"label": "平均吞吐", "value": f"{avg_tps:,.1f} msg/s"},
                {"label": "峰值吞吐", "value": f"{max(peak_tps, avg_tps):,.1f} msg/s"},
            ],
            "columns": ["发送设备", "目标会话", "类型", "预期条数", "成功条数", "结果"],
            "rows": rows,
            "tps_series": list(tps_series),
            "config_snapshot": {
                "run_mode": run_mode,
                "target_source": target_source,
                "profile": profile_name,
                "count_per_target": count_per_target,
                "batch_size": batch_size,
                "skip_local_db": skip_local_db,
            },
        })

    def _on_progress(stat: Dict[str, Any]) -> None:
        dev_key = str(stat.get("device_id", "default"))
        per_device_state[dev_key] = stat
        agg_completed = sum(int(s.get("completed", 0)) for s in per_device_state.values())
        agg_total = sum(int(s.get("total", 0)) for s in per_device_state.values())
        agg_success = sum(int(s.get("success", 0)) for s in per_device_state.values())
        agg_fail = sum(int(s.get("fail", 0)) for s in per_device_state.values())
        agg_retried = sum(int(s.get("retried", 0)) for s in per_device_state.values())
        agg_tps = round(sum(float(s.get("tps", 0.0)) for s in per_device_state.values()), 1)
        agg_inflight = sum(int(s.get("inflight", 0)) for s in per_device_state.values())
        _record_tps(agg_tps)
        _emit_structured_event(_METRICS_LINE_PREFIX, {
            "ready_devices": total_ready_devices,
            "total_devices": total_planned_devices,
            "completed": agg_completed,
            "total": agg_total,
            "success": agg_success,
            "fail": agg_fail,
            "retried": agg_retried,
            "tps": agg_tps,
            "inflight": agg_inflight,
            "round": current_round,
            "elapsed": round(time.time() - task_start, 2),
        })

    online_devs = sorted(SessionTargetManager._get_online_adb_devices())
    discovery_dev = device_id_override or (online_devs[0] if online_devs else "emulator-5562")

    # 装配目标会话（手动模式支持直接填群名称/好友昵称或 19 位数字 ID）
    manual_target: Optional[SessionTarget] = None
    if target_source == "manual":
        m_type = str(task_cfg.get("manual_chat_type", "SINGLE")).upper()
        m_id = str(task_cfg.get("manual_target_id", "")).strip()
        m_remark = str(task_cfg.get("manual_target_name", "")).strip()
        manual_target, resolve_err = SessionTargetManager.resolve_manual_target(
            raw_input=m_id,
            chat_type_str=m_type,
            device_id=discovery_dev,
            remark_name=m_remark,
        )
        if manual_target is None:
            print(f"❌ {resolve_err}", flush=True)
            _emit_run_summary("failed", resolve_err)
            return 2
        if not m_id.isdigit():
            real_id = manual_target.chat_id if manual_target.chat_type == ChatType.GROUP else manual_target.to_cust_id
            id_tag = "chat_id" if manual_target.chat_type == ChatType.GROUP else "to_cust_id"
            print(f"🔎 [手动目标解析] 已将「{m_id}」自动解析为真实 {id_tag}: {real_id} ({manual_target.name})", flush=True)

    report_interval = max(1, int(task_cfg.get("report_interval", min(200, batch_size))))

    if run_mode == "cluster":
        cluster_devs, common_targets, shard_groups = SessionTargetManager.load_cluster_targets(
            discovery_device_id=discovery_dev,
            profile_override=profile_name or None,
            profile_overrides=profile_overrides,
        )
        if manual_target is not None:
            common_targets = [manual_target]
            shard_groups = False
            cluster_devs = [
                DeviceAccountConfig(
                    device_id=d.device_id,
                    sender_cust_id=d.sender_cust_id,
                    sender_name=d.sender_name,
                    mobile=d.mobile,
                    dedicated_group=None,
                )
                for d in cluster_devs
            ]
        total_planned_devices = len(cluster_devs)
        cluster = IMClientCluster(
            device_configs=cluster_devs,
            common_targets=common_targets,
            concurrency_per_device=1,
            shard_group_targets=shard_groups,
        )
        try:
            if not await cluster.start():
                print("❌ 集群中无就绪设备，请确认模拟器/真机在线且 App 前台运行。", flush=True)
                _emit_run_summary("failed", "集群中无就绪设备，请确认模拟器/真机在线且 App 前台运行")
                return 1
            active_clients = [c for c in cluster.clients if c._is_started and c.bridge._is_ready]
            total_ready_devices = len(active_clients)
            _emit_structured_event(_METRICS_LINE_PREFIX, {
                "ready_devices": total_ready_devices,
                "total_devices": total_planned_devices,
                "completed": 0,
                "total": sum(len(c.targets) * count_per_target for c in active_clients),
                "success": 0,
                "fail": 0,
                "retried": 0,
                "tps": 0.0,
                "inflight": 0,
                "round": 1,
                "elapsed": 0.0,
            })
            if drain_offline:
                await cluster.drain_all_offline_sync(quiet_duration=2.0, max_timeout=12.0)
            while True:
                per_device_state.clear()
                if loop_send:
                    print(f"\n🔄 [集群循环压测 · 第 {current_round} 轮] 启动发送 ({time.strftime('%H:%M:%S')})", flush=True)
                round_results = await cluster.send_matrix(
                    count_per_target=count_per_target,
                    batch_size=batch_size,
                    report_interval=report_interval,
                    delay_between_batches=delay_between_batches,
                    high_watermark=high_watermark,
                    low_watermark=low_watermark,
                    max_pace=max_pace,
                    use_csv_data=use_csv_data,
                    corpus_file=corpus_file,
                    shard_corpus=False,
                    include_case_id=include_case_id,
                    include_seq_prefix=include_seq_prefix,
                    enforce_fifo_order=enforce_fifo_order,
                    skip_local_db=skip_local_db,
                    persist_first_message=(persist_first_message and current_round == 1),
                    custom_messages=custom_messages,
                    progress_callback=_on_progress,
                )
                for cli_obj, r_item in zip(active_clients, round_results or []):
                    if isinstance(r_item, dict):
                        _accumulate_device_result(cli_obj.device_id, cli_obj.targets, r_item)
                _emit_run_summary()
                if not loop_send:
                    break
                print(f"💤 [第 {current_round} 轮结束] 休眠 {loop_interval:.1f}s 后进入下一轮...", flush=True)
                current_round += 1
                await asyncio.sleep(loop_interval)
        finally:
            await cluster.stop()
        return 0

    # 单机模式：手动指定单目标时无需扫描整个 YAML 集群与全量群池，只识别目标设备自身账号
    if manual_target is not None:
        target_dev = discovery_dev
        live = SessionTargetManager.discover_current_user_from_sqlite(target_dev)
        single_cfg = DeviceAccountConfig(
            device_id=target_dev,
            sender_cust_id=live[0] if live else "0",
            sender_name=live[1] if live else target_dev,
            mobile=live[2] if live else "",
            dedicated_group=None,
        )
        if live:
            print(f"🔄 [单机账号] {target_dev} 当前登录账号: {single_cfg.sender_name} (CustID: {single_cfg.sender_cust_id})", flush=True)
        single_targets = [manual_target]
    else:
        cluster_devs, common_targets, _ = SessionTargetManager.load_cluster_targets(
            discovery_device_id=discovery_dev,
            profile_override=profile_name or None,
            profile_overrides=profile_overrides,
        )
        single_cfg = next((d for d in cluster_devs if d.device_id == device_id_override), None)
        if single_cfg is None:
            if device_id_override:
                live = SessionTargetManager.discover_current_user_from_sqlite(device_id_override)
                single_cfg = DeviceAccountConfig(
                    device_id=device_id_override,
                    sender_cust_id=live[0] if live else "0",
                    sender_name=live[1] if live else device_id_override,
                    mobile=live[2] if live else "",
                    dedicated_group=None,
                )
            else:
                single_cfg = cluster_devs[0]

        single_targets = ([single_cfg.dedicated_group] if single_cfg.dedicated_group else []) + [
            t for t in common_targets if t.to_cust_id != single_cfg.sender_cust_id
        ]

    if not single_targets:
        print("❌ 未匹配到任何可发送的目标会话，请检查场景配置或切换为手动指定目标。", flush=True)
        return 2

    total_planned_devices = 1
    client = IMClient(
        device_id=single_cfg.device_id,
        sender_cust_id=single_cfg.sender_cust_id,
        sender_name=single_cfg.sender_name,
        targets=single_targets,
    )
    try:
        if not await client.start():
            print(f"❌ 无法连接设备 {single_cfg.device_id} 的协议通道，请确认 App 前台运行且 frida-server 就绪。", flush=True)
            _emit_run_summary("failed", f"无法连接设备 {single_cfg.device_id} 的协议通道")
            return 1
        total_ready_devices = 1
        _emit_structured_event(_METRICS_LINE_PREFIX, {
            "ready_devices": 1,
            "total_devices": 1,
            "completed": 0,
            "total": len(single_targets) * count_per_target,
            "success": 0,
            "fail": 0,
            "retried": 0,
            "tps": 0.0,
            "inflight": 0,
            "round": 1,
            "elapsed": 0.0,
        })
        if drain_offline:
            await client.drain_offline_sync(quiet_duration=2.0, max_timeout=12.0)
        while True:
            per_device_state.clear()
            if loop_send:
                print(f"\n🔄 [单机循环压测 · 第 {current_round} 轮] 启动发送 ({time.strftime('%H:%M:%S')})", flush=True)
            single_res = await client.send_matrix(
                count_per_target=count_per_target,
                concurrency=1,
                batch_size=batch_size,
                report_interval=report_interval,
                delay_between_msg=delay_between_batches,
                high_watermark=high_watermark,
                low_watermark=low_watermark,
                max_pace=max_pace,
                use_csv_data=use_csv_data,
                corpus_file=corpus_file,
                include_case_id=include_case_id,
                include_seq_prefix=include_seq_prefix,
                enforce_fifo_order=enforce_fifo_order,
                skip_local_db=skip_local_db,
                persist_first_message=(persist_first_message and current_round == 1),
                custom_messages=custom_messages,
                progress_callback=_on_progress,
            )
            _accumulate_device_result(single_cfg.device_id, single_targets, single_res)
            _emit_run_summary()
            if not loop_send:
                break
            print(f"💤 [第 {current_round} 轮结束] 休眠 {loop_interval:.1f}s 后进入下一轮...", flush=True)
            current_round += 1
            await asyncio.sleep(loop_interval)
    finally:
        await client.stop()
    return 0


# ---------------------------------------------------------------------------
# 6. 入口执行：支持桌面端 CLI 调度模式与原有脚本直接运行模式
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="三条 IM 协议发消息与高并发压测引擎")
    parser.add_argument("--discover-json", action="store_true", help="探测在线设备与场景目标会话并输出 JSON")
    parser.add_argument("--discover-out", type=str, default="", help="将探测快照 JSON 额外写入指定文件路径")
    parser.add_argument("--device", type=str, default="", help="指定探测或执行的目标设备 UDID")
    parser.add_argument("--profile", type=str, default="", help="指定 im_targets.yaml 中的场景名")
    parser.add_argument("--profile-overrides-json", type=str, default="", help="运行期临时覆盖场景策略的 JSON 字符串")
    parser.add_argument("--task-json", type=str, default="", help="桌面端下发的任务配置 JSON 文件路径")
    cli_args, _ = parser.parse_known_args()

    if cli_args.discover_json:
        ov_dict: Optional[Dict[str, Any]] = None
        if cli_args.profile_overrides_json:
            try:
                parsed_ov = json.loads(cli_args.profile_overrides_json)
                if isinstance(parsed_ov, dict):
                    ov_dict = parsed_ov
            except Exception:
                ov_dict = None
        snap = _discover_snapshot_json(
            profile_name=cli_args.profile,
            profile_overrides=ov_dict,
            device_id=cli_args.device,
        )
        if cli_args.discover_out:
            try:
                Path(cli_args.discover_out).write_text(json.dumps(snap, ensure_ascii=True), encoding="utf-8")
            except Exception:
                pass
        _emit_structured_event(_DISCOVER_LINE_PREFIX, snap)
        sys.exit(0)

    if cli_args.task_json:
        try:
            task_payload = json.loads(Path(cli_args.task_json).read_text(encoding="utf-8"))
            exit_code = asyncio.run(_run_cli_task(task_payload))
            sys.exit(exit_code)
        except KeyboardInterrupt:
            sys.exit(0)
        except SystemExit:
            raise
        except Exception as exc:
            print(f"❌ [任务执行异常] {exc}", flush=True)
            sys.exit(1)

    async def main() -> None:
        # 消息文件路径（默认加载 data/chat/chat_messages.csv，也可切换为 .xlsx / .txt / 绝对路径）
        CORPUS_FILE = "chat/chat_messages.csv"

        print("==================================================")
        print("🚀 三条 IM 分布式多设备多会话高并发压测引擎")
        print(f"📚 消息语料: {CORPUS_FILE}（保留 case_id:原文 格式，不额外附加 #SEQ 前缀）")
        print("==================================================")

        # -------------------------------------------------------------
        # 运行模式开关：
        #   USE_CLUSTER = True  : 5 台模拟器设备集群协同【同时】压测
        #   USE_CLUSTER = False : 单台模拟器本地独立压测
        # -------------------------------------------------------------
        # USE_CLUSTER = True
        USE_CLUSTER = False

        # -------------------------------------------------------------
        # 循环发送控制开关（通宵/长稳压测专用）：
        #   LOOP_SEND = True  : 持续循环发送（一晚上不断轮次投递，按 Ctrl+C 停止）
        #   LOOP_SEND = False : 仅发送 1 轮后自动结束
        # -------------------------------------------------------------
        LOOP_SEND = False
        LOOP_INTERVAL_SECONDS = 5.0  # 每轮结束后的缓冲休眠时间（秒）

        # 每台设备对各自会话（专属群聊+公共单聊）单轮发送的消息数量（如设为 20 条）
        COUNT_PER_TARGET = 200
        # COUNT_PER_TARGET = 28572

        async def _run_with_loop(create_fn, start_fn, send_fn, stop_fn) -> None:
            """通用轮次执行器：支持单轮与通宵无限循环压测，异常断连时自动重建通道。"""
            instance = create_fn()
            try:
                if not await start_fn(instance):
                    return
                round_idx = 1
                while True:
                    if LOOP_SEND:
                        print(f"\n🔄 [通宵循环压测 · 第 {round_idx} 轮] 启动本轮发送 ({time.strftime('%Y-%m-%d %H:%M:%S')})")
                    try:
                        await send_fn(instance, round_idx)
                    except Exception as e:
                        print(f"⚠️ [第 {round_idx} 轮异常] {e}")
                        if not LOOP_SEND:
                            raise
                        await stop_fn(instance)
                        await asyncio.sleep(max(LOOP_INTERVAL_SECONDS, 5.0))
                        instance = create_fn()
                        await start_fn(instance)
                        round_idx += 1
                        continue

                    if not LOOP_SEND:
                        break
                    print(f"💤 [第 {round_idx} 轮结束] 休眠 {LOOP_INTERVAL_SECONDS:.1f}s 后进入第 {round_idx + 1} 轮...")
                    round_idx += 1
                    await asyncio.sleep(LOOP_INTERVAL_SECONDS)
            finally:
                await stop_fn(instance)

        if USE_CLUSTER:
            # =========================================================
            # 【集群模式】：5 台模拟器同时协同，各自对应专属群聊齐步开火
            # =========================================================
            cluster_devs, common_targets, shard_groups = SessionTargetManager.load_cluster_targets()

            def _create_cluster() -> IMClientCluster:
                return IMClientCluster(
                    device_configs=cluster_devs,
                    common_targets=common_targets,
                    concurrency_per_device=1,
                    shard_group_targets=shard_groups,
                )

            async def _start_cluster(cluster: IMClientCluster) -> bool:
                if not await cluster.start():
                    print("❌ 集群中无就绪设备，请检查模拟器与 frida-server。")
                    return False
                # 🛡️ 核心闸门：压测前自动执行全集群历史离线消息排空收敛预热 (保障 WCDB 与通道空闲)
                await cluster.drain_all_offline_sync(quiet_duration=2.5, max_timeout=15.0)
                return True

            async def _send_cluster(cluster: IMClientCluster, round_idx: int) -> None:
                results = await cluster.send_matrix(
                    count_per_target=COUNT_PER_TARGET,
                    # 分片后每群仅 1 个发送者，可放开到 10 条/批 + 100ms；全量模式保持保守节奏防服务端 500
                    batch_size=200,
                    report_interval=200,
                    delay_between_batches=0.02 if shard_groups else 0.1,
                    high_watermark=300,
                    low_watermark=150,
                    max_pace=0.3,
                    corpus_file=CORPUS_FILE,
                    shard_corpus=False,
                    include_case_id=True,
                    include_seq_prefix=False,
                    skip_local_db=True,
                    # 仅第 1 轮先正常落库展示会话，后续轮次全量走免落库通道避免本地 DB 膨胀
                    persist_first_message=(round_idx == 1),
                )
                if LOOP_SEND and not results:
                    raise RuntimeError("本轮无可用就绪设备，准备重建集群连接")

            await _run_with_loop(_create_cluster, _start_cluster, _send_cluster, lambda c: c.stop())

        else:
            # =========================================================
            # 【单机模式】：单台模拟器 (emulator-5562) 独立压测
            # =========================================================
            cluster_devs, common_targets, _ = SessionTargetManager.load_cluster_targets()
            single_cfg = cluster_devs[0]
            single_targets = ([single_cfg.dedicated_group] if single_cfg.dedicated_group else []) + [
                t for t in common_targets if t.to_cust_id != single_cfg.sender_cust_id
            ]

            def _create_single() -> IMClient:
                return IMClient(
                    device_id=single_cfg.device_id,
                    sender_cust_id=single_cfg.sender_cust_id,
                    sender_name=single_cfg.sender_name,
                    targets=single_targets,
                )

            async def _start_single(client: IMClient) -> bool:
                if not await client.start():
                    print("❌ 客户端启动失败，无法连接真机协议通道。")
                    return False
                # 🛡️ 核心闸门：压测前自动执行历史离线消息排空收敛预热 (保障 WCDB 与通道空闲)
                await client.drain_offline_sync(quiet_duration=2.5, max_timeout=15.0)
                return True

            async def _send_single(client: IMClient, round_idx: int) -> None:
                await client.send_matrix(
                    count_per_target=COUNT_PER_TARGET,
                    concurrency=1,              # 单设备单协程顺序流水线，杜绝锁争抢与 Socket 洪峰
                    batch_size=200,             # 批次大小（每批 10 条，平滑投递防网关限流断连）
                    report_interval=200,        # 打点间隔
                    delay_between_msg=0.2,      # 每批发送完成后固定停顿 0.5s，避免零间隔洪峰踢断长连接
                    high_watermark=50,          # 高水位线（与 batch_size=10 匹配，防止在途积压打爆缓冲区）
                    low_watermark=20,           # 低水位线（超过 20 条在途即等待服务端 ACK 回落）
                    max_pace=1.0,               # 退避休眠上限（必须 >= delay_between_msg，防止背压反向缩短间隔）
                    corpus_file=CORPUS_FILE,
                    include_case_id=True,
                    include_seq_prefix=False,
                    enforce_fifo_order=True,    # 开启单会话严格保序屏障
                    skip_local_db=True,         # 跳过发送端本地写库，彻底解决 1.7G WAL 膨胀与提速
                    persist_first_message=(round_idx == 1),
                )

            await _run_with_loop(_create_single, _start_single, _send_single, lambda c: c.stop())

        print("\n🎉 全流程压测任务圆满结束，已安全释放连接并返回终端。")
        os._exit(0)

    try:
        asyncio.run(main())
    except (KeyboardInterrupt, SystemExit):
        os._exit(0)
