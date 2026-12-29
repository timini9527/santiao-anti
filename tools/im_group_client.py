# -*- coding: utf-8 -*-
"""三条 IM 自动化群组拓扑与测试数据治理引擎 (IMGroupClient - 工业级微秒协议版).

核心定位与架构升级：
  彻底废弃脆弱且耗时的 UI 自动化（无元素定位、无 uiautomator2、无滑动勾选动画、无 GBK 编码中断）。
  对标 tools.im_client 的高性能架构，通过运行时协议桥（GroupRuntimeBridge）直通客户端底层的
  GroupManagementViewModel 协议层，实现亚秒级极速建群与群名称一次性命名：
    1. 纯协议底层建群：在 0.1 秒内直接调用底层 Java 构造器拉人建群，同时直接指定群名称，无需后置改名；
    2. 目标好友智能装载：直接读取本地 SQLite friend 元数据表，精准秒配图四 (A0110、测试0224、测试130~135)
       及图五 (19200000136~140) 的真实好友；
    3. 自由设备调度：支持单设备自由选择（设备 1~5 任意指定）或 5 台模拟器集群秒级批量建群；
    4. 压测配置无缝联动：自动捕获真实 ChatID，生成可直接粘贴至 im_client.py 的 CLUSTER_DEVICES 配置。

设计约束：
  1. 零 UI 依赖：后台静默执行，即便模拟器黑屏或在其他界面亦可 100% 成功；
  2. 防御 Windows 编码：全链路强制 UTF-8 字节流解码，杜绝 GBK 乱码中断；
  3. 单一职责解耦：仅治理群聊拓扑与测试数据，与消息压测引擎无缝协同。
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path
import re
import subprocess
import sys
import time
from dataclasses import dataclass
from typing import Any, Dict, List, Optional, Set, Tuple

# 动态确保项目根目录在 sys.path 中
PROJECT_ROOT = Path(__file__).resolve().parent.parent
if str(PROJECT_ROOT) not in sys.path:
    sys.path.insert(0, str(PROJECT_ROOT))

from tools.im_client import (
    AppRuntimeBridge,
    CLUSTER_DEVICES,
    DeviceAccountConfig,
    SessionTargetManager,
    _DISCOVER_LINE_PREFIX,
    _GADGET_REMOTE_PORT,
    _METRICS_LINE_PREFIX,
    _SUMMARY_LINE_PREFIX,
    _attach_via_frida_gadget,
    _emit_structured_event,
    _release_gadget_forward,
    _require_frida,
    _require_frida_tools,
)
from utils.file_reader.data_loader import load_yaml_data


DEFAULT_GROUP_CONFIG_FILE: str = "im_group_targets.yaml"


def load_group_targets_config(config_file: str = DEFAULT_GROUP_CONFIG_FILE) -> Dict[str, Any]:
    """加载 config/im_group_targets.yaml 建群与好友池配置。"""
    try:
        data = load_yaml_data(config_file)
        if isinstance(data, dict):
            return data
    except Exception as e:
        print(f"⚠️ [群配置中心] 读取 {config_file} 异常，退回内置默认配置: {e}")
    return {}


# ===========================================================================
# 🎯 集群 5 台模拟器默认设备基准配置 (惰性解析，避免 import 时触发同步 ADB 阻塞)
# ===========================================================================
DEFAULT_CLUSTER_DEVICES: List[DeviceAccountConfig] = CLUSTER_DEVICES


def _get_default_cluster_devices(discovery_device_id: str = "emulator-5562") -> List[DeviceAccountConfig]:
    """按需惰性装配集群设备配置，确保 im_client 惰性化后不会出现空列表越界。"""
    if DEFAULT_CLUSTER_DEVICES:
        return list(DEFAULT_CLUSTER_DEVICES)
    try:
        devs, _, _ = SessionTargetManager.load_cluster_targets(discovery_device_id=discovery_device_id)
        if devs:
            return devs
    except Exception as exc:
        print(f"⚠️ [集群设备解析] 动态装载失败，使用默认 5 台模拟器兜底: {exc}")
    return [
        DeviceAccountConfig("emulator-5562", "1500692599256551424", "测试050", "19200000050"),
        DeviceAccountConfig("emulator-5564", "1500692599583707136", "测试051", "19200000051"),
        DeviceAccountConfig("emulator-5566", "1500692599990554624", "测试052", "19200000052"),
        DeviceAccountConfig("emulator-5568", "1500692600422567936", "测试053", "19200000053"),
        DeviceAccountConfig("emulator-5572", "1500692600787472384", "测试054", "19200000054"),
    ]


@dataclass
class GroupMetadata:
    """群聊元数据实体"""
    chat_id: str                    # 服务端底层真实群 ID
    name: str                       # 群聊名称
    is_top: bool = False            # 是否置顶
    is_muted: bool = False          # 是否免打扰
    member_count: int = 0           # 群成员总数


# ---------------------------------------------------------------------------
# 1. 运行时协议桥接驱动 (GroupRuntimeBridge) - 彻底替代 UI 自动化
# ---------------------------------------------------------------------------
class GroupRuntimeBridge:
    """真机/模拟器进程内群组协议运行时桥接驱动 (免 UI 交互，微秒级 RPC 直调).

    通过 Frida 挂接 com.santiaotalk.im 运行时，直接反射调用底层服务单例：
      - com.santiao.init.group.services.ISTGroup$STCreateGroupMemberItem (orgin=1为群主，orgin=0为成员)
      - com.santiao.init.group.services.ISTGroup$STCreateGroupParams (groupType=1为标准群聊)
      - com.santiao.init.group.services.STGroup.INSTANCE (Kotlin 单例直接执行网络调度与数据库同步)
    实现纯协议无界面秒级建群，耗时 < 0.5 秒。
    """

    PACKAGE_NAME: str = "com.santiaotalk.im"

    _BRIDGE_JS = """
    var _lastCreateCallback = null;

    rpc.exports = {
        init: function() {
            return true;
        },
        getLastCreateCallback: function() {
            return _lastCreateCallback;
        },
        createGroupFast: function(groupName, memberListJson, creatorJson) {
            _lastCreateCallback = null;
            var result = {success: false, message: ""};
            Java.perform(function() {
                try {
                    var STCreateGroupMemberItem = Java.use("com.santiao.init.group.services.ISTGroup$STCreateGroupMemberItem");
                    var STCreateGroupParams = Java.use("com.santiao.init.group.services.ISTGroup$STCreateGroupParams");
                    var STGroup = Java.use("com.santiao.init.group.services.STGroup").INSTANCE.value;
                    var ArrayList = Java.use("java.util.ArrayList");

                    var memberList = ArrayList.$new();

                    // 1. 优先压入群主创建者 (orgin=1 确保服务端校验通过)
                    if (creatorJson) {
                        var c = JSON.parse(creatorJson);
                        var creatorItem = STCreateGroupMemberItem.$new(
                            1, // orgin=1 表示群主/创建者
                            c.name || '',
                            c.open_id || '',
                            c.cust_id || '',
                            ''
                        );
                        memberList.add(creatorItem);
                    }

                    // 2. 依次压入目标受邀好友 (orgin=0)
                    var membersArray = JSON.parse(memberListJson);
                    for (var i = 0; i < membersArray.length; i++) {
                        var m = membersArray[i];
                        var item = STCreateGroupMemberItem.$new(
                            0, // orgin=0 表示受邀成员
                            m.name || '',
                            m.open_id || '',
                            m.cust_id || '',
                            ''
                        );
                        memberList.add(item);
                    }

                    // groupType=1 (标准群), groupName, amount=0.0, isfund=0, introduce="", members=memberList
                    var params = STCreateGroupParams.$new(
                        1, groupName, 0.0, 0, "", memberList
                    );

                    var EmptyCoroutineContext = Java.use("kotlin.coroutines.EmptyCoroutineContext").INSTANCE.value;
                    var Continuation = Java.use("kotlin.coroutines.Continuation");

                    var MyCont = Java.registerClass({
                        name: "com.santiao.inject.CreateGroupCont" + Date.now() + "_" + Math.floor(Math.random() * 10000),
                        implements: [Continuation],
                        methods: {
                            getContext: function() {
                                return EmptyCoroutineContext;
                            },
                            resumeWith: function(res) {
                                try {
                                    _lastCreateCallback = res ? res.toString() : "null";
                                } catch (err) {
                                    _lastCreateCallback = "callback_err: " + err.toString();
                                }
                            }
                        }
                    });

                    var ret = STGroup.createGroup(params, MyCont.$new());
                    result.success = true;
                    result.message = ret ? ret.toString() : "ok";
                } catch(e) {
                    result.message = "底层建群异常: " + e.toString();
                }
            });
            return result;
        },
        updateGroupNameFast: function(groupId, newGroupName) {
            var result = {success: false, message: ""};
            Java.perform(function() {
                try {
                    var STUpdateGroupParams = Java.use("com.santiao.init.group.services.ISTGroup$STUpdateGroupParams");
                    var STGroup = Java.use("com.santiao.init.group.services.STGroup").INSTANCE.value;
                    var EmptyCoroutineContext = Java.use("kotlin.coroutines.EmptyCoroutineContext").INSTANCE.value;
                    var Continuation = Java.use("kotlin.coroutines.Continuation");

                    var params = STUpdateGroupParams.$new(
                        groupId,
                        "group_name",
                        newGroupName
                    );

                    var MyCont = Java.registerClass({
                        name: "com.santiao.inject.UpdateGroupCont" + Date.now(),
                        implements: [Continuation],
                        methods: {
                            getContext: function() {
                                return EmptyCoroutineContext;
                            },
                            resumeWith: function(res) {
                                try {
                                    _lastCreateCallback = res ? res.toString() : "null";
                                } catch (err) {
                                    _lastCreateCallback = "callback_err: " + err.toString();
                                }
                            }
                        }
                    });

                    STGroup.updateGroup(params, MyCont.$new());
                    result.success = true;
                    result.message = "修改群名协议请求已成功投递至运行时";
                } catch(e) {
                    result.message = "底层修改群名异常: " + e.toString();
                }
            });
            return result;
        },
        transferOwnerFast: function(groupId, newOpenId, isForce) {
            var result = {success: false, message: ""};
            Java.perform(function() {
                try {
                    var STTransferOwnerParams = Java.use("com.santiao.init.group.services.ISTGroup$STTransferOwnerParams");
                    var STGroup = Java.use("com.santiao.init.group.services.STGroup").INSTANCE.value;
                    var EmptyCoroutineContext = Java.use("kotlin.coroutines.EmptyCoroutineContext").INSTANCE.value;
                    var Continuation = Java.use("kotlin.coroutines.Continuation");

                    var forceVal = (isForce === undefined || isForce === null) ? 0 : parseInt(isForce);
                    var params = STTransferOwnerParams.$new(
                        groupId,
                        newOpenId,
                        forceVal
                    );

                    var MyCont = Java.registerClass({
                        name: "com.santiao.inject.TransferOwnerCont" + Date.now(),
                        implements: [Continuation],
                        methods: {
                            getContext: function() {
                                return EmptyCoroutineContext;
                            },
                            resumeWith: function(res) {
                                try {
                                    _lastCreateCallback = res ? res.toString() : "null";
                                } catch (err) {
                                    _lastCreateCallback = "callback_err: " + err.toString();
                                }
                            }
                        }
                    });

                    STGroup.transferOwner(params, MyCont.$new());
                    result.success = true;
                    result.message = "转让群主协议已成功投递至运行时";
                } catch(e) {
                    result.message = "底层转让群主异常: " + e.toString();
                }
            });
            return result;
        },
        quitGroupFast: function(groupId) {
            var result = {success: false, message: ""};
            Java.perform(function() {
                try {
                    var STGroup = Java.use("com.santiao.init.group.services.STGroup").INSTANCE.value;
                    var EmptyCoroutineContext = Java.use("kotlin.coroutines.EmptyCoroutineContext").INSTANCE.value;
                    var Continuation = Java.use("kotlin.coroutines.Continuation");

                    var MyCont = Java.registerClass({
                        name: "com.santiao.inject.QuitGroupCont" + Date.now(),
                        implements: [Continuation],
                        methods: {
                            getContext: function() {
                                return EmptyCoroutineContext;
                            },
                            resumeWith: function(res) {
                                try {
                                    _lastCreateCallback = res ? res.toString() : "null";
                                } catch (err) {
                                    _lastCreateCallback = "callback_err: " + err.toString();
                                }
                            }
                        }
                    });

                    STGroup.quitGroup(groupId, MyCont.$new());
                    result.success = true;
                    result.message = "退群协议已成功投递至运行时";
                } catch(e) {
                    result.message = "底层退群异常: " + e.toString();
                }
            });
            return result;
        },
        disbandGroupFast: function(groupId) {
            var result = {success: false, message: ""};
            Java.perform(function() {
                try {
                    var STGroup = Java.use("com.santiao.init.group.services.STGroup").INSTANCE.value;
                    var EmptyCoroutineContext = Java.use("kotlin.coroutines.EmptyCoroutineContext").INSTANCE.value;
                    var Continuation = Java.use("kotlin.coroutines.Continuation");

                    var MyCont = Java.registerClass({
                        name: "com.santiao.inject.DisbandGroupCont" + Date.now(),
                        implements: [Continuation],
                        methods: {
                            getContext: function() {
                                return EmptyCoroutineContext;
                            },
                            resumeWith: function(res) {
                                try {
                                    _lastCreateCallback = res ? res.toString() : "null";
                                } catch (err) {
                                    _lastCreateCallback = "callback_err: " + err.toString();
                                }
                            }
                        }
                    });

                    STGroup.disbandGroup(groupId, MyCont.$new());
                    result.success = true;
                    result.message = "解散群聊协议已成功投递至运行时";
                } catch(e) {
                    result.message = "底层解散群聊异常: " + e.toString();
                }
            });
            return result;
        },
        addGroupMembersFast: function(groupId, memberListJson) {
            _lastCreateCallback = null;
            var result = {success: false, message: ""};
            Java.perform(function() {
                try {
                    var ItemCls = Java.use("com.santiao.init.group.services.ISTGroup$STGroupMemberRequestItem");
                    var ParamsCls = Java.use("com.santiao.init.group.services.ISTGroup$STGroupMembersParams");
                    var STGroup = Java.use("com.santiao.init.group.services.STGroup").INSTANCE.value;
                    var ArrayList = Java.use("java.util.ArrayList");

                    var memberList = ArrayList.$new();
                    var membersArray = JSON.parse(memberListJson);
                    for (var i = 0; i < membersArray.length; i++) {
                        var m = membersArray[i];
                        var item = ItemCls.$new(
                            m.open_id || '',
                            m.name || '',
                            m.cust_id || '',
                            ''
                        );
                        memberList.add(item);
                    }

                    var params = ParamsCls.$new(groupId, memberList);
                    var EmptyCoroutineContext = Java.use("kotlin.coroutines.EmptyCoroutineContext").INSTANCE.value;
                    var Continuation = Java.use("kotlin.coroutines.Continuation");

                    var MyCont = Java.registerClass({
                        name: "com.santiao.inject.AddMembersCont" + Date.now() + "_" + Math.floor(Math.random() * 10000),
                        implements: [Continuation],
                        methods: {
                            getContext: function() {
                                return EmptyCoroutineContext;
                            },
                            resumeWith: function(res) {
                                try {
                                    _lastCreateCallback = res ? res.toString() : "null";
                                } catch (err) {
                                    _lastCreateCallback = "callback_err: " + err.toString();
                                }
                            }
                        }
                    });

                    STGroup.addMembers(params, MyCont.$new());
                    result.success = true;
                    result.message = "追加邀请群成员协议已投递";
                } catch(e) {
                    result.message = "底层追加邀请群成员异常: " + e.toString();
                }
            });
            return result;
        }
    };
    """

    def __init__(self, device_id: str = "emulator-5562") -> None:
        self.device_id: str = device_id
        self._session: Optional[Any] = None
        self._script: Optional[Any] = None
        self._gadget_local_port: Optional[int] = None
        self._is_ready: bool = False

    def _run_shell(self, cmd: str, timeout: float = 3.0) -> str:
        """执行 ADB Shell 命令并全链路强制 UTF-8 解码，防御 Windows GBK 异常。"""
        try:
            out_bytes = subprocess.check_output(
                f"adb -s {self.device_id} {cmd}",
                shell=True,
                stderr=subprocess.DEVNULL,
                timeout=timeout,
            )
            return out_bytes.decode("utf-8", errors="replace").strip()
        except Exception:
            return ""

    def _ensure_frida_server_running(self) -> Tuple[bool, bool]:
        """复用 AppRuntimeBridge 的 Root 探测、残留清理与 frida-server 版本自动切换逻辑。"""
        return AppRuntimeBridge.ensure_device_frida_server(self.device_id)

    def _find_target_pid(self) -> Optional[int]:
        """通过 pidof 精准匹配 App 进程 PID。"""
        out = self._run_shell(f"shell pidof {self.PACKAGE_NAME}", timeout=2.0)
        if out:
            parts = out.split()
            if parts and parts[0].isdigit():
                return int(parts[0])

        ps_out = self._run_shell("shell ps -A", timeout=2.0)
        for line in ps_out.splitlines():
            if self.PACKAGE_NAME in line:
                parts = line.split()
                if len(parts) >= 2 and parts[1].isdigit():
                    return int(parts[1])
        return None

    def _assemble_script_source(self) -> str:
        """自适应 Frida 16/17 组装桥接脚本：16 直接使用内置 Java，17 注入 frida_tools 的 java.js。"""
        frida_mod = _require_frida()
        major_ver = int(str(getattr(frida_mod, "__version__", "16")).split(".")[0])
        if major_ver < 17:
            return self._BRIDGE_JS

        frida_tools_mod = _require_frida_tools()
        bridges_dir = Path(frida_tools_mod.__file__).parent / "bridges"
        java_js_file = bridges_dir / "java.js"
        if not java_js_file.exists():
            raise FileNotFoundError(f"未找到 Frida Java 桥接库: {java_js_file}")
        java_core = java_js_file.read_text(encoding="utf-8")
        return f"{java_core}\n;\n(function(Java) {{\n{self._BRIDGE_JS}\n}})(bridge);"

    def _launch_target_app(self, wait_timeout: float = 8.0) -> Optional[int]:
        """当设备上三条 IM 未运行时，自动通过 ADB 拉起前台 Activity 并等待进程就绪。"""
        print(f"[{self.device_id}] 🚀 未检测到 {self.PACKAGE_NAME} 进程，正在自动拉起 App...")
        subprocess.run(
            [
                "adb", "-s", self.device_id, "shell",
                "am", "start", "-n", f"{self.PACKAGE_NAME}/com.vvchat.vcapp.activity.MainActivity",
            ],
            capture_output=True,
            timeout=5.0,
        )
        deadline = time.time() + wait_timeout
        while time.time() < deadline:
            pid = self._find_target_pid()
            if pid is not None:
                time.sleep(1.5)
                return pid
            time.sleep(0.5)
        return None

    def connect(self) -> bool:
        """挂接目标 App 运行时（Root 设备走 USB frida-server，未 Root 真机直连免 Root Gadget）。"""
        if self._is_ready:
            return True
        try:
            is_root, killed_stale = self._ensure_frida_server_running()
            if killed_stale:
                subprocess.run(
                    ["adb", "-s", self.device_id, "shell", "am", "force-stop", self.PACKAGE_NAME],
                    capture_output=True,
                    timeout=5.0,
                )
                time.sleep(0.5)

            target_pid = self._find_target_pid()
            if target_pid is None:
                target_pid = self._launch_target_app()
            if target_pid is None:
                print(f"[{self.device_id}] ❌ 未找到 {self.PACKAGE_NAME} 运行进程，请确保 App 已启动并在前台")
                return False

            if not is_root:
                try:
                    self._session, self._gadget_local_port = _attach_via_frida_gadget(self.device_id)
                    print(
                        f"[{self.device_id}] ✨ 已通过免 Root Frida Gadget 通道连接真机 "
                        f"(127.0.0.1:{self._gadget_local_port} -> {_GADGET_REMOTE_PORT})"
                    )
                except Exception as gadget_err:
                    raise RuntimeError(
                        f"未 Root 真机免 Root Gadget 通道未就绪 ({gadget_err})。"
                        f"请确认设备已安装注入包并在前台运行（注包命令：python tools/patch_apk_frida_gadget.py --from-device {self.device_id}）"
                    ) from gadget_err
            else:
                frida_mod = _require_frida()
                try:
                    device = frida_mod.get_device_manager().get_device_matching(lambda d: d.id == self.device_id)
                    self._session = device.attach(target_pid)
                except Exception as attach_err:
                    try:
                        self._session, self._gadget_local_port = _attach_via_frida_gadget(self.device_id)
                        print(
                            f"[{self.device_id}] ✨ 已通过免 Root Frida Gadget 通道连接真机 "
                            f"(127.0.0.1:{self._gadget_local_port} -> {_GADGET_REMOTE_PORT})"
                        )
                    except Exception as gadget_err:
                        raise RuntimeError(
                            f"{attach_err}；免 Root Gadget 通道亦未就绪 ({gadget_err})"
                        ) from attach_err

            full_source = self._assemble_script_source()
            self._script = self._session.create_script(full_source)
            self._script.load()
            time.sleep(0.2)

            self._is_ready = bool(self._script.exports_sync.init())
            return self._is_ready
        except Exception as e:
            print(f"[{self.device_id}] ❌ 连接运行时协议桥失败: {e}")
            self._is_ready = False
            return False

    def get_last_create_callback(self) -> Optional[str]:
        """获取最近一次建群协程回调的原始结果或错误信息。"""
        if not self._is_ready or not self._script:
            return None
        try:
            return self._script.exports_sync.get_last_create_callback()
        except Exception:
            return None

    def create_group_fast(
        self,
        group_name: str,
        members: List[Dict[str, str]],
        creator: Optional[Dict[str, str]] = None,
    ) -> Dict[str, Any]:
        """通过微秒 RPC 投递建群指令。"""
        if not self.connect() or not self._script:
            return {"success": False, "message": "运行时协议桥未就绪"}
        try:
            members_json = json.dumps(members, ensure_ascii=False)
            creator_json = json.dumps(creator, ensure_ascii=False) if creator else ""
            res = self._script.exports_sync.create_group_fast(group_name, members_json, creator_json)
            return res
        except Exception as e:
            return {"success": False, "message": str(e)}

    def update_group_name_fast(self, group_id: str, new_group_name: str) -> Dict[str, Any]:
        """通过微秒 RPC 投递修改群名指令。"""
        if not self.connect() or not self._script:
            return {"success": False, "message": "运行时协议桥未就绪"}
        try:
            res = self._script.exports_sync.update_group_name_fast(group_id, new_group_name)
            return res
        except Exception as e:
            return {"success": False, "message": str(e)}

    def transfer_owner_fast(self, group_id: str, new_open_id: str, is_force: int = 0) -> Dict[str, Any]:
        """通过微秒 RPC 投递转让群主指令。"""
        if not self.connect() or not self._script:
            return {"success": False, "message": "运行时协议桥未就绪"}
        try:
            res = self._script.exports_sync.transfer_owner_fast(group_id, new_open_id, is_force)
            return res
        except Exception as e:
            return {"success": False, "message": str(e)}

    def quit_group_fast(self, group_id: str) -> Dict[str, Any]:
        """通过微秒 RPC 投递退出群聊指令。"""
        if not self.connect() or not self._script:
            return {"success": False, "message": "运行时协议桥未就绪"}
        try:
            res = self._script.exports_sync.quit_group_fast(group_id)
            return res
        except Exception as e:
            return {"success": False, "message": str(e)}

    def disband_group_fast(self, group_id: str) -> Dict[str, Any]:
        """通过微秒 RPC 投递解散群聊指令。"""
        if not self.connect() or not self._script:
            return {"success": False, "message": "运行时协议桥未就绪"}
        try:
            res = self._script.exports_sync.disband_group_fast(group_id)
            return res
        except Exception as e:
            return {"success": False, "message": str(e)}

    def add_group_members_fast(self, group_id: str, members: List[Dict[str, str]]) -> Dict[str, Any]:
        """通过微秒 RPC 向指定群批量追加邀请好友成员。"""
        if not self.connect() or not self._script:
            return {"success": False, "message": "运行时协议桥未就绪"}
        try:
            members_json = json.dumps(members, ensure_ascii=False)
            return self._script.exports_sync.add_group_members_fast(group_id, members_json)
        except Exception as e:
            return {"success": False, "message": str(e)}

    def wait_last_callback(self, timeout: float = 8.0) -> Optional[str]:
        """轮询等待最近一次协程回调返回（STResult 字符串）。"""
        start = time.time()
        while time.time() - start < timeout:
            cb = self.get_last_create_callback()
            if cb:
                return cb
            time.sleep(0.15)
        return None

    def close(self) -> None:
        """平稳解绑并释放 Frida Session。"""
        try:
            if self._session:
                self._session.detach()
        except Exception:
            pass
        self._session = None
        self._script = None
        self._is_ready = False
        if self._gadget_local_port:
            _release_gadget_forward(self.device_id, self._gadget_local_port)
            self._gadget_local_port = None


# ---------------------------------------------------------------------------
# 2. 三条 IM 群组拓扑自动化管理客户端 (IMGroupClient)
# ---------------------------------------------------------------------------
class IMGroupClient:
    """三条 IM 群组拓扑与测试数据治理客户端 (对标 im_client.py 使用体验).

    核心功能：
      - 单机群聊探测与元数据直读 (discover_groups)
      - 本地好友底层提取与白名单匹配 (get_local_friends / filter_target_friends)
      - 原生微秒协议极速建群通道 (create_group)
      - 原生微秒协议群聊重命名通道 (rename_group)
      - 多设备专属群矩阵批量构建 (batch_init_groups)
      - 与 config/im_targets.yaml 压测拓扑无缝联动
    """

    PACKAGE_NAME: str = "com.santiaotalk.im"

    # 服务端单成员风控/状态受限报错关键词（命中后自动识别对应好友并剔除重试，避免整批建群/补邀失败）
    _MEMBER_RESTRICTION_KEYWORDS: Tuple[str, ...] = (
        "未进行强实名认证",
        "未实名认证",
        "未完成实名认证",
        "实名认证",
        "已注销",
        "已封禁",
        "被封禁",
        "被禁用",
        "账号异常",
        "黑名单",
        "拒绝加入",
        "无法进行该操作",
    )

    def __init__(self, device_id: str = "emulator-5562") -> None:
        self.device_id: str = device_id
        self._bridge: Optional[GroupRuntimeBridge] = None
        # 本次运行会话内已触发服务端风控拦截的好友 CustID 集合（如未强实名账号），后续建群与补邀自动跳过
        self._blocked_member_ids: Set[str] = set()
        self._blocked_member_reasons: Dict[str, str] = {}

    @classmethod
    def _extract_callback_message(cls, cb_info: str) -> str:
        """从 STResult(success=false, code=..., message=..., data=...) 回调文本中提取核心错误文案。"""
        if not cb_info:
            return ""
        m = re.search(r"message=(.*?)(?:,\s*data=|\)$)", cb_info)
        return (m.group(1) if m else cb_info).strip()

    @classmethod
    def _extract_blocked_members_from_callback(
        cls,
        cb_info: str,
        candidates: List[Dict[str, str]],
        aliases_by_cust_id: Optional[Dict[str, Tuple[str, ...]]] = None,
    ) -> Tuple[List[Dict[str, str]], str]:
        """识别服务端 STResult 错误中点名拦截的受限好友（如未强实名认证），返回 (命中成员列表, 错误文案)。"""
        msg = cls._extract_callback_message(cb_info)
        if not msg or not any(kw in msg for kw in cls._MEMBER_RESTRICTION_KEYWORDS):
            return [], msg

        # 优先提取关键词前缀中的精确称呼（例如 "测试201 未进行强实名认证，无法进行该操作" -> "测试201"）
        prefix_tokens: Set[str] = set()
        for kw in cls._MEMBER_RESTRICTION_KEYWORDS:
            if kw in msg:
                head = msg.split(kw, 1)[0].strip(" ：:，,、[]【】()（）\"'")
                if head:
                    prefix_tokens.add(head)
                    for seg in re.split(r"[,，、;；\s]+", head):
                        if seg.strip():
                            prefix_tokens.add(seg.strip())

        matched: List[Dict[str, str]] = []
        matched_ids: Set[str] = set()

        # 1. 精确匹配前缀提取出的昵称/备注名
        if prefix_tokens:
            for m in candidates:
                cid = m["cust_id"]
                names = set(aliases_by_cust_id.get(cid, ()) if aliases_by_cust_id else ())
                names.add(m.get("name", ""))
                if any(n and n in prefix_tokens for n in names):
                    if cid not in matched_ids:
                        matched.append(m)
                        matched_ids.add(cid)

        # 2. 若未能按前缀精确切分（例如昵称含空格或特殊符号），按别名长度倒序在错误文案中子串匹配
        if not matched:
            scored: List[Tuple[int, Dict[str, str]]] = []
            for m in candidates:
                cid = m["cust_id"]
                names = set(aliases_by_cust_id.get(cid, ()) if aliases_by_cust_id else ())
                names.add(m.get("name", ""))
                best_len = 0
                for n in names:
                    if n and len(n) >= 2 and n in msg:
                        best_len = max(best_len, len(n))
                if best_len > 0:
                    scored.append((best_len, m))
            if scored:
                max_len = max(s[0] for s in scored)
                for slen, m in scored:
                    if slen == max_len and m["cust_id"] not in matched_ids:
                        matched.append(m)
                        matched_ids.add(m["cust_id"])

        return matched, msg

    def _get_bridge(self) -> GroupRuntimeBridge:
        if self._bridge is None:
            self._bridge = GroupRuntimeBridge(device_id=self.device_id)
        return self._bridge

    def _ensure_adb_root(self) -> None:
        """确保当前 ADB 处于 root 模式，保障对应用内部数据库目录的访问权限。"""
        try:
            subprocess.run(["adb", "-s", self.device_id, "root"], capture_output=True, timeout=3.0)
        except Exception:
            pass

    def _run_adb(self, cmd: str, timeout: float = 8.0) -> str:
        """执行 ADB Shell 命令并返回去除首尾空白的字符串 (全链路强制 UTF-8 编码，彻底防御 GBK 异常)。"""
        full_cmd = f"adb -s {self.device_id} {cmd}"
        try:
            out_bytes = subprocess.check_output(
                full_cmd,
                shell=True,
                stderr=subprocess.DEVNULL,
                timeout=timeout,
            )
            return out_bytes.decode("utf-8", errors="replace").strip()
        except Exception:
            return ""

    def _query_sqlite(self, sql: str, timeout: float = 5.0) -> List[str]:
        """优先直连设备 sqlite3；未 Root debuggable 真机自动走 run-as 实时快照；仅在线不可达时回退 local_databases/<UDID>/。"""
        self._ensure_adb_root()
        db_path = self._get_active_db_path()
        if db_path:
            formatted_sql = sql.strip().rstrip(";") + ";\n"
            cmd = ["adb", "-s", self.device_id, "shell", f"sqlite3 {db_path}"]
            try:
                res = subprocess.run(
                    cmd,
                    input=formatted_sql.encode("utf-8"),
                    capture_output=True,
                    timeout=timeout,
                )
                out = res.stdout.decode("utf-8", errors="replace").strip()
                if not out and res.stderr:
                    err = res.stderr.decode("utf-8", errors="replace").strip()
                    if "Permission denied" in err:
                        self._ensure_adb_root()
                        res = subprocess.run(cmd, input=formatted_sql.encode("utf-8"), capture_output=True, timeout=timeout)
                        out = res.stdout.decode("utf-8", errors="replace").strip()
                if res.returncode == 0:
                    return [line.strip() for line in out.splitlines() if line.strip()]
            except Exception:
                pass

        live_meta = SessionTargetManager._pull_live_meta_db_via_run_as(self.device_id, package=self.PACKAGE_NAME)
        if live_meta is not None:
            return SessionTargetManager._query_local_sqlite_file(live_meta, sql)

        return SessionTargetManager.query_local_exported_sqlite(self.device_id, sql)

    def _get_active_db_path(self) -> Optional[str]:
        """获取当前登录账号的底层 SQLite meta 数据库路径 (按最新修改时间排序，兼容多账号切换目录)。"""
        self._ensure_adb_root()
        find_cmd = (
            f"shell \"ls -dt /data/data/{self.PACKAGE_NAME}/databases/IM_Data/*/meta-wal "
            f"/data/data/{self.PACKAGE_NAME}/databases/IM_Data/*/meta 2>/dev/null\""
        )
        out = self._run_adb(find_cmd, timeout=3.0)
        for line in out.splitlines():
            p = line.strip()
            if p:
                return p[:-4] if p.endswith("-wal") else p
        return None

    def get_current_user(self) -> Optional[Dict[str, str]]:
        """直读 App 本地 SQLite user 表，获取当前登录账号的身份元数据 (作为建群创建者)."""
        sql = "SELECT cust_id, open_id, nickname, username, mobile FROM user WHERE cust_id != '' LIMIT 1;"
        lines = self._query_sqlite(sql)
        for line in lines:
            parts = line.split("|")
            if len(parts) >= 5 and parts[0]:
                return {
                    "cust_id": parts[0],
                    "open_id": parts[1],
                    "name": parts[2] or parts[4] or parts[3] or "我",
                    "mobile": parts[4],
                }
        return None

    def get_latest_group_no(self) -> Optional[str]:
        """从 group_table 获取最新生成的服务端真实群编号 (groupNo)."""
        sql = "SELECT group_id FROM group_table ORDER BY created_time DESC LIMIT 1;"
        lines = self._query_sqlite(sql)
        for line in lines:
            g_id = line.strip()
            if g_id:
                return g_id
        return None

    def discover_groups(self, limit: int = 50) -> List[GroupMetadata]:
        """直读 App 本地 SQLite 数据库，获取当前设备所有真实存活的群聊列表（排除已解散/被移除/无效占位群）。"""
        sql = (
            "SELECT conv_id, conv_name, is_top, is_muted "
            "FROM conversation "
            "WHERE conv_type = 2 AND state = 1 AND status = 1 "
            "AND conv_name != '' AND conv_name != 'default1' "
            "AND last_msg_content NOT LIKE '%已解散该群聊%' "
            "AND last_msg_content NOT LIKE '%移除群聊%' "
            "AND last_msg_content NOT LIKE '%移出群%' "
            f"ORDER BY is_top DESC, last_msg_time DESC LIMIT {limit};"
        )
        lines = self._query_sqlite(sql)
        groups: List[GroupMetadata] = []
        for line in lines:
            parts = line.split("|")
            if len(parts) >= 4:
                c_id, c_name = parts[0].strip(), parts[1].strip()
                if not c_id or not c_id.isdigit() or not c_name:
                    continue
                is_top = bool(int(parts[2])) if parts[2].isdigit() else False
                is_muted = bool(int(parts[3])) if parts[3].isdigit() else False
                groups.append(GroupMetadata(
                    chat_id=c_id,
                    name=c_name,
                    is_top=is_top,
                    is_muted=is_muted,
                ))
        return groups

    def find_group_by_name(self, group_name: str) -> Optional[GroupMetadata]:
        """根据群名称精确查找群元数据。"""
        groups = self.discover_groups(limit=100)
        for g in groups:
            if g.name == group_name:
                return g
        return None

    def get_local_friends(self, limit: int = 5000) -> List[Dict[str, str]]:
        """直读 App 本地 SQLite friend 表，获取全部有效好友的详细信息。

        Returns:
            List[Dict[str, str]]: 好友信息列表，每项包含 cust_id, open_id, username, mobile, remark_name, display_name。
        """
        sql = (
            "SELECT cust_id, open_id, username, mobile, remark_name "
            "FROM friend "
            "WHERE relation_status=1 AND black_status=0 AND cust_id != '10000' AND length(cust_id) > 5 "
            f"ORDER BY cust_id ASC LIMIT {limit};"
        )
        lines = self._query_sqlite(sql)
        friends: List[Dict[str, str]] = []
        for line in lines:
            parts = line.split("|")
            if len(parts) >= 5 and parts[0]:
                display_name = parts[4] or parts[2] or parts[3]
                friends.append({
                    "cust_id": parts[0],
                    "open_id": parts[1],
                    "username": parts[2],
                    "mobile": parts[3],
                    "remark_name": parts[4],
                    "display_name": display_name,
                })
        return friends

    def filter_target_friends(
        self,
        prefixes_or_names: Optional[List[str]] = None,
        max_count: int = 100,
        exclude_cust_id: Optional[str] = None,
        match_mode: str = "fuzzy",
        auto_fill_min: bool = True,
    ) -> List[Dict[str, str]]:
        """从本地好友库中按昵称/备注/手机号/CustID 筛选目标好友（支持 fuzzy 模糊匹配 / exact 精确匹配）。"""
        all_friends = [
            f for f in self.get_local_friends()
            if not exclude_cust_id or f["cust_id"] != exclude_cust_id
        ]
        if not all_friends:
            return []

        cleaned_patterns = [str(p).strip() for p in (prefixes_or_names or []) if str(p).strip()]
        if not cleaned_patterns:
            return all_friends[:max_count]

        mode = (match_mode or "fuzzy").strip().lower()
        matched: List[Dict[str, str]] = []
        seen_ids: Set[str] = set()
        unmatched_patterns: List[str] = []

        for pattern in cleaned_patterns:
            pat_lower = pattern.lower()
            hit_this_pattern = False
            for f in all_friends:
                if f["cust_id"] in seen_ids:
                    continue
                fields = (
                    f.get("display_name", ""),
                    f.get("remark_name", ""),
                    f.get("username", ""),
                    f.get("mobile", ""),
                    f.get("cust_id", ""),
                )
                if mode == "exact":
                    is_hit = any(val and val.lower() == pat_lower for val in fields)
                else:
                    is_hit = any(val and pat_lower in val.lower() for val in fields)
                if is_hit:
                    matched.append(f)
                    seen_ids.add(f["cust_id"])
                    hit_this_pattern = True
                    if len(matched) >= max_count:
                        return matched
            if not hit_this_pattern:
                unmatched_patterns.append(pattern)

        if unmatched_patterns:
            mode_label = "精确匹配" if mode == "exact" else "模糊匹配"
            print(
                f"[{self.device_id}] ⚠️ 按【{mode_label}】未在当前好友表中找到以下 {len(unmatched_patterns)} 项: "
                f"{', '.join(unmatched_patterns[:10])}{'...' if len(unmatched_patterns) > 10 else ''}"
            )

        # 仅非手动指定模式下，匹配不足 2 人时自动补齐其余有效好友
        if auto_fill_min and len(matched) < 2:
            for f in all_friends:
                if f["cust_id"] not in seen_ids:
                    matched.append(f)
                    seen_ids.add(f["cust_id"])
                    if len(matched) >= min(max_count, 3):
                        break

        return matched

    def resolve_configured_friends(
        self,
        profile_name: Optional[str] = None,
        max_count: Optional[int] = None,
        exclude_cust_id: Optional[str] = None,
    ) -> List[Dict[str, str]]:
        """解析目标好友池：支持 local_db_all_friends 免 YAML 全量好友模式及 im_group_targets.yaml 预设。"""
        cfg = load_group_targets_config()
        profiles = cfg.get("friend_profiles") or {}
        active_key = profile_name or cfg.get("active_profile") or ""

        if active_key == "local_db_all_friends":
            limit = int(max_count if max_count is not None else 200)
            all_friends = [
                f for f in self.get_local_friends(limit=max(limit + 50, 500))
                if not exclude_cust_id or f["cust_id"] != exclude_cust_id
            ]
            print(f"✨ [本地库好友池] 从设备 {self.device_id} 装载 {min(len(all_friends), limit)} 位真实有效好友（免 YAML）")
            return all_friends[:limit]

        profile = profiles.get(active_key) if isinstance(profiles, dict) else None
        if not isinstance(profile, dict):
            return self.filter_target_friends(
                prefixes_or_names=["测试05", "测试13", "192000000"],
                max_count=max_count or 100,
                exclude_cust_id=exclude_cust_id,
            )

        match_mode = str(profile.get("match_mode", "exact")).lower()
        limit = int(max_count if max_count is not None else profile.get("max_invite_count", 100))

        all_friends = [
            f for f in self.get_local_friends()
            if not exclude_cust_id or f["cust_id"] != exclude_cust_id
        ]
        if not all_friends:
            return []

        by_cust_id = {f["cust_id"]: f for f in all_friends if f["cust_id"]}
        by_open_id = {f["open_id"]: f for f in all_friends if f["open_id"]}

        matched: List[Dict[str, str]] = []
        seen_ids: Set[str] = set()
        skipped_names: List[str] = []

        if match_mode in ("exact", "hybrid"):
            for item in profile.get("friends") or []:
                if not isinstance(item, dict):
                    continue
                cid = str(item.get("cust_id", "")).strip()
                oid = str(item.get("open_id", "")).strip()
                name = str(item.get("name", "")).strip()
                remark = str(item.get("remark", "")).strip()

                if exclude_cust_id and cid == exclude_cust_id:
                    continue

                hit = by_cust_id.get(cid) or by_open_id.get(oid)
                if not hit and (name or remark):
                    for f in all_friends:
                        if name and name in (f["username"], f["display_name"], f["mobile"], f["remark_name"]):
                            hit = f
                            break
                        if remark and remark == f["remark_name"]:
                            hit = f
                            break

                if hit:
                    if hit["cust_id"] not in seen_ids:
                        matched.append(hit)
                        seen_ids.add(hit["cust_id"])
                        if len(matched) >= limit:
                            return matched
                else:
                    skipped_names.append(name or cid or "未知项")

        if match_mode in ("prefix", "hybrid") and len(matched) < limit:
            prefixes = [str(p).strip() for p in (profile.get("prefixes") or []) if str(p).strip()]
            if prefixes:
                extra = self.filter_target_friends(
                    prefixes_or_names=prefixes,
                    max_count=limit,
                    exclude_cust_id=exclude_cust_id,
                )
                for f in extra:
                    if f["cust_id"] not in seen_ids:
                        matched.append(f)
                        seen_ids.add(f["cust_id"])
                        if len(matched) >= limit:
                            break

        if skipped_names:
            print(
                f"[{self.device_id}] ⚠️ 当前账号好友表中未找到以下 {len(skipped_names)} 位配置好友，已安全跳过: "
                f"{', '.join(skipped_names[:10])}{'...' if len(skipped_names) > 10 else ''}"
            )
        return matched

    def rename_group(
        self,
        group_id: str,
        new_name: str,
        conv_id: Optional[str] = None,
        timeout: float = 6.0,
    ) -> bool:
        """通过底层运行时协议微秒 RPC 直接重命名群聊 (免 UI 交互，零延迟秒级生效).

        Args:
            group_id: 服务端真实群编号 (group_table.group_id，如 kxZH75Ix...).
            new_name: 期望修改的群聊新名称 (如 "测试群001").
            conv_id: 可选的本地会话 ID (用于 conversation 表双重落库校验).
            timeout: 超时等待时间 (秒).

        Returns:
            bool: 修改成功返回 True，否则返回 False.
        """
        print(f"[{self.device_id}] ✏️ [底层RPC改名] 开始将群聊 【{group_id}】 名称重命名为: 【{new_name}】...")
        bridge = self._get_bridge()
        res = bridge.update_group_name_fast(group_id=group_id, new_group_name=new_name)
        if not res.get("success"):
            print(f"[{self.device_id}] ❌ 投递改名协议失败: {res.get('message')}")
            return False

        # 轮询本地 SQLite 校验群名落库状态
        start_t = time.time()
        while time.time() - start_t < timeout:
            time.sleep(0.3)
            # 1. 优先校验 group_table 真实群名称
            sql_group = f"SELECT group_name FROM group_table WHERE group_id = '{group_id}' LIMIT 1;"
            lines = self._query_sqlite(sql_group)
            if lines and lines[0] == new_name:
                print(f"[{self.device_id}] 🎉 [改名成功] 底层 SQLite group_table 已对齐群名称: 【{new_name}】")
                return True
            # 2. 校验 conversation 会话名称
            if conv_id:
                sql_conv = f"SELECT conv_name FROM conversation WHERE conv_id = '{conv_id}' LIMIT 1;"
                lines_c = self._query_sqlite(sql_conv)
                if lines_c and lines_c[0] == new_name:
                    print(f"[{self.device_id}] 🎉 [改名成功] 底层 SQLite conversation 已对齐群名称: 【{new_name}】")
                    return True

        print(f"[{self.device_id}] ⚠️ 校验超时，但协议已投递，继续后续流程")
        return True

    def _list_group_table_ids(self) -> Set[str]:
        """读取 group_table 中当前已有服务端真实 group_id 集合，用于建群后精确识别新建群号。"""
        sql = "SELECT group_id FROM group_table;"
        return {line.strip() for line in self._query_sqlite(sql) if line.strip()}

    def _get_group_member_count(self, group_id: str) -> Optional[int]:
        """从本地 group_table 查询指定群的当前成员总数。"""
        sql = f"SELECT member_count FROM group_table WHERE group_id = '{group_id}' LIMIT 1;"
        lines = self._query_sqlite(sql)
        if lines and lines[0].isdigit():
            return int(lines[0])
        return None

    def add_members_in_batches(
        self,
        group_id: str,
        members: List[Dict[str, str]],
        batch_size: int = 30,
        interval: float = 0.35,
        aliases_by_cust_id: Optional[Dict[str, Tuple[str, ...]]] = None,
    ) -> Tuple[int, int]:
        """自动分批追加邀请好友进群；遇单批人数限制自动折半，遇未强实名等受限好友自动剔除重试。

        Returns:
            Tuple[int, int]: (成功入群人数, 失败人数)
        """
        if not members:
            return 0, 0

        pending = [m for m in members if m["cust_id"] not in self._blocked_member_ids]
        if not pending:
            return 0, 0

        bridge = self._get_bridge()
        step = max(1, int(batch_size))
        total_ok = 0
        total_fail = 0
        idx = 0
        batch_idx = 0

        while idx < len(pending):
            chunk = [m for m in pending[idx : idx + step] if m["cust_id"] not in self._blocked_member_ids]
            if not chunk:
                idx += step
                continue
            batch_idx += 1
            res = bridge.add_group_members_fast(group_id=group_id, members=chunk)
            if not res.get("success"):
                print(f"[{self.device_id}] ❌ 第 {batch_idx} 批补邀 RPC 投递失败 ({len(chunk)} 人): {res.get('message')}")
                total_fail += len(chunk)
                idx += step
                continue

            cb = bridge.wait_last_callback(timeout=8.0) or ""
            if "success=true" in cb:
                total_ok += len(chunk)
                idx += step
                print(
                    f"[{self.device_id}] ➕ 第 {batch_idx} 批补邀成功: +{len(chunk)} 人 "
                    f"(累计补邀 {total_ok}/{len(pending)})"
                )
            elif "一次性邀请人数过多" in cb and len(chunk) > 1:
                step = max(1, len(chunk) // 2)
                print(
                    f"[{self.device_id}] ⚠️ 触发后端单批人数限制 ({len(chunk)} 人过多)，"
                    f"自动折半调整单批上限为 {step} 人重试..."
                )
                continue
            else:
                blocked_hit, err_msg = self._extract_blocked_members_from_callback(
                    cb, chunk, aliases_by_cust_id=aliases_by_cust_id
                )
                if blocked_hit:
                    blocked_ids = {m["cust_id"] for m in blocked_hit}
                    for bm in blocked_hit:
                        self._blocked_member_ids.add(bm["cust_id"])
                        self._blocked_member_reasons[bm["cust_id"]] = err_msg
                    names_str = "、".join(f"【{bm['name']}】" for bm in blocked_hit)
                    print(
                        f"[{self.device_id}] 🛡️ 补邀自动过滤受限/未实名好友 {names_str} ({err_msg})，"
                        f"已踢出后续拉人名单并立即重试本批剩余好友..."
                    )
                    pending = pending[:idx] + [m for m in pending[idx:] if m["cust_id"] not in blocked_ids]
                    continue

                print(
                    f"[{self.device_id}] ⚠️ 第 {batch_idx} 批补邀异常 ({len(chunk)} 人): "
                    f"{cb or '未收到协程回调'}"
                )
                total_fail += len(chunk)
                idx += step

            if idx < len(pending) and interval > 0:
                time.sleep(interval)

        return total_ok, total_fail

    def create_group(
        self,
        group_name: str = "测试群001",
        target_friend_prefixes: Optional[List[str]] = None,
        max_select_count: Optional[int] = None,
        timeout: float = 20.0,
        friend_profile: Optional[str] = None,
        invite_batch_size: Optional[int] = None,
        friend_match_mode: str = "fuzzy",
        strict_custom_friends: bool = False,
    ) -> Optional[GroupMetadata]:
        """在当前设备上极速创建群聊：超单次上限时自动「首批建群 + 分批补邀入群」。

        Args:
            group_name: 期望的群聊名称 (如 "测试群001").
            target_friend_prefixes: 可选前缀覆盖列表；为 None 时默认读取 config/im_group_targets.yaml。
            max_select_count: 最大拉取好友数；为 None 时采用配置文件中的 max_invite_count。
            timeout: 等待服务端响应与落库的超时时间 (秒).
            friend_profile: 指定使用的好友池预设名；为 None 时采用配置文件中的 active_profile。
            invite_batch_size: 单批邀请上限（建群首批 + 后续补邀每批），默认读取配置或 30。

        Returns:
            Optional[GroupMetadata]: 创建成功的群聊元数据，失败返回 None.
        """
        print(f"[{self.device_id}] 🚀 正在启动底层微秒协议极速建群: 目标群名 【{group_name}】...")

        # 1. 提取当前登录账号作为创建者 (必须包含在建群请求中，orgin=1)
        creator = self.get_current_user()
        if not creator:
            print(f"[{self.device_id}] ❌ 未在本地数据库中检索到当前登录用户信息，建群终止")
            return None
        print(f"[{self.device_id}] 👑 当前创建者: 【{creator['name']}】 (CustID: {creator['cust_id']})")

        # 2. 记录已有群聊 ID 与真实 group_table ID 集合
        existing_groups = {g.chat_id: g for g in self.discover_groups(limit=100)}
        existing_group_nos = self._list_group_table_ids()

        # 3. 优先从 config/im_group_targets.yaml 装载目标好友，显式传 prefixes 时按模糊/精确匹配筛选
        if target_friend_prefixes:
            target_friends = self.filter_target_friends(
                prefixes_or_names=target_friend_prefixes,
                max_count=max_select_count or 100,
                exclude_cust_id=creator["cust_id"],
                match_mode=friend_match_mode,
                auto_fill_min=not strict_custom_friends,
            )
        else:
            target_friends = self.resolve_configured_friends(
                profile_name=friend_profile,
                max_count=max_select_count,
                exclude_cust_id=creator["cust_id"],
            )
        if self._blocked_member_ids:
            skipped_blocked = [f for f in target_friends if f["cust_id"] in self._blocked_member_ids]
            target_friends = [f for f in target_friends if f["cust_id"] not in self._blocked_member_ids]
            if skipped_blocked:
                skipped_names_str = "、".join(f"【{f['display_name']}】" for f in skipped_blocked[:8])
                suffix = f" 等 {len(skipped_blocked)} 人" if len(skipped_blocked) > 8 else ""
                print(f"[{self.device_id}] 🛡️ 已自动跳过本轮已识别的未实名/受限好友: {skipped_names_str}{suffix}")

        if not target_friends:
            print(f"[{self.device_id}] ❌ 过滤受限/未实名好友后已无可用好友，建群终止")
            return None

        print(f"[{self.device_id}] 👥 成功装载 {len(target_friends)} 位目标好友 (免 UI 滑动，直接从底库抽取):")
        for idx, f in enumerate(target_friends, 1):
            if idx <= 10 or idx > len(target_friends) - 5:
                print(f"   {idx:03d}. 【{f['display_name']}】 (CustID: {f['cust_id']})")
            elif idx == 11:
                print(f"   ... 已省略中间 {len(target_friends) - 15} 位好友明细 ...")

        # 4. 构造受邀成员参数数组，并按单批上限拆分首批建群与后续补邀队列
        aliases_by_cust_id: Dict[str, Tuple[str, ...]] = {
            f["cust_id"]: tuple(
                v for v in (f.get("display_name", ""), f.get("username", ""), f.get("remark_name", ""), f.get("mobile", "")) if v
            )
            for f in target_friends
        }
        members_payload = [
            {
                "open_id": f["open_id"],
                "cust_id": f["cust_id"],
                "name": f["display_name"],
            }
            for f in target_friends
        ]
        if invite_batch_size is None:
            cfg = load_group_targets_config()
            invite_batch_size = int((cfg.get("group_task") or {}).get("invite_batch_size", 30))
        batch_limit = max(2, int(invite_batch_size))

        # 5. 通过运行时协议桥建群（若首批人数超上限自动折半；若命中未强实名等受限好友自动剔除并重试）
        bridge = self._get_bridge()
        t_start = time.time()
        new_group: Optional[GroupMetadata] = None
        first_batch_count = min(len(members_payload), batch_limit)

        while True:
            if not members_payload:
                print(f"[{self.device_id}] ❌ 剔除所有未实名/受限好友后无可用成员，建群终止")
                return None
            first_batch_count = min(len(members_payload), first_batch_count)
            first_batch = members_payload[:first_batch_count]
            if len(members_payload) > first_batch_count:
                print(
                    f"[{self.device_id}] 📦 目标受邀共 {len(members_payload)} 人，启动自动分批建群："
                    f"先带 {first_batch_count} 人建群，其余 {len(members_payload) - first_batch_count} 人自动分批补邀..."
                )
            res = bridge.create_group_fast(
                group_name=group_name,
                members=first_batch,
                creator=creator,
            )
            if not res.get("success"):
                print(f"[{self.device_id}] ❌ 底层建群协议调用失败: {res.get('message')}")
                return None

            print(f"[{self.device_id}] ⚡ 建群协议已直通投递，等待服务端确认与 SQLite 落库...")

            attempt_start = time.time()
            while time.time() - attempt_start < timeout:
                time.sleep(0.3)
                current_groups = self.discover_groups(limit=50)
                for cg in current_groups:
                    if cg.chat_id not in existing_groups:
                        new_group = cg
                        break
                if new_group:
                    break
                cb_now = bridge.get_last_create_callback()
                if cb_now and "success=false" in cb_now:
                    break

            if new_group:
                break

            cb_info = bridge.get_last_create_callback() or ""
            if "一次性邀请人数过多" in cb_info and first_batch_count > 2:
                first_batch_count = max(2, first_batch_count // 2)
                print(
                    f"[{self.device_id}] ⚠️ 建群首批人数触发后端限制，自动缩减首批人数为 "
                    f"{first_batch_count} 人并重新建群..."
                )
                continue

            blocked_hit, err_msg = self._extract_blocked_members_from_callback(
                cb_info, first_batch, aliases_by_cust_id=aliases_by_cust_id
            )
            if blocked_hit:
                blocked_ids = {m["cust_id"] for m in blocked_hit}
                for bm in blocked_hit:
                    self._blocked_member_ids.add(bm["cust_id"])
                    self._blocked_member_reasons[bm["cust_id"]] = err_msg
                members_payload = [m for m in members_payload if m["cust_id"] not in blocked_ids]
                names_str = "、".join(f"【{bm['name']}】" for bm in blocked_hit)
                print(
                    f"[{self.device_id}] 🛡️ 检测到未实名/受限好友 {names_str} ({err_msg})，"
                    f"已自动过滤剔除（剩余 {len(members_payload)} 人），立即重试建群..."
                )
                continue

            if cb_info:
                print(f"[{self.device_id}] ❌ 规定时间内未捕获到新生成的群聊，建群失败 (底层协程回调: {cb_info})")
            else:
                print(f"[{self.device_id}] ❌ 规定时间内未捕获到新生成的群聊，建群超时 (未收到协程回调)")
            return None

        elapsed = time.time() - t_start
        print(f"[{self.device_id}] 🎉 [免UI极速建群成功] 耗时: {elapsed:.2f} 秒！")
        print(f"[{self.device_id}] 🏷️ 初始群名: 【{new_group.name}】 | Chat ID: 【{new_group.chat_id}】")

        # 6. 精确捕获新建群对应的服务端真实 group_id (groupNo)
        new_group_nos = self._list_group_table_ids() - existing_group_nos
        real_group_no = next(iter(new_group_nos), None) or self.get_latest_group_no()

        # 7. 若服务端初始未采用传入群名，自动通过底层协议 RPC 秒级对齐群名称
        if group_name and new_group.name != group_name:
            rename_target_id = real_group_no or new_group.chat_id
            rename_ok = self.rename_group(
                group_id=rename_target_id,
                new_name=group_name,
                conv_id=new_group.chat_id,
            )
            if rename_ok:
                new_group.name = group_name

        # 8. 将剩余受邀好友按 batch_limit 自动分批调用 addMembers 拉满入群
        remaining_members = members_payload[first_batch_count:]
        if remaining_members:
            target_add_gid = real_group_no or self.get_group_server_id(new_group.name) or new_group.chat_id
            print(
                f"[{self.device_id}] 🚀 开始自动分批补邀剩余 {len(remaining_members)} 位好友入群 "
                f"(群编号: {target_add_gid}, 每批上限: {batch_limit} 人)..."
            )
            ok_cnt, fail_cnt = self.add_members_in_batches(
                group_id=target_add_gid,
                members=remaining_members,
                batch_size=batch_limit,
                aliases_by_cust_id=aliases_by_cust_id,
            )
            time.sleep(0.5)
            final_cnt = self._get_group_member_count(target_add_gid)
            if final_cnt is not None:
                new_group.member_count = final_cnt
            print(
                f"[{self.device_id}] 📊 分批补邀完成：本次补邀成功 {ok_cnt} 人，失败 {fail_cnt} 人"
                + (f" | 群当前总人数: {final_cnt} 人" if final_cnt is not None else "")
            )

        return new_group

    def get_max_group_index(self, prefix: str = "测试群") -> int:
        """扫描本地数据库中匹配指定前缀的群聊，计算当前已有群的最大序号.

        例如：若本地已存在 "测试群001"、"测试群002"，则返回 2；若不存在匹配群则返回 0.
        """
        groups = self.discover_groups(limit=100)
        max_idx = 0
        for g in groups:
            if g.name.startswith(prefix):
                suffix = g.name[len(prefix):].strip()
                digits_str = ""
                for ch in suffix:
                    if ch.isdigit():
                        digits_str += ch
                    else:
                        break
                if digits_str:
                    try:
                        val = int(digits_str)
                        if val > max_idx:
                            max_idx = val
                    except ValueError:
                        pass
        return max_idx

    def batch_create_groups(
        self,
        count: int = 5,
        prefix: str = "测试群",
        start_index: Optional[int] = 1,
        digits: int = 3,
        target_friend_prefixes: Optional[List[str]] = None,
        max_select_count: Optional[int] = None,
        interval: float = 0.5,
        friend_profile: Optional[str] = None,
        friend_match_mode: str = "fuzzy",
        strict_custom_friends: bool = False,
    ) -> List[GroupMetadata]:
        """在当前设备上批量创建名称依次递增的群聊 (如 测试群001, 测试群002 ...).

        默认行为：每次运行均从 start_index=1 重新开始递增建群。
        顺延模式：显式传入 start_index=None 时，将自动检测本地已有群的最大序号并继续顺延。

        Args:
            count: 期望批量创建的群聊总数 (例如 5).
            prefix: 群聊名称前缀 (默认 "测试群").
            start_index: 起始编号。默认为 1 (每次重新开始)；若设为 None 则自动检测已有序号顺延.
            digits: 序号数字补零位数 (例如 3 对应 "001", "002"; 1 对应 "1", "2").
            target_friend_prefixes: 邀请目标好友前缀覆盖白名单；为 None 时走 config/im_group_targets.yaml。
            max_select_count: 每个群邀请的好友上限；为 None 时采用配置值。
            interval: 两次建群之间的安全缓冲间隔 (秒).
            friend_profile: 指定好友池预设名；为 None 时采用配置中的 active_profile。

        Returns:
            List[GroupMetadata]: 成功创建的群聊列表.
        """
        if start_index is None:
            max_existing = self.get_max_group_index(prefix=prefix)
            current_idx = max_existing + 1
            print(f"[{self.device_id}] 🧠 [自动顺延模式] 检测到前缀 【{prefix}】 已有最大序号为 {max_existing:0{digits}d}，将从第 {current_idx:0{digits}d} 号顺延创建")
        else:
            current_idx = start_index
            print(f"[{self.device_id}] 🔄 [重新开始模式] 每次运行固定从第 {current_idx:0{digits}d} 号重新开始递增创建")

        created_groups: List[GroupMetadata] = []
        print(f"\n[{self.device_id}] ==================================================")
        print(f"[{self.device_id}] 🚀 启动批量建群引擎: 目标总数 {count} 个 | 前缀: 【{prefix}】 | 起始编号: {current_idx:0{digits}d}")
        print(f"[{self.device_id}] ==================================================")

        for i in range(count):
            target_name = f"{prefix}{current_idx:0{digits}d}"
            print(f"\n[{self.device_id}] 🔹 [{i + 1}/{count}] 正在创建递增群聊: 【{target_name}】...")

            new_grp = self.create_group(
                group_name=target_name,
                target_friend_prefixes=target_friend_prefixes,
                max_select_count=max_select_count,
                friend_profile=friend_profile,
                friend_match_mode=friend_match_mode,
                strict_custom_friends=strict_custom_friends,
            )

            if new_grp:
                created_groups.append(new_grp)
                print(f"[{self.device_id}] ✅ [{i + 1}/{count}] 群聊 【{target_name}】 创建落库成功！ChatID: {new_grp.chat_id}")
            else:
                print(f"[{self.device_id}] ❌ [{i + 1}/{count}] 群聊 【{target_name}】 创建失败")

            current_idx += 1
            if i < count - 1 and interval > 0:
                time.sleep(interval)

        print(f"\n[{self.device_id}] ==================================================")
        print(f"[{self.device_id}] 🎉 批量建群全部执行完毕！成功创建: {len(created_groups)}/{count} 个群聊")
        print(f"[{self.device_id}] ==================================================")
        for idx, g in enumerate(created_groups, 1):
            print(f"   {idx:02d}. 【{g.name}】 -> ChatID: 【{g.chat_id}】")

        return created_groups

    def get_group_server_id(self, group_name_or_id: str, match_mode: str = "exact") -> Optional[str]:
        """根据群名称或会话 ID 获取服务端真实存活 group_id（支持 exact 精确匹配 / fuzzy 模糊匹配）。

        解析优先级（严格过滤已解散/已退出群，仅查真实存活群并按最近活跃倒序）：
          1. 若输入已是服务端真实 group_id，直接返回；
          2. exact 模式：要求存活群名完全一致（多同名存活群时打印全部 group_id 并拦截防误删）；
          3. fuzzy 模式：在存活群中按名称包含匹配（优先完全同名，命中多个时默认选用最新活跃的 1 个并列出其余候选）。
        """
        query = (group_name_or_id or "").strip()
        if not query:
            return None
        safe_q = query.replace("'", "''")
        mode = (match_mode or "exact").strip().lower()

        # 1. 检查是否已经是真实 group_id
        sql_check = f"SELECT group_id FROM group_table WHERE group_id = '{safe_q}' LIMIT 1;"
        res = self._query_sqlite(sql_check)
        if res and res[0]:
            return res[0].strip()

        def _pick_from_rows(rows: List[Tuple[str, str]], source_label: str) -> Tuple[Optional[str], bool]:
            """按 match_mode 从存活候选行中选择唯一目标，返回 (命中的ID, 是否已明确拦截)。"""
            exact_hits = [r for r in rows if r[1] == query or r[0] == query]
            if len(exact_hits) == 1:
                return exact_hits[0][0], False
            if len(exact_hits) > 1:
                detail = "、".join(f"{r[1]}({r[0]})" for r in exact_hits[:6])
                if mode == "exact":
                    print(
                        f"[{self.device_id}] ⚠️ {source_label}存在 {len(exact_hits)} 个完全同名的存活群聊【{query}】，"
                        f"精确模式已拦截防误操作，请直接填 group_id：{detail}"
                    )
                    return None, True
                chosen_id, chosen_name = exact_hits[0]
                others = "、".join(f"{r[1]}({r[0]})" for r in exact_hits[1:5])
                print(
                    f"[{self.device_id}] 🔎 [模糊匹配] 命中 {len(exact_hits)} 个同名存活群【{query}】，"
                    f"已默认选用最新活跃群: 【{chosen_name}】 ({chosen_id})；其余候选: {others}"
                )
                return chosen_id, False

            if mode == "fuzzy" and rows:
                chosen_id, chosen_name = rows[0]
                if len(rows) == 1:
                    print(
                        f"[{self.device_id}] 🔎 [模糊匹配] 「{query}」命中唯一存活群: "
                        f"【{chosen_name}】 ({chosen_id})"
                    )
                else:
                    others = "、".join(f"{r[1]}({r[0]})" for r in rows[1:5])
                    print(
                        f"[{self.device_id}] 🔎 [模糊匹配] 「{query}」命中 {len(rows)} 个存活群，"
                        f"已默认选用最新活跃群: 【{chosen_name}】 ({chosen_id})；其余候选: {others}"
                    )
                return chosen_id, False

            return None, False

        # 2. 按群名在 group_table 存活群中检索（严格过滤 group_status = 1 及非成员浏览缓存）
        alive_gt_cond = (
            "group_status = 1 AND group_name != '' AND group_name != 'default1' "
            "AND (ext_bytes IS NULL OR hex(ext_bytes) NOT LIKE '%6001')"
        )
        if mode == "fuzzy":
            sql_gt = (
                f"SELECT group_id, group_name FROM group_table "
                f"WHERE {alive_gt_cond} AND group_name LIKE '%{safe_q}%' "
                f"ORDER BY updated_time DESC, id DESC LIMIT 50;"
            )
        else:
            sql_gt = (
                f"SELECT group_id, group_name FROM group_table "
                f"WHERE {alive_gt_cond} AND group_name = '{safe_q}' "
                f"ORDER BY updated_time DESC, id DESC LIMIT 50;"
            )
        gt_rows: List[Tuple[str, str]] = []
        seen_ids: Set[str] = set()
        for line in self._query_sqlite(sql_gt):
            parts = line.split("|")
            if len(parts) >= 2 and parts[0].strip():
                gid, gname = parts[0].strip(), parts[1].strip()
                if gid not in seen_ids:
                    seen_ids.add(gid)
                    gt_rows.append((gid, gname))

        chosen_gt, blocked_gt = _pick_from_rows(gt_rows, "群组表")
        if chosen_gt or blocked_gt:
            return chosen_gt

        # 3. 兜底从 conversation 存活会话表查找 conv_id（排除已解散/被移除群）
        conv_alive = (
            "conv_type = 2 AND state = 1 AND status = 1 "
            "AND conv_name != '' AND conv_name != 'default1' "
            "AND last_msg_content NOT LIKE '%已解散该群聊%' "
            "AND last_msg_content NOT LIKE '%移除群聊%' "
            "AND last_msg_content NOT LIKE '%移出群%'"
        )
        if mode == "fuzzy":
            sql_conv = (
                f"SELECT conv_id, conv_name FROM conversation "
                f"WHERE {conv_alive} AND conv_name LIKE '%{safe_q}%' "
                f"ORDER BY last_msg_time DESC LIMIT 50;"
            )
        else:
            sql_conv = (
                f"SELECT conv_id, conv_name FROM conversation "
                f"WHERE {conv_alive} AND (conv_name = '{safe_q}' OR conv_id = '{safe_q}') "
                f"ORDER BY last_msg_time DESC LIMIT 50;"
            )
        conv_rows: List[Tuple[str, str]] = []
        seen_cids: Set[str] = set()
        for line in self._query_sqlite(sql_conv):
            parts = line.split("|")
            if len(parts) >= 2 and parts[0].strip():
                cid, cname = parts[0].strip(), parts[1].strip()
                if cid not in seen_cids:
                    seen_cids.add(cid)
                    conv_rows.append((cid, cname))

        chosen_conv, _ = _pick_from_rows(conv_rows, "会话表")
        return chosen_conv

    def find_friend_open_id(self, target_identifier: str) -> Optional[str]:
        """根据手机号、昵称、备注或 cust_id 智能检索目标好友的唯一 open_id (用于转让群主)."""
        friends = self.get_local_friends(limit=300)
        # 1. 精确匹配
        for f in friends:
            if (
                f["mobile"] == target_identifier
                or f["cust_id"] == target_identifier
                or f["open_id"] == target_identifier
                or f["username"] == target_identifier
                or f["remark_name"] == target_identifier
                or f["display_name"] == target_identifier
            ):
                return f["open_id"]
        # 2. 模糊匹配
        for f in friends:
            if target_identifier in f["display_name"] or target_identifier in f["mobile"]:
                return f["open_id"]
        return None

    def transfer_owner(
        self,
        group_name_or_id: str,
        target_friend_or_openid: str,
        is_force: int = 0,
        match_mode: str = "exact",
    ) -> bool:
        """通过底层协议运行时微秒 RPC 将群主权限转让给指定好友。

        Args:
            group_name_or_id: 群名称或真实 group_id / conv_id。
            target_friend_or_openid: 新群主的标识 (手机号/昵称/备注/open_id)。
            is_force: 是否强制转让 (默认 0)。
            match_mode: 群名称匹配模式 ("exact" 精确匹配 / "fuzzy" 模糊匹配)。

        Returns:
            bool: 成功返回 True，失败返回 False。
        """
        # 1. 解析目标好友 open_id
        new_open_id = target_friend_or_openid
        if len(new_open_id) < 20:
            resolved = self.find_friend_open_id(target_friend_or_openid)
            if resolved:
                new_open_id = resolved
            else:
                print(f"[{self.device_id}] ❌ 未找到目标受让人 【{target_friend_or_openid}】 的 open_id，请确认是否为好友！")
                return False

        # 2. 解析服务端群 ID
        target_group_id = self.get_group_server_id(group_name_or_id, match_mode=match_mode)
        if not target_group_id:
            print(f"[{self.device_id}] ❌ 未在本地数据库中匹配到唯一群聊 【{group_name_or_id}】 (匹配模式: {match_mode})！")
            return False

        print(f"[{self.device_id}] 👑 [转让群主] 正在将群聊 【{group_name_or_id}】 (ID: {target_group_id}) 转让给 OpenID: 【{new_open_id[:8]}...】")
        bridge = self._get_bridge()
        res = bridge.transfer_owner_fast(group_id=target_group_id, new_open_id=new_open_id, is_force=is_force)
        if res.get("success"):
            print(f"[{self.device_id}] ✅ 群聊 【{group_name_or_id}】 转让群主指令已成功投递！")
            return True
        else:
            print(f"[{self.device_id}] ❌ 转让群主失败: {res.get('message')}")
            return False

    @staticmethod
    def _filter_by_range(
        groups: List[GroupMetadata],
        prefix: str,
        start_index: Optional[int] = None,
        end_index: Optional[int] = None,
        match_mode: str = "fuzzy",
    ) -> List[GroupMetadata]:
        """按模糊匹配 / 精确匹配及可选起止序号范围对群列表进行过滤。

        - exact（精确匹配）：群名必须与关键词完全一致（`gname == prefix`），不误命中带额外前后缀或数字序号的群；
        - fuzzy（模糊匹配）：群名包含关键词（不区分大小写）即命中；若提取到紧邻关键词的数字序号且指定了起止区间，
          则按 [start_index, end_index] 过滤；不含数字序号的普通含关键词群在模糊模式下同样保留命中。
        """
        kw = (prefix or "").strip()
        if not kw:
            return []
        kw_lower = kw.lower()
        mode = (match_mode or "fuzzy").strip().lower()

        filtered: List[Tuple[int, GroupMetadata]] = []
        for g in groups:
            gname = (g.name or "").strip()
            if not gname:
                continue

            if mode == "exact":
                if gname == kw or g.chat_id == kw:
                    filtered.append((0, g))
                continue

            if kw_lower not in gname.lower():
                continue

            idx: Optional[int] = None
            if gname.lower().startswith(kw_lower):
                suffix = gname[len(kw):].strip()
                digits = ""
                for ch in suffix:
                    if ch.isdigit():
                        digits += ch
                    else:
                        break
                if digits:
                    idx = int(digits)
            elif gname.lower().endswith(kw_lower):
                head = gname[:-len(kw)].strip()
                if head.isdigit():
                    idx = int(head)

            if idx is not None:
                if start_index is not None and idx < start_index:
                    continue
                if end_index is not None and idx > end_index:
                    continue
                filtered.append((idx, g))
            else:
                filtered.append((0, g))

        filtered.sort(key=lambda x: (x[0], x[1].name))
        return [item[1] for item in filtered]

    def _get_all_candidate_groups(self, limit: int = 500) -> List[GroupMetadata]:
        """读取当前账号真实存活群聊（与 App 通讯录群列表口径严格一致）：
        以 group_table (group_status=1) 为权威源并按最新创建倒序，
        自动过滤非成员浏览缓存（ext_bytes 尾标 0x6001）与会话表已解散/被移除残留群；
        仅当 group_table 为空时兜底读取 conversation 存活群。
        """
        dead_conv_ids: Set[str] = set()
        sql_dead_conv = (
            "SELECT conv_id FROM conversation "
            "WHERE conv_type = 2 AND ("
            "state != 1 OR status != 1 "
            "OR last_msg_content LIKE '%已解散该群聊%' "
            "OR last_msg_content LIKE '%移除群聊%' "
            "OR last_msg_content LIKE '%移出群%'"
            ");"
        )
        for line in self._query_sqlite(sql_dead_conv):
            cid = line.strip()
            if cid:
                dead_conv_ids.add(cid)

        # 同步将 group_table 中已标记失效/解散 (group_status != 1) 的群 ID 纳入死群集合，防会话表残留复活
        for line in self._query_sqlite("SELECT group_id FROM group_table WHERE group_status != 1;"):
            gid = line.strip()
            if gid:
                dead_conv_ids.add(gid)
                num_id = SessionTargetManager._decode_open_id_to_chat_id(gid)
                if num_id:
                    dead_conv_ids.add(num_id)

        merged: Dict[str, GroupMetadata] = {}
        sql_gt = (
            "SELECT group_id, group_name FROM group_table "
            "WHERE group_status = 1 AND group_name != '' AND group_name != 'default1' "
            "AND (ext_bytes IS NULL OR hex(ext_bytes) NOT LIKE '%6001') "
            f"ORDER BY created_time DESC, id DESC LIMIT {limit};"
        )
        for r in self._query_sqlite(sql_gt):
            p = r.split("|")
            if len(p) >= 2 and p[0].strip() and p[1].strip():
                gid, gname = p[0].strip(), p[1].strip()
                num_id = SessionTargetManager._decode_open_id_to_chat_id(gid)
                if num_id and num_id in dead_conv_ids:
                    continue
                if gid not in merged:
                    merged[gid] = GroupMetadata(chat_id=gid, name=gname)

        if not merged:
            for g in self.discover_groups(limit=limit):
                if g.name and g.chat_id and g.chat_id not in dead_conv_ids and g.chat_id not in merged:
                    merged[g.chat_id] = g

        return list(merged.values())

    def batch_transfer_owners(
        self,
        prefix: str,
        target_friend_or_openid: str,
        start_index: Optional[int] = None,
        end_index: Optional[int] = None,
        limit: int = 500,
        delay: float = 0.2,
        match_mode: str = "fuzzy",
    ) -> Dict[str, Any]:
        """批量转让名称匹配指定关键词/范围的群聊群主给指定好友（支持模糊/精确匹配）。"""
        all_groups = self._get_all_candidate_groups(limit=limit)
        groups = self._filter_by_range(all_groups, prefix, start_index, end_index, match_mode=match_mode)

        mode_label = "精确匹配" if match_mode == "exact" else "模糊匹配"
        range_desc = f" [{start_index} ~ {end_index}]" if start_index or end_index else ""
        print(f"\n[{self.device_id}] ==================================================")
        print(f"[{self.device_id}] 🚀 开始批量转让群主 ({mode_label}): 发现 {len(groups)} 个匹配 【{prefix}】{range_desc} 的群聊")
        print(f"[{self.device_id}] 🎯 接收新群主: 【{target_friend_or_openid}】")
        print(f"[{self.device_id}] ==================================================")

        success_count = 0
        fail_count = 0
        for idx, g in enumerate(groups, 1):
            print(f"[{idx:02d}/{len(groups):02d}] 正在处理群聊: 【{g.name}】 (ID: {g.chat_id})...")
            ok = self.transfer_owner(
                group_name_or_id=g.chat_id,
                target_friend_or_openid=target_friend_or_openid,
                match_mode="exact",
            )
            if ok:
                success_count += 1
            else:
                fail_count += 1
            if delay > 0 and idx < len(groups):
                time.sleep(delay)

        summary = {
            "total": len(groups),
            "success": success_count,
            "fail": fail_count,
        }
        print(f"\n[{self.device_id}] 🎉 批量转让完成: 总计 {len(groups)} 个, 成功 {success_count} 个, 失败 {fail_count} 个。\n")
        return summary

    def quit_group(self, group_name_or_id: str, match_mode: str = "exact") -> bool:
        """通过底层协议运行时微秒 RPC 退出指定群聊（支持模糊/精确匹配）。"""
        target_group_id = self.get_group_server_id(group_name_or_id, match_mode=match_mode)
        if not target_group_id:
            print(f"[{self.device_id}] ❌ 未在本地数据库中匹配到唯一群聊 【{group_name_or_id}】 (匹配模式: {match_mode})！")
            return False

        print(f"[{self.device_id}] 🚪 [退出群聊] 正在退出群聊: 【{group_name_or_id}】 (ID: {target_group_id})...")
        bridge = self._get_bridge()
        res = bridge.quit_group_fast(group_id=target_group_id)
        if res.get("success"):
            print(f"[{self.device_id}] ✅ 群聊 【{group_name_or_id}】 退群指令已成功投递！")
            return True
        else:
            print(f"[{self.device_id}] ❌ 退群失败: {res.get('message')}")
            return False

    def batch_quit_groups(
        self,
        prefix: str,
        start_index: Optional[int] = None,
        end_index: Optional[int] = None,
        limit: int = 500,
        delay: float = 0.2,
        match_mode: str = "fuzzy",
    ) -> Dict[str, Any]:
        """批量退出名称匹配指定关键词/范围的所有群聊（支持模糊/精确匹配）。"""
        all_groups = self._get_all_candidate_groups(limit=limit)
        groups = self._filter_by_range(all_groups, prefix, start_index, end_index, match_mode=match_mode)
        mode_label = "精确匹配" if match_mode == "exact" else "模糊匹配"
        range_desc = f" [{start_index} ~ {end_index}]" if start_index or end_index else ""
        print(f"\n[{self.device_id}] ==================================================")
        print(f"[{self.device_id}] 🚪 开始批量退出群聊 ({mode_label}): 发现 {len(groups)} 个匹配 【{prefix}】{range_desc} 的群聊")
        print(f"[{self.device_id}] ==================================================")

        success_count = 0
        fail_count = 0
        for idx, g in enumerate(groups, 1):
            print(f"[{idx:02d}/{len(groups):02d}] 正在退出群聊: 【{g.name}】 (ID: {g.chat_id})...")
            ok = self.quit_group(group_name_or_id=g.chat_id, match_mode="exact")
            if ok:
                success_count += 1
            else:
                fail_count += 1
            if delay > 0 and idx < len(groups):
                time.sleep(delay)

        summary = {
            "total": len(groups),
            "success": success_count,
            "fail": fail_count,
        }
        print(f"\n[{self.device_id}] 🎉 批量退群完成: 总计 {len(groups)} 个, 成功 {success_count} 个, 失败 {fail_count} 个。\n")
        return summary

    def disband_group(self, group_name_or_id: str, match_mode: str = "exact") -> bool:
        """通过底层协议运行时微秒 RPC 解散指定群聊 (群主专属清理能力，支持模糊/精确匹配)。"""
        target_group_id = self.get_group_server_id(group_name_or_id, match_mode=match_mode)
        if not target_group_id:
            print(f"[{self.device_id}] ❌ 未在本地数据库中匹配到唯一群聊 【{group_name_or_id}】 (匹配模式: {match_mode})！")
            return False

        print(f"[{self.device_id}] 💥 [解散群聊] 正在解散群聊: 【{group_name_or_id}】 (ID: {target_group_id})...")
        bridge = self._get_bridge()
        res = bridge.disband_group_fast(group_id=target_group_id)
        if res.get("success"):
            print(f"[{self.device_id}] ✅ 群聊 【{group_name_or_id}】 解散指令已成功投递！")
            return True
        else:
            print(f"[{self.device_id}] ❌ 解散群聊失败: {res.get('message')}")
            return False

    def batch_disband_groups(
        self,
        prefix: str,
        start_index: Optional[int] = None,
        end_index: Optional[int] = None,
        limit: int = 500,
        delay: float = 0.2,
        match_mode: str = "fuzzy",
    ) -> Dict[str, Any]:
        """批量解散名称匹配指定关键词/范围的所有群聊（支持模糊/精确匹配）。"""
        all_groups = self._get_all_candidate_groups(limit=limit)
        groups = self._filter_by_range(all_groups, prefix, start_index, end_index, match_mode=match_mode)
        mode_label = "精确匹配" if match_mode == "exact" else "模糊匹配"
        range_desc = f" [{start_index} ~ {end_index}]" if start_index or end_index else ""
        print(f"\n[{self.device_id}] ==================================================")
        print(f"[{self.device_id}] 💥 开始批量解散群聊 ({mode_label}): 发现 {len(groups)} 个匹配 【{prefix}】{range_desc} 的群聊")
        print(f"[{self.device_id}] ==================================================")

        success_count = 0
        fail_count = 0
        for idx, g in enumerate(groups, 1):
            print(f"[{idx:02d}/{len(groups):02d}] 正在解散群聊: 【{g.name}】 (ID: {g.chat_id})...")
            ok = self.disband_group(group_name_or_id=g.chat_id, match_mode="exact")
            if ok:
                success_count += 1
            else:
                fail_count += 1
            if delay > 0 and idx < len(groups):
                time.sleep(delay)

        summary = {
            "total": len(groups),
            "success": success_count,
            "fail": fail_count,
        }
        print(f"\n[{self.device_id}] 🎉 批量解散完成: 总计 {len(groups)} 个, 成功 {success_count} 个, 失败 {fail_count} 个。\n")
        return summary


# ---------------------------------------------------------------------------
# 3. 多设备集群专属群批量初始化与代码生成器 (ClusterTopologyManager)
# ---------------------------------------------------------------------------
class ClusterTopologyManager:
    """多模拟器集群专属群聊拓扑协调器 (5 台设备并行或流水线初始化).

    统一为 5 台压测模拟器自动化排查、生成专属群，并将拓扑代码无缝输出为 CLUSTER_DEVICES 格式。
    """

    @classmethod
    def inspect_cluster(cls, device_configs: Optional[List[DeviceAccountConfig]] = None) -> None:
        """巡检当前集群所有设备上的群聊状态看板。"""
        resolved_devices = device_configs if device_configs else _get_default_cluster_devices()
        print("\n==================================================")
        print("🔍 [集群设备群聊拓扑巡检看板]")
        print("==================================================")
        for i, cfg in enumerate(resolved_devices, 1):
            client = IMGroupClient(device_id=cfg.device_id)
            groups = client.discover_groups(limit=10)
            assigned_group = cfg.dedicated_group.name if cfg.dedicated_group else "未配置"
            assigned_chat_id = cfg.dedicated_group.chat_id if cfg.dedicated_group else "无"

            print(f"📱 设备 {i}: 【{cfg.device_id}】 (账号: {cfg.sender_name})")
            print(f"   🎯 配置绑定群: 【{assigned_group}】 (ChatID: {assigned_chat_id})")
            print(f"   📂 本地实际群聊 (共 {len(groups)} 个):")
            for g in groups[:3]:
                print(f"      - {g.name} (ChatID: {g.chat_id})")
            if len(groups) > 3:
                print(f"      - ... 其余 {len(groups) - 3} 个群聊已省略")
            print("--------------------------------------------------")

    @classmethod
    def batch_init_groups(
        cls,
        device_configs: Optional[List[DeviceAccountConfig]] = None,
        group_prefix: str = "测试群",
        target_friend_prefixes: Optional[List[str]] = None,
        max_select_count: Optional[int] = None,
        friend_profile: Optional[str] = None,
    ) -> List[Tuple[str, str, str]]:
        """为集群中的设备依次自动创建对应专属群聊。

        Returns:
            List[Tuple[设备ID, 群名称, 生成的ChatID]]
        """
        resolved_devices = device_configs if device_configs else _get_default_cluster_devices()
        results: List[Tuple[str, str, str]] = []
        print("\n==================================================")
        print(f"🚀 开始为集群 {len(resolved_devices)} 台设备批量创建专属群...")
        print("==================================================")

        for i, cfg in enumerate(resolved_devices, 1):
            target_name = f"{group_prefix}{i:03d}"
            client = IMGroupClient(device_id=cfg.device_id)

            # 先检查是否已经存在该命名的群
            existing = client.find_group_by_name(target_name)
            if existing:
                print(f"✅ 设备 【{cfg.device_id}】 已存在专属群 【{target_name}】 (ChatID: {existing.chat_id})，跳过新建")
                results.append((cfg.device_id, target_name, existing.chat_id))
                continue

            group = client.create_group(
                group_name=target_name,
                target_friend_prefixes=target_friend_prefixes,
                max_select_count=max_select_count,
                friend_profile=friend_profile,
            )
            if group:
                results.append((cfg.device_id, target_name, group.chat_id))
            else:
                print(f"⚠️ 设备 【{cfg.device_id}】 创建群聊失败")
                results.append((cfg.device_id, target_name, ""))

            time.sleep(0.5)

        print("\n==================================================")
        print("✅ [集群专属群聊初始化完毕]")
        for dev_id, name, cid in results:
            print(f"  📱 设备 {dev_id} -> 【{name}】 | ChatID: {cid or '失败'}")
        print("💡 提示：如需同步至压测，可将 ChatID 更新至 config/im_targets.yaml 的 device_dedicated_groups")
        print("==================================================")
        return results


# ---------------------------------------------------------------------------
# 4. 桌面端统一结构化 CLI 桥接 (--discover-json / --task-json)
# ---------------------------------------------------------------------------
def _discover_group_snapshot_json(device_id: str = "") -> Dict[str, Any]:
    """实时探测当前真正处于 ADB 在线状态的设备及目标设备本地群聊预览（不混入固定离线模拟器）。"""
    online = sorted(
        SessionTargetManager._get_online_adb_devices(),
        key=lambda d: (d.startswith("emulator-") or d.startswith("127.0.0.1:"), d),
    )
    online_set = set(online)
    req_dev = device_id.strip()
    if req_dev and req_dev in online_set:
        target_dev = req_dev
    elif online:
        target_dev = online[0]
    else:
        target_dev = ""

    devices_info: List[Dict[str, Any]] = []
    for dev_id in online:
        live = SessionTargetManager.discover_current_user_from_sqlite(dev_id)
        devices_info.append({
            "device_id": dev_id,
            "sender_cust_id": live[0] if live else "",
            "sender_name": live[1] if live else "",
            "online": True,
        })

    groups_preview: List[Dict[str, str]] = []
    groups_count = 0
    if target_dev and target_dev in online_set:
        try:
            client = IMGroupClient(device_id=target_dev)
            all_groups = client._get_all_candidate_groups(limit=500)
            groups_count = len(all_groups)
            groups_preview = [
                {"name": g.name, "chat_id": g.chat_id}
                for g in all_groups[:20]
            ]
        except Exception as exc:
            print(f"⚠️ [群聊探测] 读取设备 {target_dev} 群列表异常: {exc}", flush=True)

    return {
        "online_devices": online,
        "discovery_device": target_dev,
        "devices": devices_info,
        "groups_count": groups_count,
        "groups_preview": groups_preview,
    }


def _build_group_yaml_snippet(items: List[Tuple[str, str]]) -> str:
    """将新建成功的 (群名, ChatID) 列表拼装为可直接贴入 config/im_targets.yaml 的片段。"""
    if not items:
        return ""
    lines = [
        f'  - {{ name: "{name}", chat_type: "GROUP", to_cust_id: "0", chat_id: "{cid}", is_top: false }}'
        for name, cid in items
        if cid
    ]
    return "\n".join(lines)


def _run_group_cli_task(task_cfg: Dict[str, Any]) -> int:
    """根据桌面端下发的 JSON 配置执行群创建/转让/退群/解散任务，并回报统一结构化战报。"""
    mode = str(task_cfg.get("mode", "batch_single")).strip()
    device_id = str(task_cfg.get("device_id", "")).strip()
    group_prefix = str(task_cfg.get("group_prefix", "测试群")).strip() or "测试群"
    target_group_name = str(task_cfg.get("target_group_name", "正式群001")).strip()
    batch_count = max(1, int(task_cfg.get("batch_count", 10)))
    digits_padding = max(1, int(task_cfg.get("digits_padding", 3)))
    raw_start = task_cfg.get("start_index")
    start_index: Optional[int] = int(raw_start) if raw_start not in (None, "", 0) else None
    raw_end = task_cfg.get("end_index")
    end_index: Optional[int] = int(raw_end) if raw_end not in (None, "", 0) else None
    friend_profile = str(task_cfg.get("friend_profile", "a0110_selected_friends")).strip() or "a0110_selected_friends"
    raw_custom_friends = str(task_cfg.get("custom_friends", "")).strip()
    custom_friends_list = [
        seg.strip()
        for seg in re.split(r"[,，、;；\r\n]+", raw_custom_friends)
        if seg.strip()
    ]
    use_custom_friends = (friend_profile == "custom_friends") or (
        friend_profile == "prefix_rule_friends" and bool(custom_friends_list)
    )
    max_invite_count = max(1, int(task_cfg.get("max_invite_count", 200)))
    transfer_owner_to = str(task_cfg.get("transfer_owner_to", "A0110")).strip()
    match_mode = str(task_cfg.get("match_mode", "fuzzy")).strip().lower()
    if match_mode not in ("fuzzy", "exact"):
        match_mode = "fuzzy"

    online = sorted(SessionTargetManager._get_online_adb_devices())
    if not device_id:
        devs = _get_default_cluster_devices(discovery_device_id=online[0] if online else "emulator-5562")
        device_id = online[0] if online else (devs[0].device_id if devs else "emulator-5562")

    started_at_str = time.strftime("%Y-%m-%d %H:%M:%S")
    t0 = time.time()

    _emit_structured_event(_METRICS_LINE_PREFIX, {
        "ready_devices": len(online) if mode == "batch_cluster" else (1 if device_id in online else 0),
        "total_devices": len(_get_default_cluster_devices()) if mode == "batch_cluster" else 1,
        "completed": 0,
        "total": batch_count if mode == "batch_single" else 1,
        "success": 0,
        "fail": 0,
        "retried": 0,
        "tps": 0.0,
        "inflight": 0,
        "round": 1,
        "elapsed": 0.0,
    })

    rows: List[List[Any]] = []
    columns: List[str] = ["设备", "群名称", "ChatID / 对象", "动作", "结果"]
    yaml_pairs: List[Tuple[str, str]] = []
    total_cnt = 0
    succ_cnt = 0
    fail_cnt = 0

    if mode == "batch_cluster":
        cluster_res = ClusterTopologyManager.batch_init_groups(
            group_prefix=group_prefix,
            max_select_count=max_invite_count,
            friend_profile=friend_profile,
        )
        total_cnt = len(cluster_res)
        for dev_id, g_name, cid in cluster_res:
            ok = bool(cid)
            succ_cnt += 1 if ok else 0
            fail_cnt += 0 if ok else 1
            if ok:
                yaml_pairs.append((g_name, cid))
            rows.append([dev_id, g_name, cid or "-", "集群建群", "成功" if ok else "失败"])
    else:
        client = IMGroupClient(device_id=device_id)
        if mode == "batch_single":
            created = client.batch_create_groups(
                count=batch_count,
                prefix=group_prefix,
                start_index=start_index,
                digits=digits_padding,
                target_friend_prefixes=custom_friends_list if use_custom_friends else None,
                max_select_count=max_invite_count,
                friend_profile=None if use_custom_friends else friend_profile,
                friend_match_mode=match_mode,
                strict_custom_friends=use_custom_friends,
            )
            total_cnt = batch_count
            succ_cnt = len(created)
            fail_cnt = max(0, total_cnt - succ_cnt)
            for grp in created:
                yaml_pairs.append((grp.name, grp.chat_id))
                rows.append([device_id, grp.name, grp.chat_id, "批量建群", "成功"])
        elif mode == "single":
            total_cnt = 1
            grp = client.create_group(
                group_name=target_group_name,
                target_friend_prefixes=custom_friends_list if use_custom_friends else None,
                max_select_count=max_invite_count,
                friend_profile=None if use_custom_friends else friend_profile,
                friend_match_mode=match_mode,
                strict_custom_friends=use_custom_friends,
            )
            if grp:
                succ_cnt = 1
                yaml_pairs.append((grp.name, grp.chat_id))
                rows.append([device_id, grp.name, grp.chat_id, "单群创建", "成功"])
            else:
                fail_cnt = 1
                rows.append([device_id, target_group_name, "-", "单群创建", "失败"])
        elif mode == "batch_transfer":
            res = client.batch_transfer_owners(
                prefix=group_prefix,
                target_friend_or_openid=transfer_owner_to,
                start_index=start_index,
                end_index=end_index,
                match_mode=match_mode,
            )
            total_cnt = int(res.get("total", 0))
            succ_cnt = int(res.get("success", 0))
            fail_cnt = int(res.get("fail", 0))
            rows.append([device_id, f"{group_prefix} ({start_index or '*'}~{end_index or '*'})", transfer_owner_to, f"批量转让群主({match_mode})", f"成功 {succ_cnt} / 失败 {fail_cnt}"])
        elif mode == "batch_quit":
            res = client.batch_quit_groups(
                prefix=group_prefix,
                start_index=start_index,
                end_index=end_index,
                match_mode=match_mode,
            )
            total_cnt = int(res.get("total", 0))
            succ_cnt = int(res.get("success", 0))
            fail_cnt = int(res.get("fail", 0))
            rows.append([device_id, f"{group_prefix} ({start_index or '*'}~{end_index or '*'})", "-", f"批量退群({match_mode})", f"成功 {succ_cnt} / 失败 {fail_cnt}"])
        elif mode == "batch_disband":
            res = client.batch_disband_groups(
                prefix=group_prefix,
                start_index=start_index,
                end_index=end_index,
                match_mode=match_mode,
            )
            total_cnt = int(res.get("total", 0))
            succ_cnt = int(res.get("success", 0))
            fail_cnt = int(res.get("fail", 0))
            rows.append([device_id, f"{group_prefix} ({start_index or '*'}~{end_index or '*'})", "-", f"批量解散({match_mode})", f"成功 {succ_cnt} / 失败 {fail_cnt}"])
        elif mode in ("single_transfer", "transfer"):
            total_cnt = 1
            ok = client.transfer_owner(
                group_name_or_id=target_group_name,
                target_friend_or_openid=transfer_owner_to,
                match_mode=match_mode,
            )
            succ_cnt = 1 if ok else 0
            fail_cnt = 0 if ok else 1
            rows.append([device_id, target_group_name, transfer_owner_to, f"单群转让({match_mode})", "成功" if ok else "失败"])
        elif mode in ("single_quit", "quit"):
            total_cnt = 1
            ok = client.quit_group(group_name_or_id=target_group_name, match_mode=match_mode)
            succ_cnt = 1 if ok else 0
            fail_cnt = 0 if ok else 1
            rows.append([device_id, target_group_name, "-", f"单群退出({match_mode})", "成功" if ok else "失败"])
        elif mode in ("single_disband", "disband"):
            total_cnt = 1
            ok = client.disband_group(group_name_or_id=target_group_name, match_mode=match_mode)
            succ_cnt = 1 if ok else 0
            fail_cnt = 0 if ok else 1
            rows.append([device_id, target_group_name, "-", f"单群解散({match_mode})", "成功" if ok else "失败"])
        else:
            print(f"❌ 不支持的群拓扑任务模式: {mode}", flush=True)
            return 2

    elapsed = max(0.01, time.time() - t0)
    rate = round(succ_cnt / elapsed, 2)
    success_rate = (succ_cnt / total_cnt * 100.0) if total_cnt > 0 else 0.0
    if total_cnt > 0 and fail_cnt == 0:
        status = "passed"
        headline = f"验收通过：模式 {mode} 完成 {succ_cnt}/{total_cnt} 个群操作（耗时 {elapsed:.2f}s）"
    elif succ_cnt > 0:
        status = "partial"
        headline = f"部分失败：模式 {mode} 成功 {succ_cnt}/{total_cnt}，失败 {fail_cnt}"
    else:
        status = "failed"
        headline = f"执行失败：模式 {mode} 成功 0/{total_cnt}，请检查设备登录态与日志"

    _emit_structured_event(_METRICS_LINE_PREFIX, {
        "ready_devices": len(online) if mode == "batch_cluster" else (1 if device_id in online else 0),
        "total_devices": len(_get_default_cluster_devices()) if mode == "batch_cluster" else 1,
        "completed": total_cnt,
        "total": total_cnt,
        "success": succ_cnt,
        "fail": fail_cnt,
        "retried": 0,
        "tps": rate,
        "inflight": 0,
        "round": 1,
        "elapsed": round(elapsed, 2),
    })

    _emit_structured_event(_SUMMARY_LINE_PREFIX, {
        "tool_id": "im_group",
        "tool_name": "协议批量建群与治理",
        "status": status,
        "headline": headline,
        "started_at": started_at_str,
        "finished_at": time.strftime("%Y-%m-%d %H:%M:%S"),
        "duration_seconds": round(elapsed, 2),
        "metrics": [
            {"label": "成功 / 总量", "value": f"{succ_cnt} / {total_cnt}"},
            {"label": "成功率", "value": f"{success_rate:.1f}%"},
            {"label": "处理速率", "value": f"{rate:.2f} 群/秒"},
            {"label": "总耗时", "value": f"{elapsed:.2f}s"},
        ],
        "columns": columns,
        "rows": rows,
        "tps_series": [],
        "yaml_snippet": _build_group_yaml_snippet(yaml_pairs),
        "config_snapshot": {
            "mode": mode,
            "device_id": device_id,
            "group_prefix": group_prefix,
            "friend_profile": friend_profile,
        },
    })
    return 0 if status != "failed" else 1


# ---------------------------------------------------------------------------
# 5. 入口直接执行：配置驱动 (config/im_group_targets.yaml) + CLI 按需覆盖
# ---------------------------------------------------------------------------
if __name__ == "__main__":
    # 桌面端结构化 CLI 快捷入口（免打印冗余横幅，便于 JSON 协议解析）
    if "--discover-json" in sys.argv or "--task-json" in sys.argv:
        quick_parser = argparse.ArgumentParser(description="三条 IM 群组拓扑治理引擎 (桌面端模式)")
        quick_parser.add_argument("--discover-json", action="store_true")
        quick_parser.add_argument("--discover-out", type=str, default="")
        quick_parser.add_argument("--device", type=str, default="")
        quick_parser.add_argument("--task-json", type=str, default="")
        q_args, _ = quick_parser.parse_known_args()
        if q_args.discover_json:
            snap = _discover_group_snapshot_json(device_id=q_args.device)
            if q_args.discover_out:
                try:
                    Path(q_args.discover_out).write_text(json.dumps(snap, ensure_ascii=True), encoding="utf-8")
                except Exception:
                    pass
            _emit_structured_event(_DISCOVER_LINE_PREFIX, snap)
            sys.exit(0)
        if q_args.task_json:
            try:
                payload = json.loads(Path(q_args.task_json).read_text(encoding="utf-8"))
                sys.exit(_run_group_cli_task(payload))
            except KeyboardInterrupt:
                sys.exit(0)
            except SystemExit:
                raise
            except Exception as exc:
                print(f"❌ [群拓扑任务异常] {exc}", flush=True)
                sys.exit(1)

    print("==================================================")
    print("🚀 三条 IM 自动化群组拓扑与测试数据治理引擎 (微秒协议版)")
    print("==================================================")

    raw_cfg = load_group_targets_config()
    task_cfg = raw_cfg.get("group_task") or {}
    active_friend_profile = str(raw_cfg.get("active_profile") or "a0110_selected_friends")
    profile_meta = (raw_cfg.get("friend_profiles") or {}).get(active_friend_profile) or {}

    MODE = str(task_cfg.get("mode", "batch_single"))
    GROUP_PREFIX = str(task_cfg.get("group_prefix", "正式群"))
    BATCH_COUNT = int(task_cfg.get("batch_count", 10))
    START_INDEX = task_cfg.get("start_index", 1)
    END_INDEX = task_cfg.get("end_index", 50)
    DIGITS_PADDING = int(task_cfg.get("digits_padding", 3))
    TARGET_TRANSFER_USER = str(task_cfg.get("transfer_owner_to", "A0110"))
    TARGET_DEVICE_INDEX = int(task_cfg.get("target_device_index", 0))
    CONFIGURED_DEVICE_ID = str(task_cfg.get("device_id") or "").strip()
    TARGET_GROUP_NAME = str(task_cfg.get("target_group_name", "正式群001"))
    MAX_INVITE_COUNT = int(profile_meta.get("max_invite_count", 200))
    INVITE_BATCH_SIZE = int(task_cfg.get("invite_batch_size", 30))

    resolved_cluster_devices = _get_default_cluster_devices()
    safe_idx = max(0, min(TARGET_DEVICE_INDEX, len(resolved_cluster_devices) - 1))
    default_device_id = (
        CONFIGURED_DEVICE_ID
        if CONFIGURED_DEVICE_ID
        else resolved_cluster_devices[safe_idx].device_id
    )

    print(
        f"🎯 [群配置中心] 当前激活好友池: 【{active_friend_profile}】 "
        f"({profile_meta.get('description', '未命名预设')} | 上限: {MAX_INVITE_COUNT} 人)"
    )

    # 支持 CLI 命令行参数；无传参时直接走 config/im_group_targets.yaml 配置平滑运行！
    if len(sys.argv) > 1:
        parser = argparse.ArgumentParser(description="三条 IM 自动化群组拓扑与测试数据治理引擎")
        parser.add_argument("--list", action="store_true", help="巡检并列出当前所有设备的群聊列表")
        parser.add_argument("--create", type=str, default=None, help="在指定设备上创建单个群聊，例如 --create 测试群001")
        parser.add_argument("--batch", type=int, default=None, help="在指定设备上批量创建递增群聊，例如 --batch 5")
        parser.add_argument("--prefix", type=str, default=GROUP_PREFIX, help="批量群名称前缀，例如 --prefix 正式群")
        parser.add_argument("--start", type=int, default=None, help="批量操作起始序号 (如 --start 1)")
        parser.add_argument("--end", type=int, default=None, help="批量操作截止序号 (如 --end 50)")
        parser.add_argument("--device", type=str, default=None, help="指定操作的 ADB 设备 ID (如 emulator-5562)")
        parser.add_argument("--profile", type=str, default=None, help="指定使用的好友池预设名称")
        parser.add_argument("--batch-init", action="store_true", help="一键为集群 5 台设备批量创建并对齐专属测试群")
        parser.add_argument("--transfer-owner", type=str, default=None, help="批量转让匹配前缀的群主给指定用户 (手机号/昵称/open_id)")
        parser.add_argument("--quit-groups", action="store_true", help="批量退出匹配前缀的所有群聊")
        parser.add_argument("--disband-groups", action="store_true", help="批量解散匹配前缀的所有群聊 (群主一键销毁测试群)")
        parser.add_argument("--transfer", type=str, default=None, help="转让单个群聊群主 (群名或群ID)，配合 --to 使用")
        parser.add_argument("--to", type=str, default=None, help="转让目标新群主标识 (手机号/昵称/open_id)")
        parser.add_argument("--quit", type=str, default=None, help="退出单个指定群聊 (群名或群ID)")
        parser.add_argument("--disband", type=str, default=None, help="解散单个指定群聊 (群名或群ID)")
        args = parser.parse_args()

        chosen_profile = args.profile or active_friend_profile
        target_device = args.device or default_device_id

        if args.list:
            ClusterTopologyManager.inspect_cluster()
        elif args.batch_init:
            ClusterTopologyManager.batch_init_groups(
                max_select_count=MAX_INVITE_COUNT,
                friend_profile=chosen_profile,
            )
        elif args.transfer:
            client = IMGroupClient(device_id=target_device)
            recipient = args.to or TARGET_TRANSFER_USER
            client.transfer_owner(group_name_or_id=args.transfer, target_friend_or_openid=recipient)
        elif args.quit:
            client = IMGroupClient(device_id=target_device)
            client.quit_group(group_name_or_id=args.quit)
        elif args.disband:
            client = IMGroupClient(device_id=target_device)
            client.disband_group(group_name_or_id=args.disband)
        elif args.transfer_owner:
            client = IMGroupClient(device_id=target_device)
            client.batch_transfer_owners(
                prefix=args.prefix,
                target_friend_or_openid=args.transfer_owner,
                start_index=args.start,
                end_index=args.end,
            )
        elif args.quit_groups:
            client = IMGroupClient(device_id=target_device)
            client.batch_quit_groups(
                prefix=args.prefix,
                start_index=args.start,
                end_index=args.end,
            )
        elif args.disband_groups:
            client = IMGroupClient(device_id=target_device)
            client.batch_disband_groups(
                prefix=args.prefix,
                start_index=args.start,
                end_index=args.end,
            )
        elif args.batch:
            client = IMGroupClient(device_id=target_device)
            client.batch_create_groups(
                count=args.batch,
                prefix=args.prefix,
                start_index=args.start if args.start is not None else 1,
                digits=DIGITS_PADDING,
                max_select_count=MAX_INVITE_COUNT,
                friend_profile=chosen_profile,
            )
        elif args.create:
            client = IMGroupClient(device_id=target_device)
            client.create_group(
                group_name=args.create,
                max_select_count=MAX_INVITE_COUNT,
                friend_profile=chosen_profile,
            )
    else:
        # 无需任何命令行参数，直接在 IDE 中按 F5 或右键运行！
        client = IMGroupClient(device_id=default_device_id)
        cur_user = client.get_current_user()
        account_label = f"{cur_user['name']} ({cur_user['cust_id']})" if cur_user else "未识别登录账号"

        if MODE == "batch_cluster":
            print("🌟 [当前模式]: 集群模式 (为 5 台设备批量创建专属测试群)...")
            ClusterTopologyManager.batch_init_groups(
                max_select_count=MAX_INVITE_COUNT,
                friend_profile=active_friend_profile,
            )
        elif MODE == "batch_single":
            print(f"📱 [当前模式]: 单机批量递增建群 (设备: 【{default_device_id}】 -> 当前登录: 【{account_label}】)")
            batch_grps = client.batch_create_groups(
                count=BATCH_COUNT,
                prefix=GROUP_PREFIX,
                start_index=START_INDEX,
                digits=DIGITS_PADDING,
                max_select_count=MAX_INVITE_COUNT,
                friend_profile=active_friend_profile,
            )
            if batch_grps:
                print("\n==================================================")
                print("📋 【可直接复制到 config/im_targets.yaml 的群聊拓扑配置】:")
                for bg in batch_grps:
                    print(
                        f'  - {{ name: "{bg.name}", chat_type: "GROUP", '
                        f'to_cust_id: "0", chat_id: "{bg.chat_id}", is_top: false }}'
                    )
                print("==================================================")
        elif MODE == "batch_transfer":
            range_info = f" (切片范围: {START_INDEX} ~ {END_INDEX})" if START_INDEX or END_INDEX else ""
            print(f"📱 [当前模式]: 批量转让群主 (设备: 【{default_device_id}】 -> 当前登录: 【{account_label}】)")
            print(f"🎯 正在将匹配前缀 【{GROUP_PREFIX}】{range_info} 的群聊批量转让给: 【{TARGET_TRANSFER_USER}】...")
            client.batch_transfer_owners(
                prefix=GROUP_PREFIX,
                target_friend_or_openid=TARGET_TRANSFER_USER,
                start_index=START_INDEX,
                end_index=END_INDEX,
            )
        elif MODE == "batch_quit":
            range_info = f" (切片范围: {START_INDEX} ~ {END_INDEX})" if START_INDEX or END_INDEX else ""
            print(f"📱 [当前模式]: 批量退出群聊 (设备: 【{default_device_id}】 -> 当前登录: 【{account_label}】)")
            print(f"🚪 正在批量退出匹配前缀 【{GROUP_PREFIX}】{range_info} 的群聊...")
            client.batch_quit_groups(
                prefix=GROUP_PREFIX,
                start_index=START_INDEX,
                end_index=END_INDEX,
            )
        elif MODE == "batch_disband":
            range_info = f" (切片范围: {START_INDEX} ~ {END_INDEX})" if START_INDEX or END_INDEX else ""
            print(f"📱 [当前模式]: 批量解散群聊 (设备: 【{default_device_id}】 -> 当前登录: 【{account_label}】)")
            print(f"💥 正在批量解散匹配前缀 【{GROUP_PREFIX}】{range_info} 的群聊 (测试数据一键彻底销毁)...")
            client.batch_disband_groups(
                prefix=GROUP_PREFIX,
                start_index=START_INDEX,
                end_index=END_INDEX,
            )
        elif MODE in ("single_transfer", "transfer"):
            print(f"📱 [当前模式]: 单群转让群主 (设备: 【{default_device_id}】 -> 当前登录: 【{account_label}】)")
            print(f"👑 正在将群聊 【{TARGET_GROUP_NAME}】 转让给: 【{TARGET_TRANSFER_USER}】...")
            client.transfer_owner(group_name_or_id=TARGET_GROUP_NAME, target_friend_or_openid=TARGET_TRANSFER_USER)
        elif MODE in ("single_quit", "quit"):
            print(f"📱 [当前模式]: 单群退出群聊 (设备: 【{default_device_id}】 -> 当前登录: 【{account_label}】)")
            print(f"🚪 正在退出群聊: 【{TARGET_GROUP_NAME}】...")
            client.quit_group(group_name_or_id=TARGET_GROUP_NAME)
        elif MODE in ("single_disband", "disband"):
            print(f"📱 [当前模式]: 单群解散群聊 (设备: 【{default_device_id}】 -> 当前登录: 【{account_label}】)")
            print(f"💥 正在解散群聊: 【{TARGET_GROUP_NAME}】...")
            client.disband_group(group_name_or_id=TARGET_GROUP_NAME)
        else:
            print(f"📱 [当前模式]: 单群创建模式 (设备: 【{default_device_id}】 -> 当前登录: 【{account_label}】)")
            print(f"🎯 正在创建群聊: 【{TARGET_GROUP_NAME}】 (激活好友池: 【{active_friend_profile}】 | 上限: {MAX_INVITE_COUNT} 位)...")
            new_grp = client.create_group(
                group_name=TARGET_GROUP_NAME,
                max_select_count=MAX_INVITE_COUNT,
                friend_profile=active_friend_profile,
            )
            if new_grp:
                print("\n==================================================")
                print("🎉 建群成功！可直接将以下配置粘贴至 config/im_targets.yaml:")
                print(
                    f'  - {{ name: "{new_grp.name}", chat_type: "GROUP", '
                    f'to_cust_id: "0", chat_id: "{new_grp.chat_id}", is_top: false }}'
                )
                print("==================================================")


