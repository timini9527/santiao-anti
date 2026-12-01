# 🍎 Appium iOS (XCUITest) 核心原理、定位语法与 API 参数完整手册

> **定位**：本项目 iOS 自动化测试（Appium 2.x/3.x + XCUITest + `Appium-Python-Client`）的**唯一权威编码与参数参考手册**。  
> **配套环境文档**：Windows 11 真机签名、WDA 拉起与 Appium Server 启动步骤请参见 [Windows11_iOS_WDA部署与落地指南.md](Windows11_iOS_WDA部署与落地指南.md)。

---

## 目录
1. [iOS 自动化核心术语与控件类型对照](#1-ios-自动化核心术语与控件类型对照)
2. [元素定位策略与完整语法手册（核心）](#2-元素定位策略与完整语法手册核心)
   - [2.1 定位优先级总览与 XPath 性能陷阱](#21-定位优先级总览与-xpath-性能陷阱)
   - [2.2 Accessibility ID（首选）](#22-accessibility-id首选)
   - [2.3 iOS Predicate String 完整语法与运算符](#23-ios-predicate-string-完整语法与运算符)
   - [2.4 iOS Class Chain 完整语法（自身过滤 vs 子孙过滤）](#24-ios-class-chain-完整语法自身过滤-vs-子孙过滤)
   - [2.5 容器内相对定位与 XPath 兜底常用写法](#25-容器内相对定位与-xpath-兜底常用写法)
3. [元素基础交互、属性读取与媒体 API](#3-元素基础交互属性读取与媒体-api)
4. [iOS 专属 `mobile:` 扩展命令完整参数表](#4-ios-专属-mobile-扩展命令完整参数表)
   - [4.1 手势与滚轮操作](#41-手势与滚轮操作)
   - [4.2 键盘、物理按键与剪贴板](#42-键盘物理按键与剪贴板)
   - [4.3 App 生命周期、安装与状态码](#43-app-生命周期安装与状态码)
   - [4.4 系统弹窗、锁屏与设备控制](#44-系统弹窗锁屏与设备控制)
   - [4.5 W3C Actions 标准手势（替代已弃用 TouchAction）](#45-w3c-actions-标准手势替代已弃用-touchaction)
5. [XCUITest Capabilities 与运行时 Settings 参数全表](#5-xcuitest-capabilities-与运行时-settings-参数全表)
   - [5.1 常用 Capabilities 参数速查表](#51-常用-capabilities-参数速查表)
   - [5.2 运行时动态调参（`driver.update_settings`）](#52-运行时动态调参driverupdate_settings)
6. [显式等待、稳定性防抖与 IM 专项实战](#6-显式等待稳定性防抖与-im-专项实战)
   - [6.1 常用 `expected_conditions` 条件对照](#61-常用-expected_conditions-条件对照)
   - [6.2 IM（即时通讯）高频业务场景实战](#62-im即时通讯高频业务场景实战)
   - [6.3 最小可运行 Python 连接与定位示例](#63-最小可运行-python-连接与定位示例)
7. [官方文档与进阶资料](#7-官方文档与进阶资料)

---

## 1. iOS 自动化核心术语与控件类型对照

### 1.1 核心术语
| 术语 | 全称/定义 | 对标 Android | 作用与说明 |
| :--- | :--- | :--- | :--- |
| **Bundle ID** | Bundle Identifier | Package Name (包名) | 应用唯一标识（本项目为 `com.baimo.santiao`，系统设置为 `com.apple.Preferences`）。 |
| **XCUIElementType** | XCTest UI 元素类型 | View Class (`android.widget.*`) | iOS 原生控件类型，全部以 `XCUIElementType` 开头。 |
| **WDA** | WebDriverAgent | UiAutomator2 Server | 运行在 iPhone 上的 HTTP 服务，将 W3C WebDriver 指令转换为 Apple XCUITest 调用。 |
| **IPA** | iOS App Store Package | APK | iOS 应用安装包格式。 |
| **usbmuxd** | USB Multiplexor Daemon | ADB Daemon | 负责电脑与 iPhone 之间通过 USB 建立 TCP 端口转发通道的底层守护进程。 |

### 1.2 高频 `XCUIElementType` 控件对照表
| iOS 控件类型 (`type`) | 对标 Android 控件 | 常见界面元素 |
| :--- | :--- | :--- |
| `XCUIElementTypeButton` | `Button` | 普通按钮、图标按钮、导航栏返回键 |
| `XCUIElementTypeStaticText` | `TextView` | 静态文本、消息气泡文字、昵称、时间戳 |
| `XCUIElementTypeTextField` | `EditText` | 单行文本输入框（如账号、搜索框） |
| `XCUIElementTypeSecureTextField` | `EditText (password)` | 密码输入框 |
| `XCUIElementTypeTextView` | `EditText (multiLine)` | 多行输入框（如聊天消息输入区、备注） |
| `XCUIElementTypeSearchField` | `SearchView` | 系统样式搜索栏 |
| `XCUIElementTypeImage` | `ImageView` | 头像、图片消息、图标 |
| `XCUIElementTypeTable` | `ListView` / `RecyclerView` | 纵向列表容器（会话列表、消息列表、设置列表） |
| `XCUIElementTypeCollectionView` | `RecyclerView (Grid)` | 网格容器（表情面板、相册缩略图、群成员头像） |
| `XCUIElementTypeCell` | 列表 Item 容器 | 列表中的单条记录（单条会话、单条消息容器） |
| `XCUIElementTypeScrollView` | `ScrollView` | 通用可滚动容器 |
| `XCUIElementTypeSwitch` | `Switch` / `CheckBox` | 开关控件（`value` 通常为 `"0"` 关 / `"1"` 开） |
| `XCUIElementTypeNavigationBar` | `Toolbar` / `ActionBar` | 顶部导航栏 |
| `XCUIElementTypeTabBar` | `BottomNavigationView` | 底部 Tab 栏（消息/通讯录/发现/我的） |
| `XCUIElementTypeAlert` | `AlertDialog` | 居中弹窗（系统权限框、确认弹窗） |
| `XCUIElementTypeSheet` | `BottomSheetDialog` | 底部弹出菜单（拍照/从相册选择/取消） |
| `XCUIElementTypePickerWheel` | `NumberPicker` | 滚轮选择器（日期、地区选择） |
| `XCUIElementTypeKeyboard` / `Key` | 软键盘 | 系统键盘及键盘上的按键 |
| `XCUIElementTypeWebView` | `WebView` | H5 / 内嵌网页容器 |
| `XCUIElementTypeOther` | `ViewGroup` / `FrameLayout` | 通用布局容器或自定义控件（Flutter/自绘视图常见） |

---

## 2. 元素定位策略与完整语法手册（核心）

### 2.1 定位优先级总览与 XPath 性能陷阱

> 导入方式：`from appium.webdriver.common.appiumby import AppiumBy`

| 优先级 | 定位方式 | `AppiumBy` 常量（标准全大写） | 对应底层协议值 | 性能与适用场景 |
| :---: | :--- | :--- | :--- | :--- |
| **1** | **Accessibility ID** | `AppiumBy.ACCESSIBILITY_ID` | `"accessibility id"` | **最快最稳（绝对首选）**，直连 `accessibilityIdentifier` |
| **2** | **iOS Predicate** | `AppiumBy.IOS_PREDICATE` | `"-ios predicate string"` | **极快**，原生 `NSPredicate` 引擎，支持复杂多条件/模糊/正则 |
| **3** | **iOS Class Chain** | `AppiumBy.IOS_CLASS_CHAIN` | `"-ios class chain"` | **极快**，兼具层级、索引与子元素反查能力 |
| **4** | **Class Name** | `AppiumBy.CLASS_NAME` | `"class name"` | 快，仅适合按控件类型批量查找（如找页面所有按钮） |
| **5** | **XPath** | `AppiumBy.XPATH` | `"xpath"` | **最后兜底**；需序列化整棵 UI 树为 XML，单次耗时常达 2~5 秒 |

> **XPath 避坑原则**：iOS 下严禁高频使用长 XPath 或带 `//*` 的全树 XPath；仅在需要复杂兄弟轴（`following-sibling` / `preceding-sibling`）且无法用 Class Chain `[$...$]` 解决时作为最后兜底。

---

### 2.2 Accessibility ID（首选）
直接映射 iOS 代码中的 `accessibilityIdentifier`（若未设置，部分控件会回退使用 `accessibilityLabel`）。

```python
# 单个元素定位
send_btn = driver.find_element(AppiumBy.ACCESSIBILITY_ID, "Send")

# 批量定位同名控件
items = driver.find_elements(AppiumBy.ACCESSIBILITY_ID, "chat_cell")
```

> **工程最佳实践**：遇到 `XCUIElementTypeOther` 嵌套过深或纯图标无文本的控件，优先推动 iOS 开发在代码中补充 `accessibilityIdentifier`。

---

### 2.3 iOS Predicate String 完整语法与运算符
利用苹果原生 `NSPredicate` 规则进行单节点多条件过滤（**注意**：Predicate 只能筛选单个元素的自身属性，不能表达父子层级关系）。

#### 1) 可用核心属性
| 属性名 | 含义 | 类型 / 示例值 |
| :--- | :--- | :--- |
| `type` | 控件类型 | `'XCUIElementTypeButton'` |
| `name` | `accessibilityIdentifier`（或回退名称） | `'login_submit_btn'` |
| `label` | 界面可见文案（最常用） | `'发送'`、`'通讯录'` |
| `value` | 输入框文本、开关状态、进度值 | `'1'`（开关开）、`'0'`（开关关）、`'输入内容'` |
| `visible` | 元素是否在屏幕上可见 | `1` / `0`（或 `true` / `false`） |
| `enabled` | 元素是否可点击/可用 | `1` / `0`（或 `true` / `false`） |
| `accessible` | 是否为可访问元素 | `1` / `0` |
| `rect` | 坐标结构体（支持 `rect.x`, `rect.y`, `rect.width`, `rect.height`） | `rect.y > 100` |

#### 2) 完整运算符与修饰符表
| 类别 | 运算符 / 修饰符 | 说明与示例 |
| :--- | :--- | :--- |
| **精确比较** | `==`（或 `=`）、`!=`（或 `<>`） | `label == '登录'`、`value != ''` |
| **数值范围** | `>`、`>=`、`<`、`<=`、`BETWEEN` | `rect.y >= 200 AND rect.width > 50` |
| **字符串匹配** | `BEGINSWITH`、`ENDSWITH`、`CONTAINS` | `label BEGINSWITH '三条群聊'`、`label CONTAINS '已读'` |
| **通配符匹配** | `LIKE`（`*` 匹配任意多字符，`?` 匹配单字符） | `label LIKE '*未读消息*'`、`label LIKE '第?条'` |
| **正则匹配** | `MATCHES`（ICU 正则语法） | `label MATCHES '已发送 \\(\\d+s\\)'` |
| **大小写/重音修饰** | `[c]` 忽略大小写、`[d]` 忽略变音、`[cd]` 同时忽略 | `label CONTAINS[c] 'ok'`、`name ==[cd] 'Login'` |
| **逻辑组合** | `AND`（`&&`）、`OR`（`||`）、`NOT`（`!`） | `type == 'XCUIElementTypeButton' AND visible == 1` |
| **集合匹配** | `IN` | `label IN {'允许', '好', '使用App时允许'}` |

#### 3) 高频实战示例
```python
# 1. 多条件精确匹配（可见且可用的按钮）
btn = driver.find_element(
    AppiumBy.IOS_PREDICATE,
    "type == 'XCUIElementTypeButton' AND label == '通讯录' AND enabled == 1 AND visible == 1"
)

# 2. 前缀 / 包含 + 忽略大小写
title = driver.find_element(
    AppiumBy.IOS_PREDICATE,
    "type == 'XCUIElementTypeStaticText' AND label BEGINSWITH[c] '三条群聊'"
)

# 3. 正则匹配动态文案（如 "已发送 (5s)"）
status = driver.find_element(
    AppiumBy.IOS_PREDICATE,
    r"type == 'XCUIElementTypeStaticText' AND label MATCHES '已发送 \(\d+s\)'"
)

# 4. 集合匹配多版本弹窗按钮文案
allow_btn = driver.find_element(
    AppiumBy.IOS_PREDICATE,
    "type == 'XCUIElementTypeButton' AND label IN {'允许', '好', '使用App时允许'}"
)
```

---

### 2.4 iOS Class Chain 完整语法（自身过滤 vs 子孙过滤）
Class Chain 结合了 **路径层级** 与 **Predicate 条件**，速度接近 Accessibility ID，是替代 XPath 的核心方案。

#### 1) 语法规则全表
| 语法符号 | 含义 | 示例 |
| :--- | :--- | :--- |
| `/` | 直接子节点 | `XCUIElementTypeWindow/XCUIElementTypeOther` |
| `**/` | 任意深度的子孙节点 | `**/XCUIElementTypeTable/XCUIElementTypeCell` |
| `[n]` | 正向索引（**从 1 开始**，不是 0） | `**/XCUIElementTypeCell[1]`（第 1 条） |
| `[-n]` | 反向索引（倒数第 n 个） | `**/XCUIElementTypeCell[-1]`（最后 1 条） |
| ``[`predicate`]`` | **过滤当前节点自身属性**（反引号包裹） | ``**/XCUIElementTypeButton[`label == "登录" AND visible == 1`]`` |
| `[$predicate$]` | **按子孙节点反查父节点**（美元符包裹） | `**/XCUIElementTypeCell[$type == "XCUIElementTypeStaticText" AND label CONTAINS "张三"$]` |
| `*` | 匹配任意 `XCUIElementType` | ``**/XCUIElementTypeNavigationBar/*[`label == "返回"`]`` |

> **关键易错点区分**：
> * ``[`...`]`` 判断的是**当前这一层控件自己**的属性；
> * `[$...$]` 判断的是**当前控件内部是否包含符合条件的子孙控件**（常用于先锁定某条包含特定文本的 `Cell`，再点击该 `Cell` 内部的按钮/头像）；
> * **顺序要求**：谓词过滤写在索引之前，例如 ``**/XCUIElementTypeButton[`visible == 1`][1]``。

#### 2) 高频实战示例
```python
# 1. 层级 + 正向索引：取会话列表第 1 行的第 1 个头像
first_avatar = driver.find_element(
    AppiumBy.IOS_CLASS_CHAIN,
    "**/XCUIElementTypeTable/XCUIElementTypeCell[1]/XCUIElementTypeImage[1]"
)

# 2. 反向索引：直接取消息列表最后一条消息里的文本（无需拉取整张列表）
last_msg = driver.find_element(
    AppiumBy.IOS_CLASS_CHAIN,
    "**/XCUIElementTypeTable/XCUIElementTypeCell[-1]/XCUIElementTypeStaticText[-1]"
)

# 3. 自身属性过滤（反引号）：查找 label 为 "请输入消息" 的输入框
input_box = driver.find_element(
    AppiumBy.IOS_CLASS_CHAIN,
    '**/XCUIElementTypeTextField[`label == "请输入消息" OR value == "请输入消息"`]'
)

# 4. 子孙节点反查（美元符）：找到包含文本 "消息免打扰" 的那一行 Cell，再取该行里的开关 Switch
mute_switch = driver.find_element(
    AppiumBy.IOS_CLASS_CHAIN,
    '**/XCUIElementTypeCell[$type == "XCUIElementTypeStaticText" AND label == "消息免打扰"$]/XCUIElementTypeSwitch'
)
```

---

### 2.5 容器内相对定位与 XPath 兜底常用写法

#### 1) 先定位父容器，再在容器内缩小范围查找（强烈推荐）
```python
# 先定位导航栏，再只在该容器内找按钮，大幅提升准确率和速度
nav_bar = driver.find_element(AppiumBy.CLASS_NAME, "XCUIElementTypeNavigationBar")
more_btn = nav_bar.find_element(AppiumBy.IOS_PREDICATE, "type == 'XCUIElementTypeButton' AND label == '更多'")
```

#### 2) XPath 兜底高频写法（仅在其他策略无法满足时使用）
```python
# 查找指定文本后面的紧邻兄弟开关（sibling 轴是 Class Chain 无法直接表达的场景）
el = driver.find_element(
    AppiumBy.XPATH,
    "//XCUIElementTypeStaticText[@label='置顶聊天']/following-sibling::XCUIElementTypeSwitch[1]"
)
```

---

## 3. 元素基础交互、属性读取与媒体 API

### 3.1 基础交互与输入框清空
```python
# 1. 点击
element.click()

# 2. 文本输入
element.send_keys("Hello iOS Automation")

# 3. 清空文本
# 常规方式（部分自定义控件可能无效）
element.clear()

# 稳妥替代方案（点击聚焦后通过删除键或编辑指令清空）
element.click()
current_val = element.get_attribute("value") or ""
if current_val:
    element.send_keys("\b" * len(current_val))
```

### 3.2 元素属性与状态读取方法
| 方法 / 属性 | 返回值示例 | 说明 |
| :--- | :--- | :--- |
| `element.text` | `"发送"` | 获取元素文本（iOS 中一般等价于 `label` 或 `value`） |
| `element.get_attribute("label")` | `"发送"` | 获取控件 `label`（最可靠） |
| `element.get_attribute("name")` | `"send_btn"` | 获取 `accessibilityIdentifier` / 名称 |
| `element.get_attribute("value")` | `"1"` / `"输入文本"` | 获取输入框值或开关状态（`"0"` / `"1"`） |
| `element.get_attribute("visible")` | `"true"` / `"false"` | 字符串布尔值，判断元素是否在当前视口可见 |
| `element.get_attribute("enabled")` | `"true"` / `"false"` | 字符串布尔值，判断控件是否可交互 |
| `element.get_attribute("type")` | `"XCUIElementTypeButton"` | 获取控件类型 |
| `element.is_displayed()` | `True` / `False` | 布尔值，是否可见 |
| `element.is_enabled()` | `True` / `False` | 布尔值，是否可用 |
| `element.is_selected()` | `True` / `False` | 布尔值，是否处于选中态（如 Tab / 单选框） |
| `element.rect` | `{"x": 16, "y": 420, "width": 358, "height": 44}` | 元素逻辑坐标与尺寸（点 pt，非物理像素 px） |
| `element.location` / `element.size` | `{"x": 16, "y": 420}` / `{"width": 358, "height": 44}` | 分别获取左上角坐标与宽高 |
| `element.screenshot("el.png")` | `True` | 仅截取该元素区域的 PNG 图片 |

### 3.3 页面结构、截图、录屏与文件传输
```python
# 1. 获取屏幕逻辑尺寸（单位：点 pt）与当前 UI 树 XML
size = driver.get_window_size()            # {"width": 390, "height": 844}
xml_tree = driver.page_source

# 2. 全屏截图
driver.get_screenshot_as_file("screen.png")

# 3. 真机录屏（排查偶现 Bug 非常有用）
driver.start_recording_screen()
# ... 执行测试操作 ...
raw_b64 = driver.stop_recording_screen()
import base64
with open("case_record.mp4", "wb") as f:
    f.write(base64.b64decode(raw_b64))

# 4. 向被测 App 沙盒推送/拉取文件（格式：@<bundleId>:<容器类型>/<相对路径>）
with open("test.jpg", "rb") as f:
    driver.push_file("@com.baimo.santiao:documents/test.jpg", base64.b64encode(f.read()).decode())
file_b64 = driver.pull_file("@com.baimo.santiao:documents/test.jpg")
```

---

## 4. iOS 专属 `mobile:` 扩展命令完整参数表

在 Appium 2.x/3.x + XCUITest 中，**旧版 `TouchAction` / `MultiAction` 已被彻底废弃**。所有原生高级手势、系统按键、弹窗与应用管理均通过 `driver.execute_script("mobile: <command>", <params>)` 调用。

### 4.1 手势与滚轮操作

| 命令 | 核心参数（`*` 为必选） | 参数说明与典型用法 |
| :--- | :--- | :--- |
| **`mobile: tap`** | `*x`, `*y`, `elementId` | 坐标点击。不传 `elementId` 时为全屏绝对坐标；传入 `elementId` 时坐标相对于该元素左上角。 |
| **`mobile: doubleTap`** | `elementId` 或 (`x`, `y`) | 双击指定元素或坐标（如双击放大图片/点赞）。 |
| **`mobile: touchAndHold`** | `*duration`, `elementId` 或 (`x`, `y`) | 长按。`duration` 单位为**秒**（如 `2.0`），用于长按消息气泡弹出菜单。 |
| **`mobile: swipe`** | `*direction`, `elementId`, `velocity` | 快速轻扫。`direction` 取值 `"up"` / `"down"` / `"left"` / `"right"`；`velocity` 为速度（点/秒，可选）。 |
| **`mobile: scroll`** | `direction` 或 `name` / `predicateString` / `toVisible`, `elementId` | 列表滚动。支持整屏滚动（`direction`），也支持滚到指定子元素可见（`elementId` + `toVisible: True`，或在容器 `elementId` 内按 `predicateString` 滚动查找）。 |
| **`mobile: dragFromToForDuration`** | `*duration`, `*fromX`, `*fromY`, `*toX`, `*toY`, `elementId` | **精准按住并拖拽**。`duration` 为起手按住秒数（`0.0`~`60.0`）；IM 中“按住说话上滑取消”、滑块拖动、精准距离滑动必备。 |
| **`mobile: pinch`** | `*scale`, `*velocity`, `elementId` | 双指捏合缩放。放大：`scale > 1` 且 `velocity > 0`；缩小：`0 < scale < 1` 且 `velocity < 0`。 |
| **`mobile: selectPickerWheelValue`** | `*elementId`, `*order`, `offset` | 滚动 `XCUIElementTypePickerWheel`。`order` 为 `"next"` 或 `"previous"`，`offset` 步长默认 `0.15`。 |

```python
# 1. 滚动到目标元素可见
target = driver.find_element(AppiumBy.ACCESSIBILITY_ID, "TargetUser")
driver.execute_script("mobile: scroll", {"elementId": target.id, "toVisible": True})

# 2. 在列表容器内按 Predicate 一直向下滚直到找到指定文案
table = driver.find_element(AppiumBy.CLASS_NAME, "XCUIElementTypeTable")
driver.execute_script("mobile: scroll", {
    "elementId": table.id,
    "direction": "down",
    "predicateString": "label == '退出登录'"
})

# 3. 长按消息气泡 2 秒
driver.execute_script("mobile: touchAndHold", {"elementId": bubble.id, "duration": 2.0})

# 4. 精准滑动（从屏幕 80% 高度滑到 20% 高度，模拟列表翻页）
w, h = driver.get_window_size()["width"], driver.get_window_size()["height"]
driver.execute_script("mobile: dragFromToForDuration", {
    "duration": 0.1,
    "fromX": w * 0.5, "fromY": h * 0.8,
    "toX": w * 0.5, "toY": h * 0.2,
})

# 5. 双指放大预览图
driver.execute_script("mobile: pinch", {"elementId": img.id, "scale": 2.0, "velocity": 1.5})
```

---

### 4.2 键盘、物理按键与剪贴板

| 命令 | 核心参数 | 说明 |
| :--- | :--- | :--- |
| **`mobile: hideKeyboard`** | `keys`（如 `["Done", "完成", "Return"]`） | 通过点击键盘上的指定按键收起键盘。 |
| **`mobile: pressButton`** | `*name`（`"home"` / `"volumeUp"` / `"volumeDown"`） | 模拟按下物理按键（`home` 可回到桌面）。 |
| **`mobile: setPasteboard`** | `*content`（Base64 字符串）, `encoding` | 写入系统剪贴板；Python 中更推荐直接用内置封装 `driver.set_clipboard_text("文本")`。 |
| **`mobile: getPasteboard`** | `encoding` | 读取系统剪贴板；Python 中直接用 `driver.get_clipboard_text()`。 |

```python
# 回到 iPhone 主屏幕
driver.execute_script("mobile: pressButton", {"name": "home"})

# 剪贴板写入长文本/中文（比逐字 send_keys 快且稳）
driver.set_clipboard_text("这是一段包含 Emoji 🚀 的长测试消息")
print(driver.get_clipboard_text())
```

---

### 4.3 App 生命周期、安装与状态码

| 命令 | 核心参数 | Python 快捷方法 / 返回值 |
| :--- | :--- | :--- |
| **`mobile: launchApp`** | `*bundleId`, `arguments`, `environment` | 冷启动或拉起应用（可传启动参数） |
| **`mobile: activateApp`** | `*bundleId` | 等价于 `driver.activate_app("com.baimo.santiao")`，切至前台 |
| **`mobile: terminateApp`** | `*bundleId` | 等价于 `driver.terminate_app("com.baimo.santiao")`，强杀进程 |
| **`mobile: queryAppState`** | `*bundleId` | 等价于 `driver.query_app_state("com.baimo.santiao")`，返回整数状态码 |
| **`mobile: installApp`** | `*app`（`.ipa` / `.app` 路径） | 安装应用 |
| **`mobile: removeApp`** | `*bundleId` | 卸载应用 |
| **`mobile: isAppInstalled`** | `*bundleId` | 返回 `True` / `False` |

> **`queryAppState` 返回值含义**：
> * `0`：未安装 (`NOT_INSTALLED`)
> * `1`：未运行 (`NOT_RUNNING`)
> * `2`：后台挂起 (`RUNNING_IN_BACKGROUND_SUSPENDED`)
> * `3`：后台运行 (`RUNNING_IN_BACKGROUND`)
> * `4`：前台运行 (`RUNNING_IN_FOREGROUND`)

---

### 4.4 系统弹窗、锁屏与设备控制

| 命令 | 核心参数 | 说明与示例 |
| :--- | :--- | :--- |
| **`mobile: alert`** | `*action` (`"accept"` / `"dismiss"` / `"getButtons"`), `buttonLabel` | 处理系统弹窗；传 `buttonLabel` 可精确点指定按钮（如 `"使用App时允许"`），传 `"getButtons"` 可返回所有按钮名称列表。 |
| **`mobile: lock`** | `seconds`（可选） | 锁屏（传入秒数则到期后自动唤醒）。 |
| **`mobile: unlock`** | 无 | 解锁设备（仅限无密码设备或已配置解锁）。 |
| **`mobile: isLocked`** | 无 | 返回设备当前是否锁屏（`True` / `False`）。 |

```python
# 查询当前系统弹窗的所有按钮名称
buttons = driver.execute_script("mobile: alert", {"action": "getButtons"})

# 精确点击“使用App时允许”
driver.execute_script("mobile: alert", {"action": "accept", "buttonLabel": "使用App时允许"})
```

---

### 4.5 W3C Actions 标准手势（替代已弃用 TouchAction）
当需要**自定义多段轨迹、控制按压停顿时长、兼容 Android/iOS 跨端统一封装**时，使用 W3C `ActionChains` + `PointerInput`：

```python
from selenium.webdriver.common.action_chains import ActionChains
from selenium.webdriver.common.actions import interaction
from selenium.webdriver.common.actions.action_builder import ActionBuilder
from selenium.webdriver.common.actions.pointer_input import PointerInput

def w3c_swipe(driver, start_x: int, start_y: int, end_x: int, end_y: int, hold_sec: float = 0.0, duration_ms: int = 300):
    actions = ActionChains(driver)
    finger = PointerInput(interaction.POINTER_TOUCH, "finger")
    actions.w3c_actions = ActionBuilder(driver, mouse=finger)
    actions.w3c_actions.pointer_action.move_to_location(start_x, start_y)
    actions.w3c_actions.pointer_action.pointer_down()
    if hold_sec > 0:
        actions.w3c_actions.pointer_action.pause(hold_sec)
    actions.w3c_actions.pointer_action.move_to_location(end_x, end_y)
    actions.w3c_actions.pointer_action.release()
    actions.perform()
```

---

## 5. XCUITest Capabilities 与运行时 Settings 参数全表

### 5.1 常用 Capabilities 参数速查表
Appium 2.x/3.x 遵循 W3C 规范，除 `platformName` 外，其余扩展参数**必须**带 `appium:` 前缀（或使用 `XCUITestOptions`）。

| 分类 | 参数名 | 类型 | 推荐值 / 示例 | 作用说明 |
| :--- | :--- | :---: | :--- | :--- |
| **核心连接** | `platformName` | `str` | `"iOS"` | 目标平台（无需 `appium:` 前缀） |
| | `appium:automationName` | `str` | `"XCUITest"` | iOS 驱动名 |
| | `appium:udid` | `str` | `"00008101-..."` | 真机或模拟器 UDID（Windows 模式必填） |
| | `appium:bundleId` | `str` | `"com.baimo.santiao"` | 被测 App 的 Bundle ID |
| | `appium:webDriverAgentUrl` | `str` | `"http://127.0.0.1:8100"` | **Windows 核心参数**：直连已拉起的 WDA，跳过 Xcode 编译 |
| | `appium:wdaLocalPort` | `int` | `8100` / `8101` | 多机并行时为每台 iPhone 分配独立端口防冲突 |
| **应用状态** | `appium:noReset` | `bool` | `True` | 会话启动/结束时不清除 App 登录态与本地数据 |
| | `appium:fullReset` | `bool` | `False` | 设为 `True` 会卸载重装 App（一般关闭） |
| | `appium:forceAppLaunch` | `bool` | `True` | 会话启动时若 App 已在运行则强杀后冷启动 |
| | `appium:shouldTerminateApp` | `bool` | `False` | `driver.quit()` 时是否顺带终止被测 App |
| **性能加速** | `appium:waitForIdleTimeout` | `float` | `0` | **IM 必备**：设为 `0` 跳过 UI 动画/心跳空闲等待，避免每步卡顿 |
| | `appium:snapshotMaxDepth` | `int` | `50` | 限制 UI 树最大解析深度（默认 50，页面卡顿可调低至 30~40） |
| | `appium:maxTypingFrequency` | `int` | `60` | 键入速度（字符/秒，默认 60；若输错漏字可降为 20~30） |
| | `appium:simpleIsVisibleCheck` | `bool` | `True` | 简化可见性检测算法，复杂列表页提速明显 |
| | `appium:shouldUseCompactResponses` | `bool` | `True` | 仅返回精简属性，显著缩小 WDA 通信体积 |
| **弹窗与超时** | `appium:autoAcceptAlerts` | `bool` | `True` | 自动点击所有 iOS 系统权限弹窗的“允许”按钮 |
| | `appium:autoDismissAlerts` | `bool` | `False` | 自动拒绝系统弹窗（与 `autoAcceptAlerts` 二选一） |
| | `appium:newCommandTimeout` | `int` | `300` | 客户端无新指令的最大保活秒数（默认 60 秒，调试建议设 300） |
| | `appium:wdaConnectionTimeout` | `int` | `240000` | WDA HTTP 请求超时（毫秒），防止大页面解析误判超时 |

---

### 5.2 运行时动态调参（`driver.update_settings`）
无需重启 Session，测试执行过程中随时动态修改 WDA 行为，特别适合在**聊天动画页**临时提速或**深度嵌套页**临时放宽深度：

```python
# 进入高频消息聊天页前：关闭空闲等待与动画冷却
driver.update_settings({
    "waitForIdleTimeout": 0,           # 不等 UI 空闲
    "animationCoolOffTimeout": 0,      # 不等动画冷却
    "snapshotMaxDepth": 50,            # UI 树最大深度
    "shouldUseCompactResponses": True, # 精简响应
    "includeNonModalElements": True,   # 包含悬浮窗/Toast 等非模态元素
})

# 查询当前所有已生效的 Settings
print(driver.get_settings())
```

---

## 6. 显式等待、稳定性防抖与 IM 专项实战

### 6.1 常用 `expected_conditions` 条件对照
严禁使用 `time.sleep()` 死等，统一通过 `WebDriverWait` 配合 `EC` 实现确定性等待：

| `EC` 条件 | 含义与适用场景 |
| :--- | :--- |
| `EC.presence_of_element_located(locator)` | 元素出现在 UI 树中即可（**最快**，不校验是否在屏幕可见区域） |
| `EC.visibility_of_element_located(locator)` | 元素存在且 `visible == true`（适合断言弹窗、消息气泡已展示） |
| `EC.element_to_be_clickable(locator)` | 元素可见且 `enabled == true`（适合提交/登录/发送按钮点击前等待） |
| `EC.invisibility_of_element_located(locator)` | 等待元素消失（适合等待 Loading 菊花、发送中进度条、弹窗关闭） |
| `EC.presence_of_all_elements_located(locator)` | 至少出现 1 个匹配元素时返回列表（适合消息流/列表加载校验） |

```python
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

wait = WebDriverWait(driver, timeout=10, poll_frequency=0.3)

# 等待联系人出现并可点击
contact = wait.until(EC.element_to_be_clickable((AppiumBy.ACCESSIBILITY_ID, "张三")))
contact.click()

# 等待 Loading 消失
wait.until(EC.invisibility_of_element_located((AppiumBy.IOS_PREDICATE, "label == '加载中...'")))
```

---

### 6.2 IM（即时通讯）高频业务场景实战

#### 1) 键盘弹出遮挡与收起
```python
# 方式 A：通过 mobile: hideKeyboard 点击键盘右下角按钮
driver.execute_script("mobile: hideKeyboard", {"keys": ["Done", "完成", "Return", "收起"]})

# 方式 B：点击聊天空白背景区域使输入框失焦
driver.find_element(AppiumBy.ACCESSIBILITY_ID, "ChatBackground").click()
```

#### 2) 精准捕获最新一条消息气泡
```python
# 推荐：直接用 Class Chain 倒数索引 [-1]，避免拉取全量历史消息
last_msg = driver.find_element(
    AppiumBy.IOS_CLASS_CHAIN,
    "**/XCUIElementTypeTable/XCUIElementTypeCell[-1]/XCUIElementTypeStaticText[-1]"
)
assert "测试消息" in (last_msg.get_attribute("label") or "")
```

#### 3) 语音“按住说话 $\rightarrow$ 上滑取消”
```python
voice_btn = driver.find_element(AppiumBy.IOS_PREDICATE, "label == '按住 说话'")
r = voice_btn.rect
cx, cy = r["x"] + r["width"] / 2, r["y"] + r["height"] / 2
# 按住 1.5 秒后向上拖动 180pt 松手取消
driver.execute_script("mobile: dragFromToForDuration", {
    "duration": 1.5,
    "fromX": cx, "fromY": cy,
    "toX": cx, "toY": cy - 180,
})
```

#### 4) 混合应用 WebView 上下文切换（H5 活动页/内嵌网页）
```python
contexts = driver.contexts
print("可用上下文:", contexts)  # 示例: ['NATIVE_APP', 'WEBVIEW_com.baimo.santiao']

# 切入 WebView 执行标准 CSS/Web 定位
webview_ctx = next(c for c in contexts if c.startswith("WEBVIEW"))
driver.switch_to.context(webview_ctx)
# ... 执行 H5 操作 ...

# 操作完务必切回原生环境
driver.switch_to.context("NATIVE_APP")
```

#### 5) WDA 异常防抖建议
* 在 Capabilities 中固定开启 `"appium:waitForIdleTimeout": 0`，避免 IM 心跳/红点动画拖慢用例。
* 在 `pytest` 中配合 `pytest-rerunfailures` 处理偶发 WDA 断连重试，并在 Fixture 的 `teardown` 中确保 `driver.quit()` 正常释放会话。

---

### 6.3 最小可运行 Python 连接与定位示例
按 [Windows11_iOS_WDA部署与落地指南.md](Windows11_iOS_WDA部署与落地指南.md) 启动本地 WDA（`8100` 端口）与 Appium Server（`4723` 端口）后，直接运行以下脚本验证：

```python
from appium import webdriver
from appium.options.ios import XCUITestOptions
from appium.webdriver.common.appiumby import AppiumBy
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC

caps = {
    "platformName": "iOS",
    "appium:automationName": "XCUITest",
    "appium:udid": "你的iPhoneUDID",
    "appium:bundleId": "com.baimo.santiao",
    "appium:noReset": True,
    "appium:webDriverAgentUrl": "http://127.0.0.1:8100",
    "appium:waitForIdleTimeout": 0,
    "appium:autoAcceptAlerts": True,
}

driver = webdriver.Remote(
    "http://127.0.0.1:4723",
    options=XCUITestOptions().load_capabilities(caps),
)
try:
    print("当前窗口尺寸:", driver.get_window_size())
    print("App 运行状态码:", driver.query_app_state("com.baimo.santiao"))
    wait = WebDriverWait(driver, 10)
    # 示例：按 Predicate 查找“消息”Tab
    tab = wait.until(EC.visibility_of_element_located((
        AppiumBy.IOS_PREDICATE,
        "type == 'XCUIElementTypeButton' AND label == '消息'"
    )))
    print("找到元素:", tab.get_attribute("label"), tab.rect)
finally:
    driver.quit()
```

---

## 7. 官方文档与进阶资料
1. **Appium 2.x/3.x 官方文档**：[Appium Documentation](https://appium.io/docs/en/latest/)
2. **XCUITest Driver 完整参考**：
   * [Locator Strategies（定位策略）](https://appium.github.io/appium-xcuitest-driver/latest/reference/locator-strategies/)
   * [Capabilities（启动参数全集）](https://appium.github.io/appium-xcuitest-driver/latest/reference/capabilities/)
   * [Execute Methods（全部 `mobile:` 命令与参数）](https://appium.github.io/appium-xcuitest-driver/latest/reference/execute-methods/)
   * [Settings API（运行时动态调参）](https://appium.github.io/appium-xcuitest-driver/latest/reference/settings/)
3. **Apple 官方 NSPredicate 语法规范**：[Apple Predicate Programming Guide](https://developer.apple.com/library/archive/documentation/Cocoa/Conceptual/Predicates/AdditionalChapters/Introduction.html)
4. **Appium Python Client 仓库**：[appium/python-client](https://github.com/appium/python-client)
5. **WebDriverAgent 仓库**：[appium/WebDriverAgent](https://github.com/appium/WebDriverAgent)
