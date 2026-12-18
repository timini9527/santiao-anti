# AWS Device Farm 云端 iOS 真机自动化从 0 到 1 操作手册（Windows + santiao-anti 适配版）

本手册面向零基础操作者，覆盖从注册 AWS 账号与防扣费设置、从蒲公英二维码提取 `santiao.ipa`、在网页端真机验证装包、对 `santiao-anti` 做云端最小适配、编写 `testspec.yml` 打包上传，到在真实 iPhone 上运行 Appium + XCUITest 自动化并观看完整操作录屏的全流程。

---

## 0. 开始前必须知道的 4 个核心规则

1. **唯一可用区域：`us-west-2`（US West - Oregon / 美国西部俄勒冈）**
   - AWS Device Farm 仅部署在 `us-west-2` 区域。进入控制台或使用 CLI 时若不在该区域，将无法看到项目或直接报错。
2. **免费额度与防扣费机制**
   - 新账号赠送 **一次性 1,000 设备分钟**（无固定到期日，用完即止）。
   - 超出 1,000 分钟后自动按 **$0.17 / 设备分钟** 扣费，因此在创建任何测试前必须先配好 **$1 预算告警**，且每次建设备池**只勾选 1 台 iPhone**（不要选默认 5 台的 Top Devices 池）。
3. **iOS `.ipa` 自动重签名（可直接用蒲公英二维码里的真机包）**
   - 上传 `.ipa` 到公共云真机时，AWS 会自动替换 Provisioning Profile 并用平台证书重签名，**不需要找苹果开发把 AWS 真机 UDID 加进开发者后台**。
   - 注意：自动重签名会重写部分 Entitlements，若被测功能强依赖原证书绑定能力（如 Apple Pay、特定 Push 推送），行为可能与原签包存在差异。
4. **看实际 UI 效果的两种方式与双机说明**
   - **Remote Access（远程手动真机）**：Windows 浏览器直接实时看到 iPhone 画面并鼠标操作，但不开放外部 Appium 连接（适合先验包能否正常安装登录）。
   - **Automated Tests（自动化测试）**：把 `santiao-anti` 打包上传到云端 Mac 宿主机本地跑 Appium 2 + XCUITest；执行期间无实时视频流，**跑完后提供完整操作录屏（MP4）+ 截图 + Appium 日志 + Allure 报告**。
   - **双机互发说明**：AWS 单次测试任务中每台设备相互隔离，单机用例可直接跑；双人互发用例需改用项目中已有的 `tools/im_client.py` 走协议模拟对端。

---

## 1. 第一步：注册 AWS 账号、切换区域并设 `$1` 防扣费告警

### 1.1 注册与登录
1. 浏览器打开 https://aws.amazon.com/device-farm 点击 **Create an AWS Account**。
2. 使用个人邮箱注册账号；验证身份阶段需绑定一张有效的信用卡或借记卡（1,000 分钟免费额度内不扣费）。
3. 登录 AWS 管理控制台后，先点页面**右上角的区域下拉框**，务必切换为：**`US West (Oregon) us-west-2`**。

### 1.2 配置 `$1.00` 费用预警（防超额扣费必做）
1. 顶部搜索框输入 **`Budgets`** 并进入 **AWS Budgets**。
2. 点击 **Create a budget** -> 选择 **Customize (advanced)** -> **Cost budget**。
3. 预算周期选 **Monthly**，金额填 **`1.00`**（美元），名称填 `devicefarm-alert`。
4. 下一步添加告警阈值：当实际费用（Actual）达到预算的 **`80%`**（即 $0.80）时，填写你的个人邮箱接收提醒邮件 -> 保存创建。

### 1.3 创建 Device Farm 项目
1. 确认右上角区域仍为 **`US West (Oregon)`**。
2. 顶部搜索框输入 **`Device Farm`** 并进入服务。
3. 左侧点击 **Mobile Device Testing -> Projects** -> 点击右上角 **Create a new project**。
4. 项目名称填 `santiao-ios` -> 点击 **Create**。

---

## 2. 第二步：从蒲公英二维码提取 `santiao.ipa`（已有 `.ipa` 可跳过）

你手头的二维码链接为：`https://www.pgyer.com/santiao-ios-j`。按以下步骤把 `.ipa` 原包提取到 Windows 本地：

1. 用 Chrome / Edge 打开 `https://www.pgyer.com/santiao-ios-j`，按 `F12` 打开开发者工具 -> 切到 **Network（网络）** 并勾选 **Preserve log**。
2. 按 `Ctrl + Shift + M` 切到手机视图（选任意 iPhone），刷新页面并点击绿色 **安装** 按钮。
3. 在 Network 过滤框输入 `plist` 或 `itms-services`，复制 `itms-services://?action=download-manifest&url=` 中 `url=` 后面的编码地址。
4. 在 Windows PowerShell 中执行以下命令下载并校验 `santiao.ipa`：

```powershell
mkdir D:\桌面\work\santiao-anti\resources\ios_ipa -ErrorAction SilentlyContinue
cd D:\桌面\work\santiao-anti\resources\ios_ipa

# 1. 解码并下载 manifest.plist
$encodedUrl = '<粘贴itms-services中url=后面的内容>'
$plistUrl = [System.Uri]::UnescapeDataString($encodedUrl)
Invoke-WebRequest -Uri $plistUrl -OutFile manifest.plist

# 2. 查看 plist 里的 .ipa 下载直链
Select-String -Path manifest.plist -Pattern '\.ipa'

# 3. 下载 santiao.ipa
$ipaUrl = '<粘贴上一步输出的完整https://...ipa链接>'
Invoke-WebRequest -Uri $ipaUrl -OutFile santiao.ipa

# 4. 校验包体完整且确为真机包（应输出 BundleID 与 Platform: iphoneos）
python -c "import zipfile, plistlib; z=zipfile.ZipFile('santiao.ipa'); p=[n for n in z.namelist() if n.endswith('.app/Info.plist')][0]; d=plistlib.loads(z.read(p)); print('BundleID:', d.get('CFBundleIdentifier'), '| Platform:', d.get('DTPlatformName'))"
```

---

## 3. 第三步：先用 Remote Access 网页真机验包（强烈建议，耗时约 3 分钟）

先确认 AWS 自动重签名后的 `santiao.ipa` 能在真实 iPhone 上正常打开和登录，再跑自动化脚本，避免浪费排查时间。

1. 在 `santiao-ios` 项目左侧点击 **Remote access** -> 点击 **Start a new session**。
2. 选择一台状态可用的真实 iPhone（例如 iPhone 14 / iPhone 15，iOS 16 或 17）-> 点击 **Confirm and start session**。
3. 等待约 30–60 秒，网页中出现真实 iPhone 实时画面。
4. 在画面右侧操作栏点击 **Upload**，选择 `D:\桌面\work\santiao-anti\resources\ios_ipa\santiao.ipa` 上传。
5. AWS 自动重签名并安装完成后，在实时画面里用鼠标点开「三条」图标，确认能正常进入界面、输入账号登录不闪退。
6. **验证完毕立刻点击右上角 `Stop session`** 结束会话，停止消耗免费分钟数。

---

## 4. 第四步：对 `santiao-anti` 做 3 处最小云端适配

由于 AWS Device Farm 的测试宿主机是 **云端 macOS**（不是你的本地 Windows），且每次任务都会临时安装 Python 依赖，需要做以下 3 处最小适配（完全不影响你本地原有真机配置）。

### 4.1 新建精简依赖清单 `requirements_devicefarm.txt`
你现有的 `requirements.txt` 包含 `PyQt6`、`pyinstaller`、`frida`、`pymobiledevice3`、`av`、`mitmproxy` 等桌面端/本地抓包重依赖，在云端 macOS 上安装会白耗大量分钟数甚至编译失败。

在 `D:\桌面\work\santiao-anti` 根目录新建 `requirements_devicefarm.txt`，只保留运行 iOS Appium 用例所需的轻量依赖：

```text
pytest==9.0.2
pytest-check==2.7.6
pytest-rerunfailures>=14.0
allure-pytest==2.15.2
Appium_Python_Client==5.2.7
selenium==4.41.0
lxml==6.0.2
Requests==2.32.5
Pillow==12.1.1
ImageHash==4.3.2
pandas==3.0.1
PyYAML==6.0.3
python_dateutil==2.9.0.post0
colorlog==6.10.1
pypinyin==0.55.0
psutil
```

> 若你要跑的用例调用了本地 OCR（`utils/cv_recognition/ocr_utils.py`），再在末尾追加 `rapidocr_onnxruntime`；普通 UI 控件定位用例无需加。

### 4.2 在 `config/devices.yaml` 新增 `devicefarm` 环境节点
打开 `D:\桌面\work\santiao-anti\config\devices.yaml`，在 `devices:` 下（与 `dev:`、`test:` 同级）追加：

```yaml
  devicefarm:
    ios_sender:
      platformName: "iOS"
      deviceName: "AWS-iPhone"
      appiumServerUrl: "http://127.0.0.1:4723"
```

### 4.3 在 `core/driver_ios.py` 兼容 AWS 注入的环境变量
打开 `D:\桌面\work\santiao-anti\core\driver_ios.py`，在环境变量读取和 WDA 端口设置段（约第 38–71 行）加入 AWS Device Farm 自动识别分支：

```python
    # 识别是否运行在 AWS Device Farm 云端 Mac 宿主机内
    df_udid = os.environ.get("DEVICEFARM_DEVICE_UDID", "").strip()
    df_os_ver = os.environ.get("DEVICEFARM_DEVICE_OS_VERSION", "").strip()
    df_app_path = os.environ.get("DEVICEFARM_APP_PATH", "").strip()
    is_devicefarm = bool(df_udid)

    if is_devicefarm:
        # 1. 使用 AWS 动态分配的真机 UDID、系统版本与重签名后的 .ipa 路径
        normalized_caps["appium:udid"] = df_udid
        if df_os_ver:
            normalized_caps["appium:platformVersion"] = df_os_ver
        if df_app_path:
            normalized_caps["appium:app"] = df_app_path

        # 2. 移除本地 Windows 专属的固定 WDA 地址，交给 AWS 宿主机 Appium 自动托管 WDA
        for local_key in (
            "appium:webDriverAgentUrl",
            "appium:usePrebuiltWDA",
            "appium:wdaLocalPort",
        ):
            normalized_caps.pop(local_key, None)

        # 3. 云端首次启动需要安装/拉起应用，确保 noReset 为 False（或按需由 app 路径自动装好）
        normalized_caps["appium:noReset"] = False
        options = XCUITestOptions().load_capabilities(normalized_caps)
    else:
        # 保留你原有的本地 WDA 端口联动与 127.0.0.1:wda_port 探活代码
        ...
```

> 你的 `locators/chat/core/chat_locator_ios.py` 中的 `IOS_PREDICATE`、`IOS_CLASS_CHAIN`、`ACCESSIBILITY_ID` 与 `XPATH` 在 AWS Device Farm 的原生 XCUITest 环境下 **100% 原生兼容，无需修改任何定位器**。

---

## 5. 第五步：编写 `testspec.yml` 并打包 `test_bundle.zip`

### 5.1 新建 `testspec.yml`
在 `D:\桌面\work\santiao-anti` 根目录新建 `testspec.yml`（先指定 1 条简单单机用例跑通验证，跑通后再按需扩大范围）：

```yaml
version: 0.1

phases:
  install:
    commands:
      - echo "=== 1. 检查宿主机环境与创建 Python 虚拟环境 ==="
      - export PATH=$PATH:/usr/local/bin:/opt/homebrew/bin
      - python3 --version
      - node -v
      - python3 -m venv $DEVICEFARM_TEST_PACKAGE_PATH/venv
      - . $DEVICEFARM_TEST_PACKAGE_PATH/venv/bin/activate
      - pip install --upgrade pip
      - pip install -r $DEVICEFARM_TEST_PACKAGE_PATH/requirements_devicefarm.txt

      - echo "=== 2. 确认 Appium 2 与 XCUITest 驱动 ==="
      - |
        if ! command -v appium >/dev/null 2>&1; then
          npm install -g appium@2
        fi
        appium driver list --installed || true
        if ! appium driver list --installed 2>&1 | grep -qi xcuitest; then
          appium driver install xcuitest
        fi

  pre_test:
    commands:
      - echo "=== 3. 启动云端本地 Appium 2 Server ==="
      - mkdir -p $DEVICEFARM_LOG_DIR/allure-results
      - nohup appium --address 127.0.0.1 --port 4723 --log-timestamp > $DEVICEFARM_LOG_DIR/appium_server.log 2>&1 &
      - |
        for i in $(seq 1 30); do
          if curl -s http://127.0.0.1:4723/status | grep -q '"ready":true'; then
            echo "Appium Server ready."
            break
          fi
          sleep 1
        done

  test:
    commands:
      - echo "=== 4. 执行 santiao-anti iOS 自动化用例 ==="
      - cd $DEVICEFARM_TEST_PACKAGE_PATH
      - . $DEVICEFARM_TEST_PACKAGE_PATH/venv/bin/activate
      - echo "UDID=$DEVICEFARM_DEVICE_UDID OS=$DEVICEFARM_DEVICE_OS_VERSION APP=$DEVICEFARM_APP_PATH"
      # 把下面的用例路径替换成你要跑的单机 iOS 测试文件
      - pytest tests/你的单机iOS用例.py --env devicefarm --platform ios -s -v --junitxml=$DEVICEFARM_LOG_DIR/junit_report.xml --alluredir=$DEVICEFARM_LOG_DIR/allure-results

  post_test:
    commands:
      - echo "=== 5. 收集项目日志与截图到导出目录 ==="
      - cp -r $DEVICEFARM_TEST_PACKAGE_PATH/logs $DEVICEFARM_LOG_DIR/project_logs 2>/dev/null || true
      - cp -r $DEVICEFARM_TEST_PACKAGE_PATH/screenshots $DEVICEFARM_LOG_DIR/project_screenshots 2>/dev/null || true

artifacts:
  - $DEVICEFARM_LOG_DIR
```

### 5.2 在 Windows 一键精简打包 `test_bundle.zip`
不要直接右键压缩整个 `santiao-anti` 文件夹（包含 `.git`、`allure-cli`、`desktop_app`、`dist`、`logs`、`reports` 会导致压缩包很大）。在 Windows PowerShell 执行下面脚本，只打包运行测试必须的源码和配置文件：

```powershell
$projectRoot = "D:\桌面\work\santiao-anti"
$stageDir    = "D:\桌面\work\aws_df_stage"
$zipOut      = "D:\桌面\work\test_bundle.zip"

Remove-Item $stageDir -Recurse -Force -ErrorAction SilentlyContinue
Remove-Item $zipOut -Force -ErrorAction SilentlyContinue
New-Item -ItemType Directory -Path $stageDir | Out-Null

# 仅复制自动化测试运行必需的目录和文件
$includeDirs = @("apis", "business_helpers", "common", "config", "core", "data", "locators", "pages", "strategy", "tests", "tools", "utils")
$includeFiles = @("config.py", "conftest.py", "pytest.ini", "requirements_devicefarm.txt", "testspec.yml")

foreach ($d in $includeDirs) {
    $src = Join-Path $projectRoot $d
    if (Test-Path $src) {
        Copy-Item -Path $src -Destination (Join-Path $stageDir $d) -Recurse -Force
    }
}
foreach ($f in $includeFiles) {
    $src = Join-Path $projectRoot $f
    if (Test-Path $src) {
        Copy-Item -Path $src -Destination (Join-Path $stageDir $f) -Force
    }
}

# 清理 __pycache__ 与无用 .pyc，减小包体积
Get-ChildItem -Path $stageDir -Include "__pycache__","*.pyc" -Recurse -Force | Remove-Item -Recurse -Force

# 打包为标准 ZIP（要求所有文件位于压缩包根目录）
Compress-Archive -Path "$stageDir\*" -DestinationPath $zipOut -Force
Get-Item $zipOut | Select-Object FullName, @{Name="SizeMB";Expression={[math]::Round($_.Length/1MB,2)}}
```

确认输出 `D:\桌面\work\test_bundle.zip` 体积通常在几 MB 以内，且双击打开第一层就能直接看到 `conftest.py`、`requirements_devicefarm.txt`、`testspec.yml` 和 `tests/`。

---

## 6. 第六步：在 AWS 控制台提交第一次自动化测试任务

1. 进入 `santiao-ios` 项目，左侧点击 **Automated tests** -> 点击右上角 **Create a new run**。
2. **Step 1: Choose application**
   - 点击 **Mobile App（手机图标）** -> 点击 **Upload** 上传 `D:\桌面\work\santiao-anti\resources\ios_ipa\santiao.ipa`。
   - 等待解析完成显示 `com.baimo.santiao` -> 点击 **Next**。
3. **Step 2: Configure**
   - **Test** 下拉选择 **`Appium Python`**。
   - 点击 **Upload** 上传 `D:\桌面\work\test_bundle.zip`。
   - **Execution environment** 选择 **`Run your test in a custom environment`**。
   - 在下方测试规范处点击 **Upload** 上传 `testspec.yml`（或直接把 `testspec.yml` 内容粘贴进网页内置 YAML 编辑器，后续改跑哪条用例可以直接在网页里改 `pytest` 路径，不用重新打 zip）。
   - 点击 **Next**。
4. **Step 3: Select devices（非常关键，防烧时长）**
   - **不要使用默认的 Top Devices（默认 5 台真机并发，耗时长 5 倍）**。
   - 点击 **Create device pool**，起名 `single-iphone`。
   - 选 **Static（静态）** -> 只勾选 **1 台** 目标 iPhone（如 iPhone 14 / iPhone 15）-> 保存并选中 `single-iphone` -> 点击 **Next**。
5. **Step 4: Specify device state**
   - 保持默认网络与位置即可。
   - 往下拉找到 **Execution timeout（超时上限）**：建议改为 **`15` 或 `20` 分钟**（默认 150 分钟，改短可防止死循环脚本一次烧光免费时长）-> 点击 **Next**。
6. **Step 5: Review and start run**
   - 核对设备数量为 **`1`**、应用为 `santiao.ipa` -> 点击 **Confirm and start run**。

---

## 7. 第七步：查看运行实际 UI 录屏、截图、日志与 Allure 报告

1. 提交后在 **Automated tests** 列表里看到当前任务状态由 `Scheduling` -> `Running` -> `Completed`。
2. 点进本次 Run，再点进下方具体的 **iPhone 设备行**，即可查看全部可视化结果：
   - **Video 标签页**：直接在线播放或下载 **完整操作高清录屏（MP4）**，逐帧查看 App 启动、登录、点击、发消息等真实 UI 表现。
   - **Screenshots 标签页**：查看测试过程中截取的界面图片。
   - **Logs 标签页**：直接看 `Test Spec stdout`（`pytest` 实时输出）与 `Appium Server Log`（排错最直接）。
   - **Files 标签页**：下载 **`Customer Artifacts`** 压缩包，解压后里面包含 `allure-results` 目录。
3. 在 Windows 本地打开下载解压后的 Allure 可视化报告（含 `conftest.py` 失败自动截图）：

```powershell
cd D:\桌面\work\santiao-anti
.\allure-cli\bin\allure.bat serve "<解压后的Customer_Artifacts目录>\allure-results"
```

---

## 8. 第八步：查看剩余免费分钟数与 CLI 快捷查询（可选）

### 8.1 网页查看已用时长
进入 AWS 控制台右上角账号名 -> **Billing and Cost Management -> Free Tier**（或 **Bills**），即可查看 AWS Device Farm 的免费分钟数消耗进度。

### 8.2 Windows 安装 AWS CLI 查询额度
```powershell
winget install Amazon.AWSCLI
# 重新打开 PowerShell 后配置 Access Key（Default region name 必填 us-west-2）
aws configure

# 查询 Device Farm 免费试用分钟数与账户配额
aws devicefarm get-account-settings --region us-west-2
```

---

## 9. 小白高频踩坑排查清单

| 现象 / 报错 | 原因 | 解决办法 |
| :--- | :--- | :--- |
| 控制台看不到项目或 CLI 报错 `EndpointConnectionError` | 区域不是 `us-west-2` | 右上角切换区域为 **US West (Oregon) `us-west-2`**，CLI 显式加 `--region us-west-2` |
| 跑一次简单用例消耗了几十分钟免费额度 | 选了默认 `Top Devices` 设备池（一次跑 5 台） | 建静态 Device Pool，**只勾选 1 台 iPhone**，并把超时上限设为 15–20 分钟 |
| `install` 阶段报错退出或超时 | 直接装了完整 `requirements.txt` 里的 `PyQt6`/`av`/`frida` | 改用第 4.1 节精简后的 `requirements_devicefarm.txt` |
| `DriverFactory` 报错连接 `127.0.0.1:8100` 失败 | `core/driver_ios.py` 未删除继承自 `ios_app` 的 `appium:webDriverAgentUrl` | 按第 4.3 节在检测到 `DEVICEFARM_DEVICE_UDID` 时 `pop` 掉本地 WDA 键 |
| `pytest` 报 `No module named 'core'` 或找不到 `devices.yaml` | 打包 `test_bundle.zip` 时多套了一层外层文件夹 | 用第 5.2 节脚本，确保解压第一层直接是 `conftest.py`、`tests/`、`core/`、`config/` |
| 上传 `.ipa` 后个别推送或支付功能异常 | 公共设备池强制自动重签名替换了原 Entitlements | 属于 AWS 公共池固有机制，核心聊天/UI 流程不受影响 |
| 免费分钟数持续减少 | Remote Access 手动真机用完忘了点停止 | 进入 **Remote access** 列表确认无 `Running` 状态会话，全部点 **Stop** |
