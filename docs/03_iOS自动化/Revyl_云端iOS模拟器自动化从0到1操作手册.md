# Revyl 云端 iOS 模拟器自动化从 0 到 1 操作手册（Windows + santiao-anti 适配版）

本手册面向零基础操作者，覆盖从注册 Revyl 账号、在 Windows 安装环境、准备 `com.baimo.santiao` 模拟器安装包、在浏览器实时观看云端 iOS 画面、配置 `appium-revyl-driver`，到接入本地 `santiao-anti` 自动化框架并安全释放云设备的完整流程。

---

## 0. 开始前必须先搞清楚的 3 件事

### 0.1 免费额度与账号条件
- 免费额度：**1,200 分钟/月**（每月重置），支持最多 **2 台设备并发**。
- 注册条件：支持个人邮箱（Gmail / QQ / 163 等）或 Google / GitHub 账号直接注册，**不需要企业邮箱，不需要信用卡**。
- 计费注意：只要云端设备处于运行状态就会持续扣减分钟数，**每次测完必须手动执行 `revyl device stop` 关闭会话**。

### 0.2 安装包格式铁律（最容易踩坑）
- Revyl 免费档运行的是 **云端 iOS 模拟器（iOS Simulator）**，不是物理 iPhone 真机。
- **App Store 下载的或发给真机测试的 `.ipa` 包无法安装到 iOS 模拟器上**。
- 你必须向公司 iOS 开发索要 **模拟器架构编译产物（`.app` 目录或其压缩包 `.zip` / `.app.tar.gz`）**。
- 可以直接复制以下话术发给 iOS 开发：

> 麻烦用 Xcode 帮我打一个 `com.baimo.santiao` 的 iOS 模拟器包（`Debug-iphonesimulator` 架构的 `.app` 产物，直接压缩成 `.zip` 或 `.app.tar.gz` 发我就行，不要真机 `.ipa`）。

如果开发问打包命令，发给他这一条即可（在开发自己的 Mac 工程目录下执行）：

```bash
xcodebuild -workspace YourApp.xcworkspace -scheme YourScheme -configuration Debug -sdk iphonesimulator -derivedDataPath ./build
```

打包完成后产物通常位于 `./build/Build/Products/Debug-iphonesimulator/xxx.app`。

### 0.3 整体运行链路（理解后排错非常快）

```text
[你的 Windows 电脑]
  santiao-anti (pytest + Appium Python Client)
        |
        | HTTP (http://127.0.0.1:4723)
        v
  本地 Appium 2 Server (加载了 appium-revyl-driver 插件)
        |
        | HTTPS + REVYL_API_KEY + revylSessionId
        v
[Revyl 云端服务器]
  云端 macOS + iOS 模拟器 (运行着 com.baimo.santiao)
        |
        | 60fps 实时视频流 (Live Viewer URL)
        v
[你的 Windows Chrome / Edge 浏览器] -> 实时看到 App 点击与聊天 UI 效果
```

---

## 1. 第一步：注册 Revyl 账号、网页端试起 iOS 模拟器并获取 API Key

### 1.1 注册账号与跳过首次引导页
1. 用 Windows 浏览器打开官网：https://revyl.com
2. 点击右上角 **Sign Up** / **Get Started**，使用个人邮箱或 Google / GitHub 账号完成注册与登录。
3. 首次登录会进入 **「添加您的申请 / Add your app」** 引导页，按手头情况选择：
   - **手里还没有 iOS 模拟器 `.app` 压缩包（推荐）**：直接点击右下角 **「暂时跳过」** 进入控制台仪表板。
   - **手里已有模拟器 `.app` 压缩包**：点击中间 **「移动应用（上传构建版本 .apk 文件或压缩的模拟器 .app 文件）」** 上传后再继续。
   - **不要点击** 页面上方的「复制提示」或 `curl -fsSL https://revyl.com/setup | sh`（该入口面向 macOS/Linux 下的 App 源码仓，Windows 与 `santiao-anti` 测试仓不需要走此步）。
4. 进入控制台后确认当前为免费额度（页面可见 `1,200 free device minutes left` 及 `0 of 2 device slots in use`，无需绑卡）。

### 1.2 在网页端直接启动一台云端 iOS 模拟器（免命令验看 UI 效果）
1. 在控制台左侧菜单点击第 3 项 **`Sessions`**（手机图标）。
2. 点击右上角紫色按钮 **`Start session`**，右侧会弹出 `START SESSION` 配置面板。
3. **将右侧 `START SESSION` 面板的滚动条向上拉到最顶部**，按以下逐项确认：
   - **Platform / Device（面板顶部）**：选择 **`iOS`** 及目标 iPhone 机型 / 系统版本。
   - **`APP`**：尚未上传 `.app` 包时保持默认的 **`None — free mode`**（启动空白模拟器）；若后续已在左侧 **`Builds`** 页面点 **`+ Upload build`** 上传过 `.app` 压缩包，此处可直接选中对应 Build。
   - **`RUNTIME OVERRIDES`**：下方全部保持默认（`LOCALE` 默认或按需选中文，`ORIENTATION` 默认，`LAUNCH VARIABLES` 与 `INLINE ENV` 留空不填）。
   - **`IDLE TIMEOUT`**：保持 **`15 minutes`**（或选更短时长，空闲超时自动停机，防止忘记关闭白扣 1,200 分钟免费额度）。
4. 点击面板最底部紫色按钮 **`Start session`**，等待几秒后页面即显示云端 iOS 模拟器实时画面（右上角变为 `1 of 2 device slots in use`），鼠标可直接点按操作。
5. 体验完毕后立即在会话界面点 **Stop / End session**，确认右上角恢复为 **`0 of 2 device slots in use`**。

### 1.3 创建并保存 `REVYL_API_KEY`
1. 在控制台左下角进入 **Settings** -> **API Keys**（或 Developer / Tokens 页面）。
2. 点击 **Create API Key**，起名例如 `win-santiao-local`，生成后立刻复制保存（下文统称 `<你的REVYL_API_KEY>`）。

---

## 2. 第二步：在 Windows 安装基础工具与 Revyl CLI

在 Windows 上按 `Win + X`，选择 **终端** 或 **Windows PowerShell** 打开命令行窗口。

### 2.1 检查本机已有环境
依次执行以下命令，确认 Git、Node.js、npm、Python 是否已安装：

```powershell
git --version
node -v
npm -v
python --version
```

版本要求：
- **Git**：任意较新版本即可。
- **Node.js**：推荐 **v24+**（`appium-revyl-driver` 官方要求 Node.js 24+ 与 npm 10+）。
- **Python**：与 `santiao-anti` 一致（你本机已装 Python 3.13）。

如果缺少 Node.js 24+ 或 Git，可用 `winget` 一键安装（安装完需**重新打开一个新的 PowerShell 窗口**才会生效）：

```powershell
winget install OpenJS.NodeJS.LTS
winget install Git.Git
```

> 若 `winget` 安装的 LTS 版本低于 Node 24，可直接前往 https://nodejs.org 下载 Node 24.x Windows `.msi` 安装包覆盖安装。

### 2.2 安装 Revyl CLI
Revyl CLI 负责在命令行里一键开机、装 App、拿实时观看链接、关机。任选下面一种方式安装：

**方式 A：使用 `uv` 或 `pipx` 安装（推荐，Windows 最稳）**

```powershell
# 如果本机还没装 uv，先安装 uv
pip install uv

# 全局安装 revyl CLI
uv tool install revyl
```

或使用 `pipx`：

```powershell
pip install pipx
pipx ensurepath
pipx install revyl
```

**方式 B：查看官方最新 Windows 安装脚本**
若方式 A 因网络或版本变化不可用，直接在浏览器打开 https://docs.revyl.com/install.md 复制其中最新的 PowerShell 安装命令执行。

安装完成后，**新开一个 PowerShell 窗口**验证安装成功：

```powershell
revyl --version
```

### 2.3 登录认证并配置 `REVYL_API_KEY`
执行登录命令（会自动弹出浏览器完成授权登录）：

```powershell
revyl auth login
```

再将第一步复制的 API Key 写入当前窗口环境变量（也可以写入系统环境变量避免每次重输）：

```powershell
# 1. 当前 PowerShell 窗口立即生效
$env:REVYL_API_KEY = "<你的REVYL_API_KEY>"

# 2. 写入 Windows 当前用户永久环境变量（新开窗口自动生效）
[System.Environment]::SetEnvironmentVariable("REVYL_API_KEY", "<你的REVYL_API_KEY>", "User")
```

验证环境变量已存在：

```powershell
echo $env:REVYL_API_KEY
```

---

## 3. 第三步：放置并检查 iOS 模拟器安装包

1. 在你的 `santiao-anti` 项目里建一个专门放模拟器包的目录：

```powershell
mkdir D:\桌面\work\santiao-anti\resources\ios_sim -ErrorAction SilentlyContinue
```

2. 把开发发给你的模拟器包（例如 `SanTiao.app.zip` 或 `SanTiao.app.tar.gz`）复制到该目录下。
3. 如果是 `.zip`，右键解压后应该能看到一个以 `.app` 结尾的文件夹（例如 `D:\桌面\work\santiao-anti\resources\ios_sim\SanTiao.app`），里面必须包含 `Info.plist` 文件：

```powershell
Test-Path "D:\桌面\work\santiao-anti\resources\ios_sim\SanTiao.app\Info.plist"
```

返回 `True` 说明目录结构正确。

---

## 4. 第四步：启动云端 iOS 模拟器并实时观看 UI 画面

### 4.1 启动一台云端 iOS 模拟器
在 PowerShell 中执行：

```powershell
revyl device start --platform ios
```

等待约几秒到十几秒，终端会输出本次会话的信息，重点记下两个值：
1. **Session ID**（一串 UUID，例如 `a1b2c3d4-xxxx-xxxx-xxxx-xxxxxxxxxxxx`，下文记作 `<你的SESSION_ID>`）。
2. **Viewer URL / Live Stream 链接**（也可以在 https://revyl.com 控制台的 Active Sessions 里直接点开）。

若命令行未直接打印完整详情，可随时运行以下命令查询：

```powershell
revyl device list
revyl device info
```

### 4.2 在 Windows 浏览器实时看画面
把输出中的 **Viewer URL** 复制到 Chrome 或 Edge 浏览器打开，你就能直接看到一台云端 iPhone 模拟器的实时桌面画面，并且可以直接用鼠标在网页上点击测试。

### 4.3 安装并启动 `com.baimo.santiao`
在 PowerShell 中把你的模拟器 `.app` 安装到刚才启动的云端设备中：

```powershell
cd D:\桌面\work\santiao-anti

# 方式 1：直接向当前运行会话安装本地 .app 目录
revyl device install --app .\resources\ios_sim\SanTiao.app

# 方式 2：若你手里是 .app.tar.gz 压缩包，可先上传固定版本再安装
# revyl build upload --file .\resources\ios_sim\SanTiao.app.tar.gz --pin
```

安装完成后，在浏览器实时画面里你应该能看到三条聊天的 App 图标出现。用命令或直接在网页画面里点开 App：

```powershell
revyl device open-app
```

### 4.4 用 CLI 验证一次截图与点击（确认通道畅通）

```powershell
revyl device screenshot --out .\revyl_first_check.png
```

打开 `D:\桌面\work\santiao-anti\revyl_first_check.png`，如果能清晰看到你 App 的当前界面，说明云端设备 + 装包 + 实时 UI 已经全部打通。

---

## 5. 第五步：安装 `appium-revyl-driver` 并启动本地 Appium Server

> 重要提示：`appium-revyl-driver` 没有发布在公共 npm 仓库，**不要执行 `appium driver install revyl`**，必须按下面步骤从 GitHub 源码安装到本地。

### 5.1 克隆源码并注册到 Appium
打开一个 PowerShell 窗口，逐行执行：

```powershell
mkdir D:\tools -ErrorAction SilentlyContinue
cd D:\tools
git clone https://github.com/RevylAI/appium-revyl-driver.git
cd D:\tools\appium-revyl-driver

# 安装项目依赖（跳过自动脚本）
npm ci --ignore-scripts

# 从本地当前目录注册为 Appium 驱动（注意 Windows PowerShell 必须用 (Get-Location).Path）
npx --no-install appium driver install --source=local (Get-Location).Path
```

验证驱动是否注册成功：

```powershell
npx --no-install appium driver list --installed
```

在输出列表中看到 `revyl`（状态为 installed）即表示成功。

### 5.2 启动本地 Appium Server
在 `D:\tools\appium-revyl-driver` 目录下执行（**执行后不要关闭这个 PowerShell 窗口**）：

```powershell
$env:REVYL_API_KEY = "<你的REVYL_API_KEY>"
npx --no-install appium --address 127.0.0.1 --port 4723
```

看到 `Appium REST http interface listener started on http://127.0.0.1:4723` 即启动完成。

### 5.3 验证 Appium 服务已就绪
**新开第二个 PowerShell 窗口**，执行：

```powershell
curl.exe -s http://127.0.0.1:4723/status
```

返回包含 `"ready":true` 的 JSON 即正常。

---

## 6. 第六步：先跑 1 个最小 Python 冒烟脚本（脱离框架验真）

在接入 `santiao-anti` 之前，先用 20 行独立脚本确认你的 Python + Appium 能操控云端 iOS 模拟器，同时盯着浏览器 Viewer 画面看效果。

在 `D:\桌面\work\santiao-anti` 下新建临时脚本 `test_revyl_smoke.py`：

```python
from appium import webdriver
from appium.options.common import AppiumOptions

SESSION_ID = "<你的SESSION_ID>"  # 替换成第四步拿到的真实 Session ID

options = AppiumOptions()
options.set_capability("platformName", "iOS")
options.set_capability("appium:automationName", "Revyl")
options.set_capability("appium:revylSessionId", SESSION_ID)
options.set_capability("appium:noReset", True)

driver = webdriver.Remote(
    command_executor="http://127.0.0.1:4723",
    options=options,
)

try:
    print("窗口尺寸:", driver.get_window_size())
    driver.save_screenshot("revyl_appium_smoke.png")
    print("截图已保存: revyl_appium_smoke.png")
    source = driver.page_source
    print("控件树长度:", len(source))
finally:
    driver.quit()
```

在第二个 PowerShell 窗口运行：

```powershell
cd D:\桌面\work\santiao-anti
python test_revyl_smoke.py
```

验收标准：
- 控制台打印出窗口尺寸（如 `{'width': 393, 'height': 852}`）和非零控件树长度；
- 当前目录生成 `revyl_appium_smoke.png` 且画面与浏览器 Viewer 一致；
- 没有任何连接超时或驱动报错。

---

## 7. 第七步：接入你的 `santiao-anti` 自动化项目

确认第六步最小脚本跑通后，只需要对你现有项目的 **2 个文件**做最小改动即可让 `santiao-anti` 支持 Revyl，同时**不影响你原有的本地真机 iOS / Android / 鸿蒙配置**。

### 7.1 修改 `config/devices.yaml`（新增一套 `revyl` 设备环境）
打开 `D:\桌面\work\santiao-anti\config\devices.yaml`，在 `devices:` 下（与 `dev:`、`test:` 同级）新增 `revyl:` 节点：

```yaml
  revyl:
    ios_sender:
      platformName: "iOS"
      automationName: "Revyl"
      revylSessionId: "<发送方SESSION_ID>"
      deviceName: "Revyl-iOS-Sender"
      appiumServerUrl: "http://127.0.0.1:4723"

    ios_receiver:
      platformName: "iOS"
      automationName: "Revyl"
      revylSessionId: "<接收方SESSION_ID>"
      deviceName: "Revyl-iOS-Receiver"
      appiumServerUrl: "http://127.0.0.1:4723"
```

### 7.2 修改 `core/driver_ios.py`（放开 Revyl 驱动，跳过本地 WDA 8100 端口）
对照 `D:\桌面\work\santiao-anti\core\driver_ios.py` 的原有代码，调整以下 3 处：

1. **第 35–36 行**：不要把 `appium:automationName` 写死为 `"XCUITest"`，改为按配置决定：

```python
    normalized_caps["platformName"] = "iOS"
    automation_name = str(
        normalized_caps.get("appium:automationName") or "XCUITest"
    ).strip()
    normalized_caps["appium:automationName"] = automation_name
    is_revyl = automation_name.lower() == "revyl"
```

2. **第 51–71 行**：当 `is_revyl` 为 `True` 时，删除从 `ios_app` 继承过来的本地 WDA 字段，并跳过本地 `127.0.0.1:8100` 探活，改用通用 `AppiumOptions` 加载（支持环境变量 `REVYL_SESSION_ID` / `REVYL_SESSION_ID2` 动态传入）：

```python
    if is_revyl:
        for local_wda_key in (
            "appium:webDriverAgentUrl",
            "appium:usePrebuiltWDA",
            "appium:wdaLocalPort",
            "appium:wdaLaunchTimeout",
            "appium:wdaConnectionTimeout",
            "appium:udid",
        ):
            normalized_caps.pop(local_wda_key, None)

        env_revyl_sid = (
            os.environ.get("REVYL_SESSION_ID")
            if "sender" in device_key.lower()
            else os.environ.get("REVYL_SESSION_ID2")
        )
        if env_revyl_sid and env_revyl_sid.strip():
            normalized_caps["appium:revylSessionId"] = env_revyl_sid.strip()

        from appium.options.common import AppiumOptions
        options = AppiumOptions().load_capabilities(normalized_caps)
    else:
        # 保留你原有的本地 WDA 端口联动与 127.0.0.1:wda_port 探活逻辑
        wda_port = int(normalized_caps.get("appium:wdaLocalPort") or 8100)
        normalized_caps["appium:wdaLocalPort"] = wda_port
        if "appium:webDriverAgentUrl" in normalized_caps:
            normalized_caps["appium:webDriverAgentUrl"] = f"http://127.0.0.1:{wda_port}"
        ...
        options = XCUITestOptions().load_capabilities(normalized_caps)
```

3. **第 109–122 行**：仅在 `not is_revyl` 时下发本地 WDA 16.x 专属 `update_settings`（避免每次建连多出一条无意义的警告日志）：

```python
    if not is_revyl:
        try:
            driver.update_settings({
                "waitForIdleTimeout": 0,
                "animationCoolOffTimeout": 0,
                "useFirstMatch": True,
                "snapshotMaxDepth": 30,
                "snapshotMaxChildren": 60,
                "boundElementsByIndex": True,
                "shouldUseCompactResponses": False,
                "elementResponseAttributes": "rect,text",
            })
        except Exception as settings_err:
            logger.warning(f"{LogIcon.WARN} [DriverFactory] 下发 iOS WDA 运行时提速设置失败: {settings_err}")
```

### 7.3 用 `santiao-anti` 跑通第一条真实用例（一边跑一边在浏览器看 UI）

1. 确保第一个 PowerShell 窗口里的本地 Appium Server（`127.0.0.1:4723`）正在运行。
2. 确保浏览器里已经打开了云端 iOS 模拟器的 **Live Viewer URL**（建议放屏幕右半边，PowerShell 放左半边）。
3. 在第二个 PowerShell 窗口运行单条最简单的用例（例如登录或启动检查用例）：

```powershell
cd D:\桌面\work\santiao-anti
$env:REVYL_API_KEY = "<你的REVYL_API_KEY>"
$env:REVYL_SESSION_ID = "<你的SESSION_ID>"

pytest tests/你的单条iOS测试文件.py --env revyl --platform ios -s -v
```

### 7.4 双机互发测试（同时跑 `ios_sender` 和 `ios_receiver`）
Revyl 免费档支持 **2 台并发**，双人聊天用例操作步骤：
1. 执行两次 `revyl device start --platform ios`，拿到两个 Session ID（`SID_1`、`SID_2`）和两个 Viewer URL。
2. 分别往两台设备安装 `SanTiao.app` 并登录不同账号（发送方账号、接收方账号）。
3. 在浏览器并排打开两个 Viewer 页面。
4. 在 PowerShell 传入两个环境变量并运行双机用例：

```powershell
$env:REVYL_SESSION_ID = "<发送方SID_1>"
$env:REVYL_SESSION_ID2 = "<接收方SID_2>"
pytest tests/你的双机聊天测试文件.py --env revyl --platform ios -s -v
```

---

## 8. 第八步：测试结束后立即关闭云端会话（省流量/省分钟数必做）

自动化跑完或下班前，务必执行以下命令释放所有云端设备，否则会一直后台计时扣完你当月的 1,200 分钟免费额度：

```powershell
# 1. 查看所有运行中的云端设备
revyl device list

# 2. 按 Session ID 关闭设备（开了几台就关几台）
revyl device stop --session-id "<你的SESSION_ID>"

# 3. 再次确认列表为空
revyl device list
```

最后回到第一个 PowerShell 窗口，按 `Ctrl + C` 停止本地 Appium Server。

---

## 9. 小白高频踩坑排查清单

| 现象 / 报错 | 原因 | 解决办法 |
| :--- | :--- | :--- |
| `revyl device install` 报架构不兼容 / 无法安装 | 上传了真机 `.ipa` 包而非模拟器 `.app` 包 | 找 iOS 开发用 `-sdk iphonesimulator` 重新打 `.app` 包 |
| `appium driver install revyl` 报 404 / 找不到包 | 该驱动不在 npm 公共源，只能源码安装 | 严格按第 5.1 节 `git clone` 后用 `--source=local (Get-Location).Path` 安装 |
| PowerShell 执行 `npx --no-install appium driver install --source=local "$PWD"` 报错 | bash 与 PowerShell 语法差异导致路径解析异常 | 改用 `(Get-Location).Path` 替代 `"$PWD"` |
| 建连报 `401 Unauthorized` 或鉴权失败 | 启动 Appium 的那个窗口没有设置 `REVYL_API_KEY` | 先在启动 Appium 的窗口设置 `$env:REVYL_API_KEY`，再重启 Appium |
| `santiao-anti` 报错找不到本地 `127.0.0.1:8100` WDA | 未按第 7.2 节修改 `core/driver_ios.py` | 确认 `automationName` 为 `Revyl` 且已移除 `webDriverAgentUrl` 键 |
| 个别 `IOS_CLASS_CHAIN` / `IOS_PREDICATE` 定位器报错不支持 | `appium-revyl-driver` 仅映射了常用 WebDriver 命令子集，与完整 WDA 存在差异 | 用第六步打印的 `driver.page_source` 查看实际节点属性，将不兼容定位器改为标准 `ACCESSIBILITY_ID` 或 `XPATH` |
| 免费分钟数莫名掉得很快 | 跑完脚本忘记关云端 Session | 每次测完运行 `revyl device list` 检查并用 `revyl device stop --session-id` 关闭 |
