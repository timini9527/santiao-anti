from __future__ import annotations

import json
import os
from collections.abc import Iterator, Sequence
from dataclasses import dataclass
from pathlib import Path
from typing import Any, List, Optional, Union, overload

import yaml

from config import CONFIG_DIR, DATA_DIR
from core.locator_manager import normalize_platform_name
from core.logger_utils import LogIcon, logger
from locators.chat.core.chat_locator import ChatLocator
from locators.home.home_locator import HomeLocator
from utils.account_pool import resolve_app_env

_CHAT_TARGETS_YAML: Path = Path(DATA_DIR) / "chat" / "chat_targets.yaml"
_DEVICES_YAML: Path = Path(CONFIG_DIR) / "devices.yaml"

# 文件级 mtime 缓存，避免高频读取磁盘同时支持修改 YAML 热生效
_YAML_CACHE: dict[Path, tuple[int, dict[str, Any]]] = {}
# 首次解析来源日志去重集合，防止循环访问属性时日志刷屏
_LOGGED_RESOLUTIONS: set[tuple[str, str, str, str, str]] = set()


def _load_yaml_cached(path: Path) -> dict[str, Any]:
    """按文件修改时间缓存读取 YAML，文件缺失或格式异常时返回空字典。"""
    try:
        mtime_ns = path.stat().st_mtime_ns
    except OSError:
        return {}

    cached = _YAML_CACHE.get(path)
    if cached is not None and cached[0] == mtime_ns:
        return cached[1]

    try:
        raw = yaml.safe_load(path.read_text(encoding="utf-8"))
        data = raw if isinstance(raw, dict) else {}
    except Exception as err:
        logger.warning(f"{LogIcon.WARN} [ChatTarget] 读取配置失败 ({path.name}): {err}")
        data = {}

    _YAML_CACHE[path] = (mtime_ns, data)
    return data


def _parse_web_receipt() -> dict[str, str]:
    """实时解析桌面端传入的 WEB_RECEIPT_DATA JSON，过滤空白值。"""
    receipt_str = (os.environ.get("WEB_RECEIPT_DATA") or "").strip()
    if not receipt_str:
        return {}
    try:
        raw = json.loads(receipt_str)
        if not isinstance(raw, dict):
            return {}
        return {
            str(k).strip(): str(v).strip()
            for k, v in raw.items()
            if v is not None and str(v).strip()
        }
    except Exception as err:
        logger.warning(f"{LogIcon.WARN} [ChatTarget] 解析 WEB_RECEIPT_DATA 失败，已忽略: {err}")
        return {}


def _resolve_platform_by_udid(udid: str) -> str:
    """根据桌面端传入的 REMOTE_UDID 反查 devices.yaml 中对应的平台名。"""
    clean_udid = udid.strip()
    if not clean_udid:
        return ""

    devices_cfg = _load_yaml_cached(_DEVICES_YAML)
    devices_root = devices_cfg.get("devices")
    if not isinstance(devices_root, dict):
        return ""

    for env_group in devices_root.values():
        if not isinstance(env_group, dict):
            continue
        for dev_cfg in env_group.values():
            if not isinstance(dev_cfg, dict):
                continue
            cfg_udid = str(dev_cfg.get("udid") or dev_cfg.get("appium:udid") or "").strip()
            if cfg_udid == clean_udid:
                raw_platform = str(dev_cfg.get("platformName") or dev_cfg.get("appium:platformName") or "").strip()
                if raw_platform:
                    return normalize_platform_name(raw_platform)
    return ""


def _resolve_target_platform() -> str:
    """
    解析当前运行目标平台（android / harmonyos / ios）。
    优先级：主控槽位 SENDER_PLATFORM > 桌面端 REMOTE_UDID 反查 devices.yaml > 环境变量 PLATFORM > devices.yaml current_platform > 'android'
    """
    sender_plat = (os.environ.get("SENDER_PLATFORM") or "").strip()
    if sender_plat:
        return normalize_platform_name(sender_plat)

    remote_udid = (os.environ.get("REMOTE_UDID") or "").strip()
    if remote_udid:
        inferred = _resolve_platform_by_udid(remote_udid)
        if inferred:
            return inferred

    platform_env = (os.environ.get("PLATFORM") or "").strip()
    if platform_env:
        return normalize_platform_name(platform_env)

    devices_cfg = _load_yaml_cached(_DEVICES_YAML)
    default_platform = str(devices_cfg.get("current_platform") or "").strip()
    return normalize_platform_name(default_platform or "android")


def _resolve_yaml_slot(
    app_env: str,
    platform: str,
    section: str,
    slot_key: str,
) -> tuple[dict[str, Any], str]:
    """
    从 chat_targets.yaml 读取指定环境与平台合并后的单个槽位配置。
    严禁跨环境静默回退（如 prod 缺失绝不回退到 test）。
    """
    all_cfg = _load_yaml_cached(_CHAT_TARGETS_YAML)
    env_block = all_cfg.get(app_env)
    if not isinstance(env_block, dict):
        return {}, ""

    merged: dict[str, Any] = {}
    source = ""

    default_block = env_block.get("default")
    if isinstance(default_block, dict):
        sec = default_block.get(section)
        if isinstance(sec, dict) and isinstance(sec.get(slot_key), dict):
            merged.update(sec[slot_key])
            source = f"chat_targets.yaml[{app_env}/default]"

    overrides = env_block.get("overrides")
    if isinstance(overrides, dict):
        plat_block = overrides.get(platform)
        if isinstance(plat_block, dict):
            sec = plat_block.get(section)
            if isinstance(sec, dict) and isinstance(sec.get(slot_key), dict):
                override_fields = {
                    k: v
                    for k, v in sec[slot_key].items()
                    if v is not None and (not isinstance(v, str) or v.strip())
                }
                if override_fields:
                    merged.update(override_fields)
                    source = f"chat_targets.yaml[{app_env}/overrides.{platform}]"

    return merged, source


def _resolve_yaml_batch(app_env: str, platform: str, section: str) -> list[dict[str, Any]]:
    """从 chat_targets.yaml 读取批量目标列表（优先平台非空覆写，未覆写时使用环境 default）。"""
    all_cfg = _load_yaml_cached(_CHAT_TARGETS_YAML)
    env_block = all_cfg.get(app_env)
    if not isinstance(env_block, dict):
        return []

    overrides = env_block.get("overrides")
    if isinstance(overrides, dict):
        plat_block = overrides.get(platform)
        if isinstance(plat_block, dict) and isinstance(plat_block.get(section), list):
            override_items = [item for item in plat_block[section] if isinstance(item, dict)]
            if override_items:
                return override_items

    default_block = env_block.get("default")
    if isinstance(default_block, dict) and isinstance(default_block.get(section), list):
        return [item for item in default_block[section] if isinstance(item, dict)]

    return []


class ChatSessionStrategy:
    """
    会话策略类：封装私聊联系人与群聊目标数据。

    支持两种使用模式：
    1. 动态槽位模式（传入 slot_section + slot_key）：按「桌面端环境变量 > WEB_RECEIPT_DATA >
       chat_targets.yaml[app_env].overrides[platform] > chat_targets.yaml[app_env].default」实时解析；
    2. 静态直传模式（直接传入 name / phone 等字段）：保留与历史手工构造方式完全兼容。
    """

    def __init__(
        self,
        desc: str,
        name: str = "",
        phone: str = "",
        st_id: str = "",
        is_admin: bool = False,
        notice_locator: Any = HomeLocator.CONVERSATION_MUTE_TEXT,
        top_locator: Any = HomeLocator.CONVERSATION_TOP_TEXT,
        delete_locator: Any = HomeLocator.CONVERSATION_DELETE_TEXT,
        *,
        slot_section: str = "",
        slot_key: str = "",
        env_key: str = "",
        receipt_key: str = "",
    ) -> None:
        self.desc = desc
        self._static_name = name
        self._static_phone = phone
        self._static_st_id = st_id
        self._static_is_admin = is_admin
        self.notice_locator = notice_locator
        self.top_locator = top_locator
        self.delete_locator = delete_locator
        self._slot_section = slot_section
        self._slot_key = slot_key
        self._env_key = env_key
        self._receipt_key = receipt_key

    def _is_dynamic(self) -> bool:
        return bool(self._slot_section and self._slot_key)

    def _resolve_fields(self, require_name: bool = False) -> dict[str, Any]:
        """实时解析当前环境、平台与桌面端覆盖后的最终字段字典。"""
        if not self._is_dynamic():
            return {
                "name": self._static_name,
                "phone": self._static_phone,
                "st_id": self._static_st_id,
                "is_admin": self._static_is_admin,
            }

        app_env = resolve_app_env()
        platform = _resolve_target_platform()
        yaml_entry, source = _resolve_yaml_slot(app_env, platform, self._slot_section, self._slot_key)

        resolved_name = str(yaml_entry.get("name") or "").strip()
        resolved_phone = str(yaml_entry.get("phone") or "").strip()
        resolved_st_id = str(yaml_entry.get("st_id") or "").strip()
        resolved_is_admin = bool(yaml_entry.get("is_admin", self._static_is_admin))

        # 优先级 2：桌面端 Web 回执表单（非空即覆写）
        if self._receipt_key:
            receipt = _parse_web_receipt()
            receipt_val = receipt.get(self._receipt_key, "")
            if receipt_val:
                resolved_name = receipt_val
                source = f"WEB_RECEIPT_DATA['{self._receipt_key}']"

        # 优先级 1：桌面端业务调试变量（最高，非空即覆写）
        if self._env_key:
            env_val = (os.environ.get(self._env_key) or "").strip()
            if env_val:
                resolved_name = env_val
                source = f"ENV:{self._env_key}"

        if require_name and not resolved_name:
            inject_tips = [x for x in (self._env_key, f"WEB_RECEIPT_DATA['{self._receipt_key}']" if self._receipt_key else "") if x]
            inject_hint = f"，或通过桌面端 {' / '.join(inject_tips)} 传入" if inject_tips else ""
            raise ValueError(
                f"环境 '{app_env}'（平台: {platform}）未配置会话目标 '{self._slot_key}'，"
                f"请在 data/chat/chat_targets.yaml 的 {app_env}.default.{self._slot_section}.{self._slot_key} 中填写"
                f"{inject_hint}。"
            )

        if resolved_name and source:
            log_sig = (self._slot_key, app_env, platform, resolved_name, source)
            if log_sig not in _LOGGED_RESOLUTIONS:
                _LOGGED_RESOLUTIONS.add(log_sig)
                logger.info(f"{LogIcon.SETUP} [ChatTarget] {self._slot_key} -> '{resolved_name}' (来源: {source})")

        return {
            "name": resolved_name,
            "phone": resolved_phone,
            "st_id": resolved_st_id,
            "is_admin": resolved_is_admin,
        }

    @property
    def name(self) -> str:
        """获取当前环境下解析后的会话名称（私聊昵称或群聊名）。"""
        return str(self._resolve_fields(require_name=True)["name"])

    @property
    def phone(self) -> str:
        """获取当前环境下解析后的联系人手机号。"""
        return str(self._resolve_fields(require_name=False)["phone"])

    @property
    def st_id(self) -> str:
        """获取当前环境下解析后的联系人 STID。"""
        return str(self._resolve_fields(require_name=False)["st_id"])

    @property
    def is_admin(self) -> bool:
        """获取当前会话是否为管理员/群主身份。"""
        return bool(self._resolve_fields(require_name=False)["is_admin"])

    def __str__(self) -> str:
        return self.desc

    def __repr__(self) -> str:
        if self._is_dynamic():
            return f"ChatSessionStrategy(desc={self.desc!r}, slot='{self._slot_section}.{self._slot_key}')"
        return f"ChatSessionStrategy(desc={self.desc!r}, name={self._static_name!r})"


class _DynamicTargetList(Sequence[ChatSessionStrategy]):
    """按当前业务环境与平台动态解析批量会话目标的只读序列代理。"""

    def __init__(self, section: str, desc: str, default_is_admin: bool = False) -> None:
        self._section = section
        self._desc = desc
        self._default_is_admin = default_is_admin

    def _materialize(self) -> list[ChatSessionStrategy]:
        app_env = resolve_app_env()
        platform = _resolve_target_platform()
        entries = _resolve_yaml_batch(app_env, platform, self._section)
        return [
            ChatSessionStrategy(
                desc=self._desc,
                name=str(item.get("name") or "").strip(),
                phone=str(item.get("phone") or "").strip(),
                st_id=str(item.get("st_id") or "").strip(),
                is_admin=bool(item.get("is_admin", self._default_is_admin)),
            )
            for item in entries
            if str(item.get("name") or "").strip()
        ]

    @overload
    def __getitem__(self, index: int) -> ChatSessionStrategy: ...

    @overload
    def __getitem__(self, index: slice) -> list[ChatSessionStrategy]: ...

    def __getitem__(self, index: int | slice) -> ChatSessionStrategy | list[ChatSessionStrategy]:
        return self._materialize()[index]

    def __len__(self) -> int:
        return len(self._materialize())

    def __iter__(self) -> Iterator[ChatSessionStrategy]:
        return iter(self._materialize())

    def __add__(self, other: Sequence[ChatSessionStrategy]) -> list[ChatSessionStrategy]:
        return self._materialize() + list(other)

    def __repr__(self) -> str:
        return repr(self._materialize())


# --- 1. 私聊目标槽位（数据来源：data/chat/chat_targets.yaml + 桌面端调试/回执覆盖） ---
PRIVATE_USER1 = ChatSessionStrategy(
    desc="私聊模式",
    slot_section="private_users",
    slot_key="PRIVATE_USER1",
    env_key="PRIVATE_CHAT_NAME",
)
PRIVATE_USER2 = ChatSessionStrategy(
    desc="私聊模式",
    slot_section="private_users",
    slot_key="PRIVATE_USER2",
    receipt_key="私聊用户1",
)
PRIVATE_USER3 = ChatSessionStrategy(
    desc="私聊模式",
    slot_section="private_users",
    slot_key="PRIVATE_USER3",
    receipt_key="私聊用户2",
)
PRIVATE_USER4 = ChatSessionStrategy(
    desc="私聊模式",
    slot_section="private_users",
    slot_key="PRIVATE_USER4",
    receipt_key="私聊用户3",
)
PRIVATE_USER5 = ChatSessionStrategy(
    desc="私聊模式",
    slot_section="private_users",
    slot_key="PRIVATE_USER5",
    receipt_key="私聊用户4",
)
PRIVATE_USER6 = ChatSessionStrategy(
    desc="私聊模式",
    slot_section="private_users",
    slot_key="PRIVATE_USER6",
    receipt_key="私聊用户5",
)
PRIVATE_USER7 = ChatSessionStrategy(
    desc="私聊模式",
    slot_section="private_users",
    slot_key="PRIVATE_USER7",
    receipt_key="私聊用户6",
)
PRIVATE_USER8 = ChatSessionStrategy(
    desc="私聊模式",
    slot_section="private_users",
    slot_key="PRIVATE_USER8",
    receipt_key="私聊用户7",
)

# 停用或注销用户（使用独立回执键，避免与正常私聊用户键名冲突）
PRIVATE_DISABLE1 = ChatSessionStrategy(
    desc="私聊模式",
    slot_section="disabled_users",
    slot_key="PRIVATE_DISABLE1",
    receipt_key="停用用户1",
)
PRIVATE_DISABLE2 = ChatSessionStrategy(
    desc="私聊模式",
    slot_section="disabled_users",
    slot_key="PRIVATE_DISABLE2",
    receipt_key="停用用户2",
)

# --- 2. 群聊目标槽位（补齐群聊名称 1~4 顺次映射，修复原群聊名称2断档） ---
GROUP_STRATEGY = ChatSessionStrategy(
    desc="群聊模式",
    is_admin=True,
    slot_section="groups",
    slot_key="GROUP_STRATEGY",
    env_key="GROUP_CHAT_NAME",
)
GROUP_STRATEGY2 = ChatSessionStrategy(
    desc="群聊模式",
    is_admin=True,
    slot_section="groups",
    slot_key="GROUP_STRATEGY2",
    receipt_key="群聊名称1",
)
GROUP_STRATEGY3 = ChatSessionStrategy(
    desc="群聊模式",
    is_admin=True,
    slot_section="groups",
    slot_key="GROUP_STRATEGY3",
    receipt_key="群聊名称2",
)
GROUP_STRATEGY4 = ChatSessionStrategy(
    desc="群聊模式",
    is_admin=True,
    slot_section="groups",
    slot_key="GROUP_STRATEGY4",
    receipt_key="群聊名称3",
)
GROUP_STRATEGY5 = ChatSessionStrategy(
    desc="群聊模式",
    is_admin=True,
    slot_section="groups",
    slot_key="GROUP_STRATEGY5",
    receipt_key="群聊名称4",
)

# 批量会话目标（按当前环境动态解析）
TEST_PRIVATE_USERS: Sequence[ChatSessionStrategy] = _DynamicTargetList(
    section="batch_private_users",
    desc="私聊模式",
)
TEST_GROUPS: Sequence[ChatSessionStrategy] = _DynamicTargetList(
    section="batch_groups",
    desc="群聊模式",
    default_is_admin=True,
)

# 3. 侧滑置顶策略
SLIDE_STRATEGY = ChatSessionStrategy(
    desc="侧滑模式",
    slot_section="slide_targets",
    slot_key="SLIDE_STRATEGY",
    receipt_key="侧滑会话",
)

# 3. 侧滑操作策略
@dataclass
class SlideSettingAction:
    story: str                      # 测试故事描述 (用于 Allure 报告)
    locator_attr: str               # 对应的定位器属性名 (如 notice_locator, top_locator)
    expected_menu_texts: List[str]  # 侧滑菜单中预期的文本选项列表
    get_status_method: str          # 获取当前状态的方法名
    expected_status: str            # 操作后预期的状态值 ("true" 或 "false")
    action_desc: str                # 动作简述 (用于测试用例命名或日志)

    def __str__(self):
        return self.action_desc

# 配置侧滑各项具体操作的参数，将这些实例推入测试用例中
SETTING_ACTIONS = [
    SlideSettingAction("侧滑设置(静音)", "notice_locator", ["静音", "取消静音", "免打扰"], "get_switch_remind_status", "true", "打开静音"),
    SlideSettingAction("侧滑设置(取消静音)", "notice_locator", ["静音", "取消静音", "免打扰"], "get_switch_remind_status", "false", "关闭静音"),
    SlideSettingAction("侧滑设置置顶", "top_locator", ["置顶", "取消置顶"], "get_switch_top_status", "true", "置顶状态"),
    SlideSettingAction("侧滑设置取消置顶", "top_locator", ["置顶", "取消置顶"], "get_switch_top_status", "false", "取消置顶状态"),
]

# 4. 侧滑删除操作策略
@dataclass
class SlideDeleteAction:
    story: str
    dialog_action_method: str  # 在弹窗上执行点击动作页面的方法名
    expected_session_exists: Optional[bool]  # 操作后预期会话是否存在于列表中。为空则表示需要特殊处理（如进入会话校验条数）
    action_desc: str

    def __str__(self):
        return self.action_desc


DELETE_ACTIONS = [
    SlideDeleteAction("侧滑删除会话(取消删除)", "click_conversation_delete_dialog_cancel", True, "取消删除"),
    SlideDeleteAction("侧滑删除会话(清空聊天记录)", "click_conversation_delete_dialog_clear_chat_record", None, "清空聊天记录"),
    SlideDeleteAction("侧滑删除会话(隐藏会话)", "click_conversation_delete_dialog_hide", False, "隐藏会话"),
]

# 5. 置顶会话折叠验证策略 (连贯状态机流水线设计)
@dataclass
class TopFoldScenario:
    """
    置顶折叠验证场景：驱动 test_top_fold 的连贯流水线参数化数据
    用例 1~4 业务流程连贯，消除重复上下滑与无谓清理：
      1. 置顶 4 个 -> 校验无折叠
      2. 增量置顶 1 个 (达 5 个) -> 校验显示折叠条及展开/收起
      3. 增量取消 1 个 (回落至 4 个) -> 校验折叠条消失
      4. 增量置顶 4 个 (达到 8 个) -> 校验显示折叠条及数量 8，测试结束时清理现场
    """
    desc: str                       # 场景描述 (用于 Allure 报告和 pytest ids)
    story: str                      # Allure story
    action_type: str                # 本次执行动作: '置顶' 或 '取消置顶'
    action_count: int               # 本次增量操作数量 (4, 1, 1, 4)
    expected_total: int             # 操作后预期的置顶总数 (4, 5, 4, 8)
    expect_fold_visible: bool       # 最终校验时折叠入口是否可见
    check_fold_count: bool = False  # 是否校验折叠数量 == expected_total
    check_fold_click: bool = False  # 是否校验点击折叠后展开与收起
    is_first: bool = False          # 是否为首个场景 (执行前置环境清空)
    is_last: bool = False           # 是否为最后一个场景 (执行现场彻底清理)

    # 兼容历史属性
    @property
    def pin_count(self) -> int:
        return self.expected_total

    def __str__(self):
        return self.desc


TOP_FOLD_SCENARIOS = [
    TopFoldScenario(
        desc="1.置顶4个_无折叠",
        story="置顶会话数量<5，不显示折叠状态",
        action_type="置顶",
        action_count=4,
        expected_total=4,
        expect_fold_visible=False,
        is_first=True,
    ),
    TopFoldScenario(
        desc="2.置顶+1(达5个)_显示折叠",
        story="置顶会话数量>=5，显示折叠状态，并且折叠数量与置顶数量一致，点击折叠置顶会话被折叠",
        action_type="置顶",
        action_count=1,
        expected_total=5,
        expect_fold_visible=True,
        check_fold_count=True,
        check_fold_click=True,
    ),
    TopFoldScenario(
        desc="3.取消1个(降为4个)_折叠消失",
        story="置顶会话数量5->4，折叠会话状态消失",
        action_type="取消置顶",
        action_count=1,
        expected_total=4,
        expect_fold_visible=False,
    ),
    TopFoldScenario(
        desc="4.再置顶4个(达8个)_折叠显示",
        story="置顶会话数量 8，折叠会话状态显示",
        action_type="置顶",
        action_count=4,
        expected_total=8,
        expect_fold_visible=True,
        check_fold_count=True,
        is_last=True,
    ),
]


# 6. 气泡消息验证策略
@dataclass
class BubbleMessageScenario:
    """
    气泡消息验证场景：封装发送方与接收方气泡的差异化校验
    """
    desc: str                       # 场景描述
    message_content: str            # 发送的消息内容
    is_sender: bool                 # 是否为发送方-True，False-为接收方
    bubble_locator: Any             # 气泡定位器（支持 LazyLocator 延迟跨端解析）
    avatar_locator: Any             # 头像定位器（支持 LazyLocator 延迟跨端解析）
    status_locator: Optional[Any] = None  # 状态标志定位器 (如发送成功/已读，仅发送方常用)

    def __str__(self):
        return self.desc

# --- 定义具体气泡策略实例（统一使用 LazyLocator，解除导入期锁死 Android）---
SENDER_BUBBLE_STRATEGY = BubbleMessageScenario(
    desc="发送方气泡验证",
    message_content="这是发送方测试消息",
    is_sender=True,
    bubble_locator=ChatLocator.MESSAGE_LAYOUT_ITEM,
    avatar_locator=ChatLocator.AVATAR_ITEM,
    status_locator=None
)
RECEIVER_BUBBLE_STRATEGY = BubbleMessageScenario(
    desc="接收方气泡验证",
    message_content="这是接收方测试消息",
    is_sender=False,
    bubble_locator=ChatLocator.MESSAGE_LAYOUT_ITEM,
    avatar_locator=ChatLocator.AVATAR_ITEM,
    status_locator=None
)

# 7. 文件发送策略
@dataclass
class FileTestScenario:
    desc: str                   # 场景描述 (例如: 发送Word并预览)
    file_name: str              # 手机提前备好的测试文件名称 (如 test_doc.docx)
    file_type: str              # 文件类型 (word, excel, pdf, txt, image, video)
    expect_send_success: bool   # 期望是否发送成功
    preview_locator: Optional[tuple] = None # 预览打开后，用于断言预览成功的核心定位器

# 8. 会话内容显示策略
@dataclass
class ChatContentStrategy:
    """
    会话内容在列表页的缩略展示策略
    """
    desc: str                # 测试报告显示的描述，如 "图片消息展示"
    expected_text: str       # 列表页预期的展示文本，如 "[图片]"
    msg_type: str            # 消息类型，对应 ChatMessageBuilder 的 strategy_name（如 "image", "package"）
    build_args: dict = None  # 构造参数字典

    def __post_init__(self):
        # 若未传参则兜底为空字典，防止用例中 ** 解包时抛出 TypeError
        if self.build_args is None:
            self.build_args = {}

    def __str__(self):
        # 返回场景描述，供测试报告和日志直接展示清晰名称，避免显示内存地址
        return self.desc


# 单端自闭环展示场景（严格对应用户用例顺序：表情包、图片、视频、语音、位置、文件、个人名片、群名片、链接分享）
CHAT_CONTENT_SCENARIOS = [
    ChatContentStrategy("表情包消息展示", "[动态表情]", "package"),
    ChatContentStrategy("图片消息展示", "[图片]", "image"),
    ChatContentStrategy("视频消息展示", "[视频]", "video"),
    ChatContentStrategy("语音消息展示", "[语音]", "voice"),
    ChatContentStrategy("位置消息展示", "[位置]", "position"),
    ChatContentStrategy("文件消息展示", "[文件]", "file"),
    ChatContentStrategy("个人名片展示", "[个人名片]", "card"),
    ChatContentStrategy("群名片展示", "[群名片]", "group_card"),
    # ChatContentStrategy("链接分享展示", "[链接分享]", "link"),
]

# 双端协同展示场景（音视频通话、进群邀请等依赖双端信令交互与对端动作）
CHAT_CONTENT_DOUBLE_SCENARIOS = [
    ChatContentStrategy("视频聊天展示", "[视频通话]", "video_call"),
    ChatContentStrategy("语音聊天展示", "[语音通话]", "voice_call"),
    ChatContentStrategy("进群邀请展示", "[进群邀请]", "group_invite"),
]


@dataclass
class ChatCallStrategy:
    """音视频通话双端协同场景策略"""
    desc: str                                        # 用例标题描述 (如 "视频通话-主叫挂断")
    call_type: str                                   # 通话类型 ("video_call" / "voice_call")
    action: str                                      # 交互行为 ("cancel" / "reject" / "accept" / "timeout" / "interrupt")
    expected_text_s: Union[str, tuple, list]         # 主叫端会话预期展示文本（支持单文本、斜杠多选或候选列表）
    expected_text_r: Union[str, tuple, list]         # 被叫端会话预期展示文本（支持单文本、斜杠多选或候选列表）

    def __str__(self):
        return self.desc

    @property
    def expected_s_candidates(self) -> list[str]:
        """获取主叫端多候选预期列表"""
        return self._parse_candidates(self.expected_text_s)

    @property
    def expected_r_candidates(self) -> list[str]:
        """获取被叫端多候选预期列表"""
        return self._parse_candidates(self.expected_text_r)

    @staticmethod
    def _parse_candidates(val: Union[str, tuple, list]) -> list[str]:
        """解析多候选文本集合，支持斜杠语法与序列类型"""
        if isinstance(val, (list, tuple)):
            return [str(x).strip() for x in val if str(x).strip()]
        if isinstance(val, str) and "/" in val:
            return [x.strip() for x in val.split("/") if x.strip()]
        return [str(val).strip()] if val else []


# 音视频通话双端协同场景集（涵盖 5 大生命周期状态机终态）
CHAT_CALL_DOUBLE_SCENARIOS = [
    # 1. 主叫挂断 -> 主叫会话显示【已取消】，被叫会话显示【对方已取消】
    ChatCallStrategy("视频通话-主叫挂断", "video_call", "cancel", expected_text_s="已取消", expected_text_r="对方已取消"),
    ChatCallStrategy("语音通话-主叫挂断", "voice_call", "cancel", expected_text_s="已取消", expected_text_r="对方已取消"),

    # 2. 被叫拒绝 -> 主叫会话显示【对方已拒绝】，被叫会话显示【已拒绝】
    ChatCallStrategy("视频通话-被叫拒绝", "video_call", "reject", expected_text_s="对方已拒绝", expected_text_r="已拒绝"),
    ChatCallStrategy("语音通话-被叫拒绝", "voice_call", "reject", expected_text_s="对方已拒绝", expected_text_r="已拒绝"),

    # 3. 通话接通 -> 主叫会话显示【通话时长】，被叫会话显示【通话结束】
    ChatCallStrategy("视频通话-通话接通", "video_call", "accept", expected_text_s="通话时长", expected_text_r="通话时长"),
    ChatCallStrategy("语音通话-通话接通", "voice_call", "accept", expected_text_s="通话时长", expected_text_r="通话时长"),

    # 4. 主被超时 -> 主叫会话显示【对方无应答】，被叫会话显示【未接来电/对方已取消】
    ChatCallStrategy("视频通话-主被超时", "video_call", "timeout", expected_text_s="对方无应答", expected_text_r="对方已取消/未接来电"),
    ChatCallStrategy("语音通话-主被超时", "voice_call", "timeout", expected_text_s="对方无应答", expected_text_r="对方已取消/未接来电"),

    # 5. 通话中断 -> 双方断网，双方会话显示【通话中断】
    ChatCallStrategy("视频通话-通话中断", "video_call", "interrupt", expected_text_s="通话中断", expected_text_r="通话时长"),
    ChatCallStrategy("语音通话-通话中断", "voice_call", "interrupt", expected_text_s="通话中断", expected_text_r="通话时长"),

]





# 9. 群聊特有会话内容与强提醒状态策略
@dataclass
class ChatGroupRemindStrategy:
    """
    群聊特有会话内容状态策略（进群申请、加入群聊系统通知、有人@我、@所有人、复合提醒）
    """
    desc: str                           # 场景测试标题描述
    expected_tag: str                   # 预期提醒标签（tv_user_name，如 "[进群申请]"、"[有人@我]"、"[@所有人]"）
    expected_content: str               # 预期会话消息内容（tv_message，如 "加入了群聊"）
    remind_type: str                    # 场景分类类型 ("apply", "join_notify", "at_me", "at_all", "both_apply_and_at")
    required_role: str = "member"       # 权限约束："member"(全员可见)、"admin_or_owner"(仅群主或具备进群审批权限的管理员可见)
    check_disappear_after_enter: bool = False  # 是否验证进入会话查看后强提醒标签消失

    def __str__(self):
        return self.desc


# 群聊特有会话状态场景集（包含：群主/管理员进群申请可见、普通成员无权限不可见、某某某加入群聊、有人@我、查看@人消息消失、@所有人消失、申请与@并存）
CHAT_GROUP_CONTENT_SCENARIOS = [
    ChatGroupRemindStrategy(
        desc="进群申请（群主/有权限管理员可见）",
        expected_tag="[进群申请]",
        expected_content="",
        remind_type="apply",
        required_role="admin_or_owner",
        check_disappear_after_enter=False
    ),
    ChatGroupRemindStrategy(
        desc="进群申请（普通成员无权限不可见）",
        expected_tag="",
        expected_content="",
        remind_type="apply",
        required_role="member",
        check_disappear_after_enter=False
    ),
    ChatGroupRemindStrategy(
        desc="进群后显示某某某加入群聊",
        expected_tag="",
        expected_content="加入了群聊",
        remind_type="join_notify",
        required_role="member",
        check_disappear_after_enter=False
    ),
    ChatGroupRemindStrategy(
        desc="有人@我",
        expected_tag="[有人@我]",
        expected_content="",
        remind_type="at_me",
        required_role="member",
        check_disappear_after_enter=False
    ),
    ChatGroupRemindStrategy(
        desc="查看@人消息消失",
        expected_tag="[有人@我]",
        expected_content="",
        remind_type="at_me",
        required_role="member",
        check_disappear_after_enter=True
    ),
    ChatGroupRemindStrategy(
        desc="@所有人，查看@所有人消息消失",
        expected_tag="[@所有人]",
        expected_content="",
        remind_type="at_all",
        required_role="member",
        check_disappear_after_enter=True
    ),
    ChatGroupRemindStrategy(
        desc="群主/管理员进群申请和@消息同时存在",
        expected_tag="[进群申请]",
        expected_content="",
        remind_type="both_apply_and_at",
        required_role="admin_or_owner",
        check_disappear_after_enter=False
    ),
]



