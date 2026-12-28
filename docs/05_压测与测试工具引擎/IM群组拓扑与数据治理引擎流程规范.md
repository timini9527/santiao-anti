# 👥 三条 IM 群组拓扑与测试数据治理引擎架构与全流程规范 (im_group_client.py)

> **定位**：本文档详细记录三条 IM 自动化测试体系中，群组拓扑与测试数据全生命周期治理引擎 [`tools/im_group_client.py`](file:///d:/projects/santiao-anti/tools/im_group_client.py) 的架构设计、Frida ViewModel 协议桥接机制、四大核心治理流程以及实战配置规范。该引擎彻底告别脆弱耗时的 UI 自动化，在 0.1 秒内完成底层极速建群、批量退群、群主转让与一键解散。

---

## 🏛️ 一、整体系统架构

系统由**「元数据检索层」**、**「业务控制层」**与**「运行时协议桥接层」**组成：

```mermaid
flowchart TD
    subgraph MetaLayer["1. 端侧沙箱与元数据感知层"]
        SQLITE["本地 SQLite 沙箱<br/>(IM_Data/*/meta)"]
        F_TABLE["friend 表<br/>(好友 open_id / 昵称)"]
        G_TABLE["group_table 表<br/>(所有已加入群元数据)"]
        C_TABLE["conversation 表<br/>(主页活跃会话)"]
    end

    subgraph ControlLayer["2. 群组治理业务控制中心 (IMGroupClient)"]
        MATCHER["好友智能匹配引擎<br/>(TARGET_FRIEND_PREFIXES)"]
        SLICER["自然数排序与切片引擎<br/>(START_INDEX ~ END_INDEX)"]
        ORCH["ClusterTopologyManager<br/>(集群拓扑巡检与矩阵构建)"]
    end

    subgraph BridgeLayer["3. 运行时协议桥接层 (GroupRuntimeBridge)"]
        FRIDA["Frida Hook 注入通道<br/>(Java.perform / RPC Exports)"]
        G_VM["GroupManagementViewModel<br/>(底层群组协议交互入口)"]
        F_VM["FriendViewModel<br/>(好友状态协议)"]
    end

    subgraph ServerLayer["4. 服务端业务网关"]
        GATEWAY["IM 业务接入网关"]
    end

    SQLITE --> F_TABLE & G_TABLE & C_TABLE
    F_TABLE -->|提取目标好友| MATCHER
    G_TABLE & C_TABLE -->|联合发现候选群| SLICER
    MATCHER & SLICER --> ORCH
    ORCH --> FRIDA
    FRIDA --> G_VM & F_VM
    G_VM -->|微秒级 RPC 请求| GATEWAY
```

---

## 🔄 二、四大核心治理场景执行全流程

### 1. 场景一：批量/单群极速创建与好友自动装载 (create_group)
彻底废弃 UI 界面逐个搜索、滑动、勾选好友的低效方式，由底层协议一次性打包创建：

```mermaid
sequenceDiagram
    autonumber
    participant Client as IMGroupClient
    participant DB as 本地 SQLite (friend 表)
    participant Bridge as GroupRuntimeBridge
    participant VM as GroupManagementViewModel
    participant Gateway as 服务端网关

    Client->>DB: 1. SELECT open_id, nick_name, remark FROM friend
    DB-->>Client: 返回设备全部好友列表
    Client->>Client: 2. 匹配白名单 (A0110, 测试05, 测试等)
    Client->>Client: 3. 提取当前登录账号作为创建者 (orgin=1)
    Client->>Bridge: 4. create_group_fast(group_name, friend_open_ids)
    Bridge->>VM: 5. 构造好友实体列表并调用 createGroup()
    VM->>Gateway: 6. 协议请求直发
    Gateway-->>VM: 7. 服务端生成群聊并回执 ChatID
    Bridge-->>Client: 8. 返回真实群聊元数据 (GroupMetadata)
```

---

### 2. 场景二：批量/单群成员优雅退出 (quit_group)
测试结束后，清理参测模拟器的冗余群聊，避免收到后续广播消息产生干扰：

```mermaid
sequenceDiagram
    autonumber
    participant Client as IMGroupClient
    participant DB as SQLite (group_table + conversation)
    participant Bridge as GroupRuntimeBridge
    participant VM as GroupManagementViewModel
    participant Gateway as 服务端网关

    Client->>DB: 1. 双表联合查询匹配目标群 (如 "1群"~"50群" 或 "离线群001~050")
    DB-->>Client: 返回所有命中的群 ID 与名称
    Client->>Client: 2. 按自然数排序并截取指定范围 (START_INDEX ~ END_INDEX)
    loop 遍历目标群聊
        Client->>Bridge: 3. quit_group_fast(chat_id)
        Bridge->>VM: 4. 调用 quitGroup(groupId)
        VM->>Gateway: 5. 提交退出群聊协议
        Gateway-->>Client: 6. 确认退出成功，刷新本地状态
    end
```

---

### 3. 场景三：群主身份转移 (transfer_owner)
支持通过**昵称**（如 `测试051`）、**手机号**或 **OpenId**，一键将当前群的群主移交给目标设备或管理账号：

```mermaid
sequenceDiagram
    autonumber
    participant Client as IMGroupClient
    participant DB as 本地 SQLite (friend 表)
    participant Bridge as GroupRuntimeBridge
    participant VM as GroupManagementViewModel

    Client->>DB: 1. 反查目标接收者: 如昵称 "测试051" 的 open_id
    DB-->>Client: 命中并返回目标 open_id (64位哈希)
    Client->>Bridge: 2. transfer_owner_fast(chat_id, target_open_id)
    Bridge->>VM: 3. 调用 transferGroupOwner(groupId, openId)
    VM-->>Client: 4. 服务端确认群主变更成功
```

---

### 4. 场景四：群聊彻底销毁与一键解散 (disband_group)
压测结束后，群主可一键批量解散测试群，彻底清理服务端与所有参测设备上的会话垃圾：

```mermaid
sequenceDiagram
    autonumber
    participant Client as IMGroupClient
    participant Bridge as GroupRuntimeBridge
    participant VM as GroupManagementViewModel
    participant Gateway as 服务端网关

    Client->>Bridge: 1. disband_group_fast(chat_id)
    Bridge->>VM: 2. 调用 disbandGroup(groupId)
    VM->>Gateway: 3. 服务端下发全员踢出与群解散广播
    Gateway-->>Client: 4. 群聊彻底销毁
```

---

## 🔍 三、核心技术与自适应机制

### 1. 双表联合候选群发现机制 (Dual-Table Group Discovery)
* **背景**：新创建或刚加入的群聊，在未产生任何聊天记录时，本地 SQLite 的 `conversation`（会话表）**没有任何记录**，仅存在于 `group_table` 中。
* **解法**：`_get_all_candidate_groups()` 采用双表联合扫描：
  ```sql
  SELECT group_id, group_name FROM group_table WHERE group_type = 2;
  SELECT conv_id, conv_name FROM conversation WHERE conv_type = 2;
  ```
  通过 `chat_id` 自动去重合并，确保即便零聊天的群也能被 100% 精准检索。

### 2. 双向名称正则与自然数切片引擎
* **命名兼容性**：
  - **前缀型**：如 `离线群001` ~ `离线群050`、`测试群001` ~ `测试群005`；
  - **后缀型**：如 `1群`、`2群` ... `50群`。
* **自然数切片**：通过 `START_INDEX` 与 `END_INDEX` 支持精准局部操作。例如设置 `START_INDEX=21, END_INDEX=30`，引擎仅对 `21群 ~ 30群` 执行退群或解散，不波及其它会话。

### 3. 好友昵称变更自适应
内置好友白名单机制：
```python
TARGET_FRIEND_PREFIXES = ["A0110", "测试05", "测试", "1920000005", "192000001"]
```
即便压测模拟器账号昵称在 `测试050` ~ `测试054` 与原手机号之间频繁变更，引擎均能动态自适应识别并拉取入群。

---

## 📋 四、实战配置与运行指南

### 1. IDE 极简一键运行模式（直接修改脚本底部常量）

在 [`tools/im_group_client.py`](file:///d:/projects/santiao-anti/tools/im_group_client.py#L1399-L1417) 中直接指定模式：

```python
# 🎯 运行模式切换 (直接按 F5 启动)：
MODE = "batch_quit"         # 可选: batch_single / batch_cluster / batch_quit / batch_disband / single_transfer

# 批量参数：
GROUP_PREFIX = "群"          # 填 "群" 匹配 1群~50群；填 "离线群" 匹配 离线群001~050
START_INDEX = 1             # 起始序号 (例如 1)
END_INDEX = 50              # 截止序号 (例如 50)

# 操作设备指定 (单机模式)：
TARGET_DEVICE_INDEX = 0     # 0: 设备1(测试050) | 1: 设备2(测试051) | 2: 设备3(测试052)...

# 转让群主目标 (支持填昵称或手机号)：
TARGET_TRANSFER_USER = "测试051"
```

### 2. 命令行 CLI 驱动模式

支持在 CI/CD 或终端流水线中通过参数调用：

```bash
# 查看 5 台设备群聊拓扑巡检看板
python tools/im_group_client.py --list

# 为 5 台设备批量初始化专属测试群 (测试群001~005)
python tools/im_group_client.py --batch-init

# 指定设备 1 退出 1群 ~ 10群
python tools/im_group_client.py --quit "1群" --device emulator-5562

# 将群聊转让给指定好友
python tools/im_group_client.py --transfer "测试群001" --to "测试051"

# 批量解散匹配前缀的旧群 (例如解散 正式群 序号 1~50)
python tools/im_group_client.py --disband-groups --prefix 正式群 --start 1 --end 50 --device emulator-5562

# 在指定设备上批量新建递增群聊 (例如新建 正式群001 ~ 正式群020)
python tools/im_group_client.py --batch 20 --prefix 正式群 --start 1 --device emulator-5562
```

---

## 🛠️ 五、常见问题排查与群聊重建标准流程 (SOP)

在测试账号切换、整批重建压测群聊（如重置 `正式群001 ~ 正式群020`）时，需关注以下两类典型底层问题并执行标准化闭环流程。

### 1. 高频批量建群的「改名竞态」排查与修复
* **问题现象**：通过 `--batch` 连续极速建群时，`create_group()` 会调用 `get_latest_group_no()` 读取 `group_table` 中 `created_time DESC LIMIT 1` 获取最新 `group_id` 并触发 `rename_group()`。在短时间连续建群场景下，若相邻两次落库与服务端回包出现并发交错，可能导致个别相邻群聊（如 `002` 与 `003`）出现群名同步错位或重名。
* **解决方法**：
  1. 批量建群完成后，立即执行本地 SQLite `conversation` 与 `group_table` 联合核验，检查目标前缀的活跃群数量、群名唯一性与连续性。
  2. 若发现任意群聊名称错位或重名，直接提取其 `group_id` 与 `conv_id`，调用 `IMGroupClient.rename_group(group_id=..., new_name=..., conv_id=...)` 定向纠偏。

### 2. 群聊解散后 `conversation` 表残留 `state=2` 记录
* **问题现象**：使用 `--disband-groups` 解散旧群后，该群会从 `group_table` 中清除，但在 `conversation` 表中不会物理删除，而是保留为 `state=2`（活跃群聊为 `state=1`）。若人工查询 SQLite 或下游工具未过滤 `state=1`，会把已解散的旧群与新建群混为一谈。
* **解决方法**：核验现网活跃群聊时，需同时校验 `group_table` 存在性或在查询 `conversation` 时显式限定 `state=1`。

### 3. 旧群清理 → 批量重建 → 校验修复 → 配置同步标准 SOP

```mermaid
flowchart TD
    S1["1. 批量解散旧群<br/>(--disband-groups --prefix 正式群 --start 1 --end 50)"] --> S2["2. SQLite 核验清理结果<br/>(确认 group_table 为空且旧会话 state=2)"]
    S2 --> S3["3. 对齐好友白名单并批量新建目标群<br/>(核对 TARGET_FRIEND_PREFIXES 后执行 --batch 20)"]
    S3 --> S4["4. 核验新建活跃群 (state=1) 数量与名称连续性<br/>(发现重名/错名即刻调用 rename_group 修复)"]
    S4 --> S5["5. 更新 config/im_targets.yaml 静态兜底映射<br/>(同步最新 20 个 chat_id 与 pattern_prefix)"]
    S5 --> S6["6. 调用 SessionTargetManager.load_cluster_targets()<br/>(确认账号身份与活跃群列表 100% 一致)"]
```

#### 关键核验命令参考
```bash
# 1) 定位设备当前最新活跃账号库路径
adb -s emulator-5562 shell "ls -dt /data/data/com.santiaotalk.im/databases/IM_Data/*/meta-wal /data/data/com.santiaotalk.im/databases/IM_Data/*/meta 2>/dev/null"

# 2) 查询当前账号活跃群聊 (务必过滤 state=1，排除已解散残留记录)
adb -s emulator-5562 shell "sqlite3 <meta_db_path> \"SELECT conv_id, conv_name, status, state FROM conversation WHERE conv_type=2 AND state=1 AND conv_name LIKE '正式群%' ORDER BY conv_name;\""
```

* 核验通过后，将最新生成的 `conv_id`（即 `chat_id`）同步至 [`config/im_targets.yaml`](file:///d:/projects/santiao-anti/config/im_targets.yaml) 的 `static_targets` 段落，并通过 `SessionTargetManager.load_cluster_targets()` 完成最终动态自发现联调确认。

---

## 🖥️ 六、桌面端集成、ID 体系边界与免 Root / Frida 17 适配

1. **两类群 ID 边界规范（重要避坑）**：
   - `STGroup` 群管理接口（改名 `updateGroup`、转让 `transferOwner`、退群 `quitGroup`、解散 `disbandGroup`、拉人 `addGroupMembers`）使用 `group_table.group_id`（**32 位 Base64URL DES-CBC 密文 OpenGroupId**，例如 `LQtvE_uzteJymctCD293FhG35KzZUJd9`）；
   - `WebSocketManager.sendTextMessage` 发消息接口使用 `conversation.conv_id`（**19 位数字 Snowflake `chat_id`**，例如 `1594488310074490880`）；
   - 两者在客户端内通过 `com.network.lib.mobile.LocalIdentityConverter`（`DES/CBC/PKCS5Padding`，`key=iv=b"klohjmz_"`）双向互转，跨工具联动时切勿混用。
2. **桌面端工作台接入**：`tools/im_group_client.py` 已接入桌面端【接口与压测工作台 → 群组与造数 → 协议批量建群】，支持 `--discover-json`（在线设备与好友池探测）与 `--task-json <tmp_json>`（内存传参执行，不改写 [`config/im_group_targets.yaml`](file:///d:/projects/santiao-anti/config/im_group_targets.yaml)），任务结束后输出 `__IM_SUMMARY__` 战报与 `yaml_snippet` 供一键复制。
3. **Frida 16/17 自动版本切换与免 Root Gadget 回退**：`GroupRuntimeBridge._ensure_frida_server_running()` 已统一复用 `AppRuntimeBridge.ensure_device_frida_server()`——Root 模拟器/真机自动按本机 Frida 版本同步 `frida-server`；未 Root 真机自动清理残留占位进程并直连内嵌 Frida Gadget（`27042`），断开时自动释放 ADB 端口转发。
4. **免 Root 本地库好友池**：当设备端直连 SQLite 不可用时，`_query_sqlite()` 自动回退只读查询 `local_databases/<UDID>/` 导出库，并内置 `local_db_all_friends` 全量好友池选项，方便新号零配置批量拉人建群。
