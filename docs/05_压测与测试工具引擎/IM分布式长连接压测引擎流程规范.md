# 🚀 三条 IM 分布式并发压测引擎架构与全流程规范 (im_client.py)

> **定位**：本文档详细阐述三条 IM 自动化测试体系中，高并发消息压测引擎 [`tools/im_client.py`](file:///d:/projects/santiao-anti/tools/im_client.py) 的系统架构、设计理念、多模拟器集群协同机制及端到端执行全流程。该引擎彻底抛弃了脆弱缓慢的 UI 操作，采用 Frida 微秒级 RPC 直通真机底层 Netty 长连接协议栈，支撑百万级消息的高保真、保序并发投递。

---

## 🏛️ 一、整体系统架构

整个压测引擎采用 **「配置数据驱动 (DDT) + 分布式集群调度 + 运行时协议直通」** 的三层工业化架构：

```mermaid
flowchart TD
    subgraph Layer1["1. 配置与数据驱动层 (DDT)"]
        CFG["config/im_targets.yaml (会话策略/场景矩阵/静态兜底)"]
        CSV["data/chat/chat_messages.csv (一次加载入 _CORPUS_CACHE 内存缓存)"]
    end

    subgraph Layer2["2. 会话管理与集群调度中心"]
        STM["SessionTargetManager (run-as/Root实时查库 + group_table DES-CBC还原 + 自然数排序)"]
        CLUSTER["IMClientCluster (单机/多机集群协同编排器 + 桌面端三栏工作台接入)"]
    end

    subgraph Layer3["3. 单机并发控制核心 (IMClient)"]
        QUEUE["Asyncio 并发任务池与两阶段调度 (首条建会话 + 极速免落库)"]
        BP["Elastic Backpressure Controller (自适应高低水位在途流控)"]
        FIFO["Session Sequencer Barrier (在途排空保序屏障)"]
    end

    subgraph Layer4["4. 运行时协议桥接层 (AppRuntimeBridge)"]
        DAEMON["Root 自动切换 frida-server / 非 Root 自动清占位直连 Gadget (16/17自适应)"]
        RPC["Frida JS RPC Bridge (16条分片 Java.perform + 全链路免落库 Hook)"]
    end

    subgraph Layer5["5. 真机端协议栈与服务端"]
        NETTY["WebSocketManager / SocketClient (Channel 256 -> Netty 直发)"]
        WCDB["本地 WCDB / Conversation 库 (仅首条落库展示会话，其余旁路)"]
        SERVER["服务端 Netty 长连接网关"]
    end

    CFG --> STM
    CSV --> QUEUE
    STM -->|分片切块| CLUSTER
    CLUSTER -->|分发设备实例| QUEUE
    QUEUE --> BP --> FIFO --> RPC
    DAEMON -.->|守护运行| RPC
    RPC -->|Java 反射调用 sendTextMessage| NETTY
    NETTY -->|TCP Socket / Protobuf| SERVER
    NETTY -->|首条写入 / 后续免落库跳过| WCDB
```

---

## 🔄 二、端到端执行全流程时序

压测从启动到聚合输出战报，涵盖五个严密生命周期阶段：

```mermaid
sequenceDiagram
    autonumber
    participant Main as 执行入口 (main)
    participant STM as SessionTargetManager
    participant Cluster as IMClientCluster
    participant Client as IMClient (各设备)
    participant Bridge as AppRuntimeBridge
    participant Netty as 真机 Netty 协议栈

    Note over Main,STM: 【阶段一：会话策略加载与分片】
    Main->>STM: load_cluster_targets()
    STM->>STM: 解析 active_profile 与内存 profile_overrides
    alt 动态发现 (auto / local_db)
        STM->>STM: Root直连或 run-as 实时读库 (conversation + group_table DES-CBC 还原 19位 chat_id)
    else 静态配置 (static)
        STM->>STM: 从 YAML 读取静态目标池并自然数排序
    end
    STM-->>Main: 返回在线设备实例与真实目标会话列表

    Note over Main,Bridge: 【阶段二：集群初始化与双通道挂载】
    Main->>Cluster: start()
    loop 每台已连接设备
        Cluster->>Client: start()
        Client->>Bridge: connect()
        Bridge->>Bridge: ensure_device_frida_server (Root自动同步版本 / 非Root清占位直连Gadget)
        Bridge->>Bridge: pidof 探测或拉起 App 主进程
        Bridge->>Bridge: 按 Frida 16/17 自适应组装脚本并获取 RPC Exports
    end

    Note over Main,Netty: 【阶段三：离线消息积压排空 (可选)】
    opt drain_offline=True
        Main->>Cluster: drain_all_offline_sync()
        Cluster->>Netty: 轮询并等待在途历史消息同步完成
    end

    Note over Main,Netty: 【阶段四：多机集群协同矩阵压测 (两阶段发送 + 自愈循环)】
    Main->>Cluster: send_matrix(count_per_target, batch_size, skip_local_db=True, persist_first_message=(round_idx == 1))
    par 5 台模拟器并行执行
        Note over Client,Bridge: Phase 1：第 1 轮每会话第 1 条消息正常落库并等待 ACK，确保 UI 展示对应会话
        Client->>Bridge: set_skip_db_write(False)
        Client->>Bridge: send_batch_text(各会话第 1 条)
        Bridge->>Netty: sendTextMessage(..., prepareNotified=false)
        Client->>Bridge: 等待 ACK 排空 (low_watermark=0)
        Note over Client,Bridge: Phase 2：开启全链路免落库 Hook，剩余消息分片极速泄洪
        Client->>Bridge: set_skip_db_write(True)
        loop 目标会话剩余消息 (Batch=200 -> JS 内部按 16 条分片进出 Java.perform)
            Client->>Client: 弹性背压检测 (在途数 >= trigger_limit 则每 60ms 轮询等待)
            Client->>Bridge: send_batch_text(批次文本)
            Bridge->>Netty: sendTextMessage(..., prepareNotified=true)
            Netty-->>Bridge: 快速入队并返回 pendingMessages 在途数
            Bridge-->>Client: 返回 rejected / unknown / inflight
            alt 发生同步拒收且长连接断开
                Client->>Bridge: wait_for_channel_ready() 等待重连鉴权恢复 (最长 30s)
            else 发生进程崩溃 / 脚本销毁 (script has been destroyed)
                Client->>Bridge: reconnect() 等待/唤醒 App 重建会话并恢复 Hook
            end
            Client->>Client: AIMD 动态微延时控制 (20ms ~ 300ms)
        end
    end

    Note over Main,Cluster: 【阶段五：战报聚合与安全释放】
    Cluster-->>Main: 汇总 5 台设备 TPS、成功量、耗时
    Main->>Cluster: stop() (注销 RPC，释放资源)
```

---

## ⚙️ 三、核心关键机制深度剖析

### 1. 弹性自适应背压流控 (Elastic Backpressure Controller)
* **痛点**：端侧 `SocketClient.sendQueue` 容量为 256。若在途堆积过多，将触发发送拒收、30s 协议超时以及（未跳过落库时的）WCDB 锁争用。
* **机制**：
  - **动态监控**：通过 `get_inflight()`（或在同一发送帧末尾附带读取 `_readPendingCountInPerform()`）实时获取 `SocketClient.pendingMessages` 的在途待 ACK 消息数（`SocketClient.onMessageSendStatusReceived` 在触发上层回调前已同步完成清理，免落库时计数依然精准）；`wait_for_ack_window()` 轮询间隔为 `60ms`，避免高频进出 JNI 诱发 ART GC 碰撞。
  - **双水位线与 AIMD 控制**：
    - `low_watermark`（集群默认 `150`）/ `high_watermark`（集群默认 `300`）：在途达到阈值（开启 `enforce_fifo_order=True` 时以 `low_watermark` 为准）即主动挂起并调用 `wait_for_ack_window()` 排空，顺畅时加性回落延时、发生拒收时乘性退避。

### 2. 全链路免落库极速模式 (`skip_local_db`) 与两阶段建会话 (`persist_first_message`)
* **根因与架构优化**：仅 Hook `MessageDao.insert` / `ShardedMessageDao.insert` 时，每条 `WebSocketManager.sendTextMessage(..., false, false)` 仍会因参数 `prepareNotified=false` 阻塞进入 `BuildersKt.runBlocking`，同步执行 `MessageStorage.saveOrUpdateMessage` 查表、`ConversationUpdater.updateConversationForSend` 双 `Mutex` 写会话库、敏感词评估、气泡装扮反射、ACK 回流空查与重试退避及 `NetworkLogger` 写盘，导致单机卡在 25~33 msg/s。
* **全链路旁路方案**（`skip_local_db=True`）：
  1. 发送调用将第 11 参 `prepareNotified` 置为 `_skipSendDbWrite`（`true`），直接跳过 `runBlocking` 准备链，并以 Hook `MessageSenderHelper.notifyMessagePrepareSend` 作为兜底。
  2. 补齐 `MessageDao.update` / `ShardedMessageDao.update` / `MessageDao.syncFtsAsync` 旁路，以及 `STIMImpl$login$6.onMessageSendStatus`、`STIMImpl.updateMessageStatusWithRetry`、`MessageStorage.updateMessageStatus` 的 ACK 重试旁路。
     - **Frida `java.js` 返回值 `$dispose()` 避坑铁律**：`java.js` 在每次 Hook `.implementation` 结束的 `finally` 块会自动对返回的 Java 对象包装器执行 `$dispose()` 释放句柄。因此这 3 个返回 `java.lang.Object` 的 Hook **严禁复用跨帧缓存的全局变量（即使使用 `Java.retain` 也会在第 1 次回调后被 `$dispose()` 销毁，导致第 2 条起报 `expected return value compatible with java.lang.Object`）**，必须在回调返回时通过缓存的类包装器现场读取 `unitCls.INSTANCE.value` / `booleanCls.TRUE.value`；仅不作为 Hook 返回值的跨帧实例（如 `WebSocketMgr`、`SocketClientPendingField`）使用 `Java.retain(...)` 持久缓存。
  3. 旁路 `UserDressUpProvider.inject`（直接返回原 `msg`）与 `STIMImpl$login$4.onCheckSensitiveRemind`（**注意：必须原样返回 `content` 或 `null`，切勿返回 `''`，否则 `TextMessageSender.send` 会将消息正文置空导致接收端渲染为 `[消息]`**），并临时调用 `NetworkLogger.setLogEnabled(false)` 静默调试日志（压测结束恢复原状）。
* **两阶段首条展示机制**（`persist_first_message=True`）：
  - 免落库开启时默认分两段：先以 `set_skip_db_write(False)` 正常发送并等待每个会话第 1 条消息落库及 ACK 完成，使发送端模拟器聊天列表出现对应会话并展示第 1 条消息；随后切换 `set_skip_db_write(True)`，剩余消息全速免落库发送。
  - 在开启循环模式时，自动按 `persist_first_message=(round_idx == 1)` 控制，仅首轮落库建会话，第 2 轮起全程免落库。

### 3. 单会话保序屏障与语料加载分发规范
* **保序屏障与正文解耦**：
  - `enforce_fifo_order=True` 控制发送队列在途超过 `low_watermark` 时的网络排空防超车门禁；
  - `include_seq_prefix=False`（默认关闭）将网络保序门禁与正文前缀解耦，默认不再强行前置 `[#SEQ0001]`，需要聊天窗视觉核对顺序时再显式开启。
* **消息文件一次加载与顺序发送**：
  - [`get_chat_message_corpus`](file:///d:/projects/santiao-anti/tools/im_client.py#L113-L160) 使用进程级字典缓存 `_CORPUS_CACHE[(file_name, include_case_id, deduplicate)]`，支持 `.csv` / `.xlsx` / `.txt` / `.yaml`，**整个进程运行期只读盘一次**，过滤空值与 `\x00` 字节；默认 `include_case_id=True` 保留 `case_id:原文` 格式。
  - 默认 `shard_corpus=False`、`shard_targets_corpus=False`，所有设备与会话严格从消息表第 1 行起按表顺序逐条发送（如发 10 条即发送前 10 条）；需全量打散覆盖时可显式开启分片偏移。

### 4. 多模拟器自然数均分分片算法 (Natural Cluster Sharding)
* **机制**：
  - 针对 `1群` ~ `50群` 或 `离线群001` ~ `050`，系统内置自然数正则解析引擎 `re.findall(r'\d+', name)`。
  - 彻底规避字典序排序陷阱（防止排成 `1群, 10群, 11群, 2群...`）。
  - 将 50 个群按序号整齐切块：
    - **设备 1 (`emulator-5562`)**：分得第 `1群 ~ 10群`
    - **设备 2 (`emulator-5564`)**：分得第 `11群 ~ 20群`
    - **设备 3 (`emulator-5566`)**：分得第 `21群 ~ 30群`
    - **设备 4 (`emulator-5568`)**：分得第 `31群 ~ 40群`
    - **设备 5 (`emulator-5572`)**：分得第 `41群 ~ 50群`

### 5. 通宵循环压测与双层自愈机制 (Disconnect & Crash Recovery)
* **通宵循环控制**：入口支持 `LOOP_SEND` 与 `LOOP_INTERVAL_SECONDS` 开关，通过 `_run_with_loop` 统一驱动集群与单机轮次；当单轮异常且处于循环模式时，释放旧连接并休眠后自动重建会话继续下一轮。
* **断线重连闸门 (`wait_for_channel_ready`)**：当 `deliver_batch` 遇到同步拒收且探测 `WebSocketManager.isConnected() && isAuthenticated()` 为 `False` 时，暂停发送并每 `0.5s` 轮询等待 App 长连接重连鉴权完成（最长 `30s`），避免在重连窗口内耗尽重试次数导致后续大批次误判失败。
* **进程崩溃重启自愈 (`AppRuntimeBridge.reconnect`)**：
  - `sendBatchTextMessage` 在 JS 侧按 **16 条/片** 进出 `Java.perform`，及时释放 JNI LocalFrame，大幅降低与 Android ART `MarkCompact` 并发 GC 扫帧碰撞导致的 `SIGSEGV` 闪退风险；
  - 监听 Frida 会话 `detached` 事件，一旦遇到 `script has been destroyed` / `terminated` 等进程退出异常，自动轮询等待新进程（必要时通过 `adb shell monkey` 唤醒 App）、重新 `attach` 注入并恢复 `_skip_db_write_enabled` 与长连接就绪状态，实现断点续发（单批最多自愈重连 2 次）。

### 6. Frida 16 / 17 版本对齐、Android 17 适配与免 Root Gadget 通道
* **标准配套版本**：
  - 面对 **Android 15 / 16 / 17 (API 35~37)** 新真机，本机必须升级至 **Frida 17+**（如 `frida 17.32.3` + `frida-tools 14.13.2`）；老版本 `frida 16.5.9` 在 Android 17 ART 上执行 `Java.perform` 会触发进程崩溃断开（`reason=connection-terminated` / `script has been destroyed`）。
  - Root 模拟器/真机通过共享类方法 `AppRuntimeBridge.ensure_device_frida_server(device_id)`（发消息与批量建群共用）自动探测 `uid=0` 与远端 `frida-server` 版本：版本不一致时自动下载推送匹配架构的 `frida-server-<major>` 并无缝重启，无需人工干预。
* **未 Root 真机免 Root 协议注入方案（Frida Gadget）**：
  - 未 Root 设备无法运行外部 `frida-server`（非 Root 进程会报 `unable to access process with pid` 且霸占 `27042` 端口导致 `unable to find process with name 'system_server'`）。
  - `ensure_device_frida_server()` 检测到设备无 `uid=0` 时**严禁拉起 `frida-server`**，自动清理后台残留的非 Root `frida-server`，随后直连 App 内嵌的 Frida Gadget（`adb forward tcp:<空闲端口> tcp:27042` → `add_remote_device(...).attach("Gadget")`），并在会话断开/退出时自动释放转发端口。
  - **一键无损注包与运维工具**：[`tools/patch_apk_frida_gadget.py`](file:///d:/projects/santiao-anti/tools/patch_apk_frida_gadget.py)（免 apktool，使用 `lief` 直接向启动必加载的 `libmmkv.so` 注入 `DT_NEEDED: libfrida-gadget.so`，写入非阻塞配置 `on_load="resume"`，`ZIP_STORED` + `zipalign -p -f 4` + 固定本地调试证书 V1/V2/V3 重签；注包完成后自动体检并输出包类型与内置 `API / Socket` 域名；重复注包升级 Gadget 版本时保持原 ELF 不二次改写且证书不变，支持 `adb install -r` 无损覆盖安装不丢登录态）：
  - **母包选型原则（Debug 包 vs Release 包）**：
    - **推荐 Debug 母包（`developmentDebug`）**：自带 `android:debuggable="true"` 与 `com.bm.santiaotalk.environment.DebugEnvironment` 切环境模块，注包后**一包通吃测试/灰度/正式三套环境**，且支持免 Root `run-as` 实时读库与数据库导出；
    - **Release 单环境包**：编译时已裁剪 `DebugEnvironment` 且关闭 `debuggable="false"`，无法使用 `--switch-env` 动态切环境，也无法通过 `run-as` 读取本地数据库；若必须测 Release 包，需按测试/灰度/正式分别拿对应环境 Release APK 单独注包安装。
    ```powershell
    # 1. 提取真机原签名 Debug 包（或指定本地 Debug APK）并注入与本机同版本的 Frida Gadget（确认输出 "Debug 可切环境包"）
    python tools/patch_apk_frida_gadget.py --from-device <UDID>
    # 若已有本地 Debug APK 文件，也可直接离线注包重签名：
    python tools/patch_apk_frida_gadget.py <本地Debug包.apk> -o outputs\gadget_apks\<输出重签包.apk>
    
    # 2. 首次切换签名：卸载原签名包，安装刚生成的 Gadget 注入包
    adb -s <UDID> uninstall com.santiaotalk.im
    adb -s <UDID> install outputs\gadget_apks\com.santiaotalk.im_<UDID>_orig_gadget_signed.apk
    
    # 3. 免 Root 切换并持久化业务环境（重签名后不再用手机端切换器，走 run-as 0.2s 直写 santiao_environment.xml 并自动拉起 App）
    python tools/patch_apk_frida_gadget.py --device <UDID> --switch-env dev       # 测试服
    python tools/patch_apk_frida_gadget.py --device <UDID> --switch-env gray      # 灰度服
    python tools/patch_apk_frida_gadget.py --device <UDID> --switch-env official  # 正式服
    python tools/patch_apk_frida_gadget.py --device <UDID> --switch-env store     # 商店服
    
    # 4. 原地升级已注包 APK 内的 Gadget 版本并无损覆盖安装（保留环境配置与登录态）
    python tools/patch_apk_frida_gadget.py outputs\gadget_apks\<旧包>.apk -o outputs\gadget_apks\<新包>.apk
    adb -s <UDID> install -r outputs\gadget_apks\<新包>.apk
    
    # 5. 诊断真机 Android 版本、Gadget 连通性与 Java.perform 兼容性（3/3 全绿即就绪）
    python tools/patch_apk_frida_gadget.py --device <UDID> --check-gadget
    ```
* **双版本兼容组装 (`_assemble_script_source`)**：
  - 当检测到 `frida < 17` 时直接使用内核内置 `Java` 全局对象；
  - 当检测到 `frida >= 17` 时读取 `frida_tools/bridges/java.js`，通过 IIFE 参数 `(function(Java) { ... })(bridge)` 局部注入；同时注册 `_on_script_message` 实时透传 JS 异常堆栈。

### 7. 桌面端可扩展三栏压测与数据工作台（`desktop_app/ui/api_page.py`）
* **三栏插件化架构**：左侧分组可检索工具目录（`消息与压测` / `群组与造数` / `数据与核验`，单击展开）+ 中间配置舱（统一 `32px` 表单控件、`保存配置` 本地持久化至 `config/desktop_settings.json` 的 `api.stress_workbench` 键、`重置参数` 按 YAML 复位、短面板无多余滚动空间）+ 右侧监控战报舱（原生 `QPainter` 实时 TPS 曲线、实时日志每次启动自动清空前一次日志并剥离 ANSI 转义码、结构化结果明细、现代化历史战报卡片流与 HTML/CSV/Markdown 导出及双战报基线对比）。
* **参数内存覆盖与打包零依赖**：桌面端界面修改的参数通过 `--task-json` / `--profile-overrides-json` 仅在内存中覆盖 YAML（例如本地 YAML 保持 `static`，桌面端仍可实时用 `auto` 跑真机库，互不改写源文件）；[`desktop_app/ui/stress/`](file:///d:/projects/santiao-anti/desktop_app/ui/stress/panels.py) 严禁硬依赖 `utils.*`、`core.*`、`yaml`、`colorlog`，100% 兼容 PyInstaller 冻结打包态。
* **引擎 CLI 与结构化协议契约**（供新增插件与外围自动化集成复用）：
  - **CLI 入参**：`--discover-json [--device <UDID>] [--profile <name>] [--profile-overrides-json <json>]`（在线探测设备与命中会话）、`--task-json <tmp_json_path>`（按临时 JSON 执行任务并输出遥测）；
  - **标准输出协议行**：
    - `__IM_DISCOVER__<json>`：返回 `online_devices`、`discovery_device`、`devices`、`targets_count`、`targets_preview`；
    - `__IM_METRICS__<json>`：实时推送 `ready_devices`、`completed`、`total`、`success`、`fail`、`retried`、`tps`、`inflight`、`round`、`elapsed`；
    - `__IM_SUMMARY__<json>`：任务结束自动归档至 `reports/stress_history/<timestamp>_<tool_id>_<rand>.json`（含 `status`、`headline`、`metrics`、`columns`、`rows`、`tps_series`、`config_snapshot`）。

---

## 📋 四、实战配置与运行指南

### 1. 压测场景切换（修改 [`config/im_targets.yaml`](file:///d:/projects/santiao-anti/config/im_targets.yaml)）

```yaml
# 切换全局压测场景：
active_profile: "offline_groups"  # 1-50群 集群分片压测
# active_profile: "dedicated_groups" # 设备专属测试群压测
# active_profile: "single_chat"      # 好友单聊压测
```

### 2. 压测参数调整（在 [`tools/im_client.py`](file:///d:/projects/santiao-anti/tools/im_client.py#L1785-L1944) 的 `main` 函数中）

```python
# 核心压测参数配置：
CORPUS_FILE = "chat/chat_messages.csv"  # 消息文件数据源（按表从第 1 条起顺序读取）
USE_CLUSTER = True                      # True: 多台设备集群协同; False: 单台 (cluster_devs[0]) 独立运行
LOOP_SEND = False                       # True: 开启通宵无限循环发送（Ctrl+C 停止）; False: 仅跑 1 轮
LOOP_INTERVAL_SECONDS = 5.0             # 循环模式下每轮结束后的缓冲休眠时间（秒）
COUNT_PER_TARGET = 2000                 # 每台设备每个会话单轮发送配额（全量压测可设为 2000~28572）

# 集群发送核心参数（cluster.send_matrix）：
batch_size = 200                        # 单次 RPC 批次大小（JS 内部自动按 16 条分片进出 Java.perform）
delay_between_batches = 0.02            # 分片模式批次微延时 20ms（全量未分片为 0.1s）
high_watermark = 300                    # 底层在途消息高水位线
low_watermark = 150                     # 底层在途消息低水位线（保序模式触及即排空）
max_pace = 0.3                          # 自适应背压退避上限（秒）
shard_corpus = False                    # 是否跨设备错开消息表起始行（False 时统一从第 1 条发）
include_case_id = True                  # 是否保留 case_id:原文 前缀
include_seq_prefix = False              # 是否额外附加 [#SEQ0001] 视觉序号前缀
skip_local_db = True                    # 是否开启全链路免落库极速模式
persist_first_message = (round_idx == 1)# 仅第 1 轮先落库第 1 条建会话，后续轮次免落库
```

### 3. 一键启动
直接在终端或 IDE 中执行：
```bash
python tools/im_client.py
```
终端将自动输出多机各节点的发送进度条与全集群综合 TPS 战报。

---

## 🛠️ 五、账号切换、脏数据隔离与配置同步规范 (SOP)

当测试设备切换登录账号（例如 `emulator-5562` 切换为账号 `008628100000423`）或批量重建压测群聊后，需遵循以下排查与同步流程，防止身份错配与已解散群聊脏读。

### 1. 多账号切换自适应识别 (`_get_active_meta_db_path` & `discover_current_user_from_sqlite`)
* **常见问题**：设备切换账号后，沙箱目录 `/data/data/com.santiaotalk.im/databases/IM_Data/*/` 下可能同时残留多个历史账号的数据库子目录；若仍使用静态配置或固定读取旧目录，会导致发送方 `cust_id` 与当前长连接登录身份不一致。
* **解决机制**：
  - `SessionTargetManager._get_active_meta_db_path()` 通过 `ls -dt .../meta-wal .../meta` 按 WAL 日志最新修改时间锁定当前真实活跃账号库。
  - `SessionTargetManager.discover_current_user_from_sqlite()` 在线探测设备上当前登录账号，直查本地 `user` 表的 `(cust_id, username, mobile)` 自动覆盖静态兜底配置。

### 2. 已解散/占位符僵尸群过滤、通讯录全量群还原与三模式严格隔离
* **问题 1（已解散与占位符僵尸群）**：解散后的群在 `conversation` 表中可能保留 `state=2`，或 `state=1` 但 `conv_name='default1'`、`last_msg_content` 含 `已解散该群聊`。在留空群名匹配时极易因字母 `d` 排序靠前被误选，导致发送报「群不存在」。
* **问题 2（通讯录群聊 32 位密文 ID）**：冷启动/新装包后 `conversation` 表仅有近期会话，账号通讯录中全部群聊存在 `group_table` 中且 `group_id` 为 32 位 DES-CBC 密文。
* **解决机制**（[`SessionTargetManager.discover_groups_from_sqlite`](file:///d:/projects/santiao-anti/tools/im_client.py)）：
  - `conversation` 强制过滤 `conv_type=2 AND state=1 AND status=1 AND conv_name != '' AND conv_name != 'default1'` 及解散/移出提示；留空关键词时按 `last_msg_time DESC` 优先最近活跃群；
  - 联合查询 `group_table (group_status=1)` 并通过 `_decode_open_id_to_chat_id()`（`DES/CBC/PKCS5Padding`，`key=iv=b"klohjmz_"`，明文字节 `| 0x30`）还原全部 19 位数字 `chat_id` 后去重合并；
  - **三模式严格隔离**：
    - `auto`：优先在线库（Root `adb sqlite3` 或未 Root `run-as` 实时拉取活跃 `meta`），仅当在线库不可达时回退 `local_databases/<UDID>/`；**在线库可达但未命中关键词时，严禁静默串读旧导出库或回退 YAML `static_targets`**，直接提示当前账号真实存在的群聊名称示例；
    - `local_db`：直接只读查询 `local_databases/<UDID>/` 本地导出库；
    - `static`：显式读取 `config/im_targets.yaml` 的 `static_targets` 静态池。
  - **探测自动切换在线真机**：`_discover_snapshot_json()` 当默认选中的 `emulator-5562` 不在线而真机在线时，自动切至在线真机拉取会话并同步更新桌面端设备下拉框。

### 3. 账号/群组变更后的配置同步与自检闭环
```mermaid
flowchart LR
    A["1. 清理旧群并批量重建新群<br/>(im_group_client.py)"] --> B["2. 对齐 im_targets.yaml<br/>(active_profile / pattern_prefix / static_targets)"]
    B --> C["3. 只读校验目标加载<br/>(load_cluster_targets)"]
    C --> D{"核对账号 CustID<br/>与活跃群总数是否精确匹配?"}
    D -- "否" --> E["排查 SQLite conversation(state=1)<br/>或修复错名群后重试"]
    E --> C
    D -- "是" --> F["4. 启动 im_client.py 压测"]
```

* **实操校验命令（只读验证配置加载，不触发发包）**：
  ```bash
  python -c "from tools.im_client import SessionTargetManager; devs, targets, shard = SessionTargetManager.load_cluster_targets(); print('DEVICES:', [(d.device_id, d.sender_cust_id, d.sender_name) for d in devs]); print('COUNT:', len(targets)); print('TARGETS:', [(t.name, t.chat_id) for t in targets]); print('SHARD:', shard)"
  ```
* **多机协同注意事项**：若在 [`config/im_targets.yaml`](file:///d:/projects/santiao-anti/config/im_targets.yaml) 中启用 `shard_by_device: true` 进行 5 机分片发送，需确认所有参与发包的设备账号均已在新群成员列表中；若仅单台设备测试，直接以该设备执行即可。

### 4. 常见运行异常排查速查

| 异常现象 / 报错 | 根本原因 | 解决方案 |
| :--- | :--- | :--- |
| `unable to connect to remote frida-server: closed` | 设备重启或异常退出后 `/data/local/tmp/frida-server` 守护进程未运行 | 通过下方 ADB 命令以 `root` 身份后台拉起 `frida-server` 并确认进程存活后重试 |
| `unable to access process with pid <PID>` | 未先执行 `adb root`，导致 `frida-server` 以普通 `shell`（uid=2000）身份运行，无权 `ptrace` 附加 App 进程 | 先执行 `adb -s <设备号> root`，杀掉旧的 `shell` 属主 `frida-server` 后以 `root` 权限重新拉起，并核对 `ps -Af` 第一列属主为 `root` |
| `unable to communicate with remote frida-server` | 本机 Python `frida` 与模拟器 `/data/local/tmp/frida-server` 主版本不一致（如 16 vs 17） | Root 设备运行 `im_client.py` / `im_group_client.py` 时会由 `ensure_device_frida_server()` 自动拉取切换至本机同版本（推荐统一升级至 Frida 17+，如 `frida 17.32.3` + `frida-tools 14.13.2`）；未 Root Gadget 真机需重新原地替换包内 `libfrida-gadget.so` 后 `adb install -r` |
| `TypeError: no setter for property` / `unable to find method 'init'` | 在 Frida 16 下尝试覆写全局只读 `Java` 属性导致脚本加载中断 | 已由 `_assemble_script_source()` 按主版本自适应处理（`<17` 直用内置 `Java`，`>=17` 闭包注入 `bridge`） |
| `expected return value compatible with java.lang.Object` | Frida `java.js` 在 Hook `finally` 块自动 `$dispose()` 返回值句柄，复用全局实例（含 `Java.retain`）会在第 2 次回调失效 | Hook 返回 `java.lang.Object` 时必须每次现取新包装器（`unitCls.INSTANCE.value` / `booleanCls.TRUE.value`） |
| `script has been destroyed` / `SIGSEGV` 闪退重启 | 单次 `Java.perform` 内 JNI 局部引用过多与 ART `MarkCompact` GC 扫帧冲突 | 已启用 16 条分片进出 `Java.perform` + `reconnect()` 自动唤醒重连；必要时可调小外层 `batch_size` 并放宽 `delay_between_batches` |
| `unable to find process with name 'system_server'` | 未 Root 真机后台残留了非 Root 属主的 `frida-server` 霸占 `27042` 端口，导致 Gadget 绑定冲突且 ADB 转发连到了无权枚举进程的 `frida-server` | 已由 `ensure_device_frida_server()` 与 `patch_apk_frida_gadget.py` 自动检测并清理残留非 Root `frida-server` 后重启 App 释放 `27042` 端口 |
| Android 15/16/17 真机执行 `Java.perform` 报 `script has been destroyed` (`connection-terminated`) | 本机与包内 Gadget 为老版本 `frida 16.5.9`，不兼容 Android 17 (API 37) ART 内存结构 | 升级本机 `pip install -U frida frida-tools` 至 Frida 17+，用 `patch_apk_frida_gadget.py` 原地替换 Gadget 后 `adb install -r` 无损覆盖安装，再用 `--check-gadget` 确认 `[3/3]` 全绿 |
| 真机发消息提示「群不存在」或气泡出现在左侧灰头像 | ① 误选 `static` 静态旧群或命中 `default1` 已解散僵尸群；② 直接传了 `group_table` 未解密的 32 位 `group_id`；③ 未读到当前登录号 `cust_id` | 已升级 `run-as` 实时查库、`default1`/已解散过滤、`group_table` DES-CBC 还原 19 位 `chat_id` 及 `auto` 模式禁回退静态池；桌面端选 `auto` 并留空/填真实群名关键词即可 |
| `--switch-env` 报 `ClassNotFoundException: com.bm.santiaotalk.environment.DebugEnvironment` | 手机当前安装的是 **Release 单环境包**（编译时裁剪了切环境模块且 `debuggable="false"`，不支持 `run-as` 与动态切环境） | 如需一包自由切换测试/灰度/正式服并免 Root 实时读库，请换用 **Debug 母包**按第 3.6 节重注安装；若必须测 Release 包，则需分别使用对应环境的 Release APK 注包安装 |
| 发送若干条后长连接断开、无网络 | 高并发触发网关防刷限流、或电脑 Clash TUN 模式虚拟 DNS (`198.18.0.2`) 接管模拟器长连接超时断流 | 关闭 Clash TUN 模式或将测试服域名设为 `DIRECT`；适当增大批间延时，依赖 `wait_for_channel_ready()` 等待重连恢复 |

* **`frida-server` 手动恢复与状态核查命令（PowerShell）**：
  ```powershell
  # 1. 切换 adbd 为 root 身份（模拟器重启后会退回 shell 身份，必须先提权）
  adb -s emulator-5562 root
  
  # 2. 清理可能以 shell 权限残留占端口的旧进程，再以 root 身份后台拉起
  adb -s emulator-5562 shell "killall -9 frida-server 2>/dev/null"
  adb -s emulator-5562 shell "nohup /data/local/tmp/frida-server -D >/dev/null 2>&1 &"
  
  # 若设备不支持 adb root 而需通过 su 提权，改用：
  adb -s <设备号> shell "su -c 'killall -9 frida-server 2>/dev/null; nohup /data/local/tmp/frida-server -D >/dev/null 2>&1 &'"
  
  # 3. 核查进程状态（确认 frida-server 第一列属主为 root，而非 shell）
  adb -s emulator-5562 shell "ps -Af | grep -E 'frida|santiaotalk'"
  ```
