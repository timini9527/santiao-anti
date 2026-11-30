# Python 3.13+ 核心语法、内置函数与反射参考

> 兼容基线：Python 3.13  
> 版本补充：Python 3.14  
> 更新时间：2026-11-30

## 目录

1. [文档范围与约定](#1-文档范围与约定)
2. [词法结构与字面量](#2-词法结构与字面量)
3. [表达式、容器显示与运算符](#3-表达式容器显示与运算符)
4. [简单语句](#4-简单语句)
5. [复合语句](#5-复合语句)
6. [函数、作用域、装饰器与泛型语法](#6-函数作用域装饰器与泛型语法)
7. [类、继承、描述符与数据模型](#7-类继承描述符与数据模型)
8. [属性反射与动态访问](#8-属性反射与动态访问)
9. [模块与导入系统语法](#9-模块与导入系统语法)
10. [全部 71 个内置函数、构造器与装饰器](#10-全部-71-个内置函数构造器与装饰器)
11. [Python 3.13 与 3.14 核心差异总览](#11-python-313-与-314-核心差异总览)
12. [工程安全铁律与常见错误速查](#12-工程安全铁律与常见错误速查)
13. [内置与标准库装饰器及配套工具](#13-内置与标准库装饰器及配套工具)
14. [文档集拆分建议](#14-文档集拆分建议)

## 1. 文档范围与约定

### 1.1 文档边界

本文件严格区分三个容易混淆的范围，作为核心语言层面的完整参考：

1. **Python 语言语法**：词法与字面量（含 f-string 与 3.14 t-string）、表达式与运算符、简单语句、复合语句、函数与作用域、类与描述符、异常与上下文管理、异步语法、模式匹配、泛型参数语法与导入系统。
2. **Python 内置对象**：官方 Built-in Functions 索引中的全部 **71 个** 函数、类型构造器与装饰器。
3. **反射与动态属性**：`getattr()`、`setattr()`、`delattr()`、`hasattr()`、`dir()`、`vars()`、描述符协议与属性查找机制。

本文件**不等同于**内置类型方法手册或整个标准库参考。`str.replace()`、`dict.get()`、`pathlib.Path`、`asyncio` 等属于内置类型方法或标准库 API，应另行维护。

官方权威参考：

- [Python 3.13 语言参考](https://docs.python.org/3.13/reference/index.html) / [Python 3.14 语言参考](https://docs.python.org/3.14/reference/index.html)
- [Python 3.13 完整 PEG 文法](https://docs.python.org/3.13/reference/grammar.html) / [Python 3.14 完整 PEG 文法](https://docs.python.org/3.14/reference/grammar.html)
- [Python 3.13 内置函数](https://docs.python.org/3.13/library/functions.html) / [Python 3.14 内置函数](https://docs.python.org/3.14/library/functions.html)
- [What's New in Python 3.13](https://docs.python.org/3.13/whatsnew/3.13.html) / [What's New in Python 3.14](https://docs.python.org/3.14/whatsnew/3.14.html)

Python 3.13+ 不是一个固定版本号。本文以 3.13 作为最低兼容基线，并将 3.14 新增与变更能力明确标注；使用 3.15 或更高版本时，应核对对应版本的 What's New 文档。

### 1.2 函数签名记法约定

本文在内置函数与语法说明中采用官方签名记法：

| 记号 | 含义 |
|---|---|
| `/` | 左侧参数只能按位置传递（positional-only） |
| `*` | 右侧参数只能按关键字传递（keyword-only） |
| `*args` | 收集多余的位置参数，结果为 `tuple` |
| `**kwargs` | 收集多余的关键字参数，结果为 `dict` |
| `name=value` | 带默认值的可选参数 |
| `[param]` | 文档记法中表示可选参数（部分 C 实现函数不支持关键字传参） |
| `-> T` | 返回值类型注解，默认不执行运行时类型检查 |

---

## 2. 词法结构与字面量

### 2.1 缩进、物理行、逻辑行与注释

Python 使用缩进划分代码块，工程中统一使用 4 个空格，不要混用 Tab 与空格：

~~~python
if condition:
    do_something()
    do_another_thing()
~~~

- **隐式续行（推荐）**：圆括号 `()`、方括号 `[]`、花括号 `{}` 内部自动跨多行，无需反斜杠。
- **显式续行**：行末使用 `\` 连接物理行（`\` 后不能有任何空格或注释），仅在无法使用括号的场景使用。
- **分号 `;`**：可在同一物理行分隔多个简单语句（如 `a = 1; b = 2`），工程代码通常不推荐。
- **注释与文档字符串**：`#` 引导单行注释；模块、类、函数体首条独立字符串字面量会绑定为 `__doc__`。
- **源码编码**：默认 UTF-8；如需声明其他编码，必须在文件第一或第二行写入 `# -*- coding: <encoding> -*-`。

~~~python
result = calculate(
    first_argument,
    second_argument,
    third_argument,
)
~~~

### 2.2 关键字与软关键字

Python 3.13 / 3.14 共有 **35 个保留关键字**（不可用作标识符）：

~~~text
False    None     True     and      as       assert   async    await
break    class    continue def      del      elif     else     except
finally  for      from     global   if       import   in       is
lambda   nonlocal not      or       pass     raise    return   try
while    with     yield
~~~

**4 个软关键字**（仅在特定语法上下文中作为关键字，其他位置仍可作普通变量名）：

~~~text
match    case    _    type
~~~

- `match`、`case`、`_` 在模式匹配语句中具有特殊语法含义。
- `type` 在 Python 3.12+ 类型别名语句（`type Alias = ...`）中具有特殊语法含义。

### 2.3 标识符

~~~python
name
user_name
_private
value2
~~~

标识符区分大小写，不能以数字开头，不能与保留关键字同名。Python 3 允许使用合法的 Unicode 字母字符（解析前按 NFKC 规范化），但工程代码建议使用 ASCII 蛇形命名。

### 2.4 数值、布尔、内置常量与字面量

Python 核心内置常量共 6 个：`None`、`True`、`False`、`Ellipsis`（字面量 `...`）、`NotImplemented`（运算符协议回退标记）、`__debug__`（常规运行为 `True`，`python -O` 下为 `False`，不可赋值）。

~~~python
none_value = None
enabled = True
disabled = False
ellipsis_value = ...          # 等价于内置常量 Ellipsis

# 整数：支持下划线分组（不能连续、不能位于首尾或紧邻进制前缀后）
decimal_num = 1_000_000
binary_num = 0b1010_0101
octal_num = 0o755
hex_num = 0xFF_EC

# 浮点数：支持小数点简写与科学计数法
pi = 3.14
half = .5
whole = 5.
sci = 1.5e-4

# 虚数字面量（复数由实数与虚数字面量运算构成）
imag_unit = 3j
complex_num = 2 + 3j
~~~

### 2.5 字符串、字节串、前缀与转义序列

~~~python
single = 'hello'
double = "hello"
multiline = """第一行
第二行"""

# 相邻字符串字面量会在编译期自动拼接（列表/元组中漏写逗号常导致隐蔽 Bug）
joined = (
    "https://example.com"
    "/api/v1/users"
)

raw_path = r"C:\users\name"   # 原始字符串：反斜杠不转义，但不能以单个反斜杠结尾（r"C:\" 是语法错误）
raw_bytes = rb"\n\t"
byte_data = b"ABC"
~~~

合法的字符串/字节串前缀（大小写不敏感，双前缀顺序可互换）：

| 前缀 | 含义 |
|---|---|
| `u` | 普通 Unicode 字符串（Python 2 遗留兼容前缀） |
| `r` | 原始字符串（不处理反斜杠转义） |
| `b` / `rb` / `br` | 字节串 / 原始字节串（`bytes`） |
| `f` / `rf` / `fr` | 格式化字符串字面量（f-string） |
| `t` / `rt` / `tr` | **Python 3.14+** 模板字符串字面量（t-string） |

常用转义序列速查（Python 3.12+ 对非原始字符串中的无效转义如 `"\d"`、`"\s"` 会发出 `SyntaxWarning`，正则与 Windows 路径务必使用 `r"..."`）：

| 转义序列 | 含义 | 说明 |
|---|---|---|
| `\\`、`\'`、`\"` | 反斜杠、单引号、双引号 | 普通字符串与字节串均有效 |
| `\n`、`\r`、`\t` | 换行、回车、水平制表符 | 控制字符 |
| `\a`、`\b`、`\f`、`\v` | 响铃、退格、换页、垂直制表符 | 控制字符 |
| `\` + 换行 | 忽略行尾换行符 | 字符串内续行 |
| `\ooo`、`\xhh` | 八进制（最多 3 位）/ 十六进制（2 位）字节或码点 | `bytes` 与 `str` 均支持 |
| `\uxxxx`、`\Uxxxxxxxx` | 16 位 / 32 位十六进制 Unicode 字符 | 仅 `str` 支持 |
| `\N{name}` | Unicode 官方名称字符（如 `"\N{GREEK SMALL LETTER PI}"`） | 仅 `str` 支持 |

### 2.6 f-string 完整语法与格式规范迷你语言（含 Python 3.12+ PEP 701）

f-string 的一般插值形式为 `{expression [=] [!conversion] [:format_spec]}`：

~~~python
name = "Alice"
score = 98.456
width = 10
prec = 2

# 1. 转换标志：!s -> str()，!r -> repr()，!a -> ascii()
f"{name!r}"                    # "'Alice'"

# 2. 格式说明符：对齐、宽度、千位分隔、精度、动态嵌套参数
f"{score:>8.2f}"               # '   98.46'
f"{1_234_567:,}"               # '1,234,567'
f"{score:{width}.{prec}f}"     # '     98.46'

# 3. 调试语法：保留原始表达式文本与值（默认使用 !r，指定格式时改用 !s）
f"{name=}, {score=:.1f}"       # "name='Alice', score=98.5"

# 4. Python 3.12+ (PEP 701) 完整放开：引号复用、反斜杠、注释、多行与任意嵌套
user = {"name": "Bob"}
f"用户：{user["name"]}"
f"换行：{"\n".join(["a", "b"])}"
f"{
    user["name"].upper()  # 允许注释与换行
}"
~~~

标准格式规范迷你语言（适用于 f-string 与 `format()`）：

~~~text
[[fill]align][sign][z][#][0][width][grouping_option][.precision][type]
~~~

| 组成部分 | 可选值与作用 |
|---|---|
| `align` | `<` 左对齐、`>` 右对齐、`^` 居中、`=` 符号后填充（数值） |
| `sign` | `+` 正负数均显示符号、`-` 仅负数显示（默认）、空格正数前留空 |
| `z` | Python 3.11+：将舍入后的 `-0.0` 规整为正零 `0.0` |
| `#` | 替代形式（如整数加 `0b`/`0o`/`0x` 前缀、浮点强制保留小数点） |
| `0` / `width` | 最小总宽度；前导 `0` 表示用零补齐（等价于 `0=`） |
| `grouping_option` | `,` 或 `_` 作为千位/进制分组分隔符 |
| `.precision` | 浮点数小数位或有效数字位数；字符串为最大截断长度 |
| `type` | `s` 字符串；`d`/`b`/`o`/`x`/`X`/`c` 整数；`f`/`e`/`E`/`g`/`%` 浮点 |

### 2.7 t-string 模板字符串（Python 3.14+ PEP 750）

Python 3.14 新增 `t"..."` / `rt"..."` 模板字符串字面量。它与 f-string 语法几乎一致，但**不会立即求值为 `str`**，而是返回一个 `string.templatelib.Template` 实例，保留静态文本片段与插值元信息（`value`、`expression`、`conversion`、`format_spec`），专门用于防注入场景（SQL、HTML、Shell 模板处理）：

~~~python
import html
from string.templatelib import Interpolation, Template


def render_html(template: Template) -> str:
    parts: list[str] = []
    for item in template:
        if isinstance(item, Interpolation):
            parts.append(html.escape(str(item.value)))
        else:
            parts.append(item)
    return "".join(parts)


user_input = "<script>alert(1)</script>"
safe_markup = render_html(t"<p>{user_input}</p>")
# "<p>&lt;script&gt;alert(1)&lt;/script&gt;</p>"
~~~

不能直接把 `Template` 当作 `str` 使用（例如拼接字符串或传给仅接收 `str` 的 API），必须通过处理器函数显式消费；两个 `Template` 可用 `+` 拼接为一个新的 `Template`。

---

## 3. 表达式、容器显示与运算符

### 3.1 容器显示与字面量解包

~~~python
empty_list: list[int] = []
empty_tuple: tuple[()] = ()
single_tuple = (42,)           # 单元素元组必须带逗号，(42) 只是括号表达式
empty_dict: dict[str, int] = {}
empty_set: set[int] = set()    # {} 是空字典，不是空集合

items = [1, 2, 3]
point = (10, 20)
mapping = {"name": "Alice"}
roles = {"admin", "user"}
~~~

容器内解包（`*` 展开可迭代对象，`**` 展开映射；后面同名键覆盖前面）：

~~~python
left = [1, 2]
right = [3, 4]
combined = [*left, 0, *right]           # [1, 2, 0, 3, 4]
merged_set = {*left, *right}            # {1, 2, 3, 4}

base = {"name": "Alice", "age": 20}
override = {"age": 30}
result = {**base, **override}           # {'name': 'Alice', 'age': 30}
~~~

### 3.2 下标与切片语法

切片形式为 `obj[start:stop]` 或 `obj[start:stop:step]`，底层构造 `slice(start, stop, step)` 传给 `__getitem__` / `__setitem__` / `__delitem__`：

~~~python
nums = [0, 1, 2, 3, 4, 5]

nums[1:4]                      # [1, 2, 3]（左闭右开）
nums[::2]                      # [0, 2, 4]
nums[::-1]                     # [5, 4, 3, 2, 1, 0]（反转拷贝）

# 切片赋值与删除（仅限可变序列）
nums[1:3] = [10, 20, 30]       # 可不等长替换
del nums[::2]                  # 按步长删除元素

# 多维下标与 Ellipsis（obj[a, b] 等价于传入元组 (a, b) 给 __getitem__）
# slice_view = matrix[:, 1:3, ...]

# Python 3.11+（PEP 646）：下标内支持星号解包
# item = tensor[0, *extra_indices]
# GenericAlias 示例：tuple[int, *tuple[str, ...]]
~~~

### 3.3 推导式与生成器表达式

Python 提供四种推导结构，均支持多重 `for` 循环（从左到右按外层到内层顺序执行）与可选 `if` 过滤：

~~~python
# 1. 列表推导式
squares = [n * n for n in range(10) if n % 2 == 0]

# 2. 集合推导式
unique_lengths = {len(name) for name in names}

# 3. 字典推导式
name_to_len = {name: len(name) for name in names}

# 4. 生成器表达式（惰性求值，作为函数唯一参数时可省略外层括号）
total = sum(n * n for n in range(10))

# 多层循环（等价于外层 for row in matrix，内层 for cell in row）
flattened = [cell for row in matrix for cell in row if cell > 0]
~~~

异步推导式（可在 `async def` 内使用，PEP 530）：

~~~python
# 异步迭代推导式
messages = [msg async for msg in message_stream if msg]

# 普通迭代配合 await 表达式
results = [await fetch(url) for url in urls]
~~~

**作用域注意点**：推导式的迭代变量拥有独立作用域，不会污染外层同名变量；但推导式内部使用海象运算符 `:=` 绑定的名称会**写入外层作用域**（不能对迭代变量本身使用 `:=`）。

### 3.4 运算符分类

- **算术运算符**：`+`、`-`、`*`、`/`、`//`（向下取整除）、`%`、`**`（幂）、`@`（矩阵乘法）
- **比较运算符**：`<`、`<=`、`>`、`>=`、`==`、`!=`、`is`、`is not`、`in`、`not in`
- **布尔运算符**：`not`、`and`、`or`
- **位运算符**：`&`、`|`、`^`、`~`、`<<`、`>>`

`and` 和 `or` 遵循短路求值并**返回决定结果的原始操作数**（不强制转换为 `bool`）：

~~~python
value = configured_value or default_value
~~~

运算符 `|` 在现代 Python 中承载四种核心语义：

~~~python
0b1010 | 0b0101                # 1. 整数按位或 -> 15
{1, 2} | {2, 3}                # 2. 集合并集 -> {1, 2, 3}
{"a": 1} | {"a": 2, "b": 3}    # 3. 字典合并（Python 3.9+ PEP 584）-> {'a': 2, 'b': 3}
int | str | None               # 4. 联合类型对象（Python 3.10+ PEP 604，可用于注解与 isinstance）
~~~

### 3.5 比较链

~~~python
0 <= value < 100
~~~

等价于 `(0 <= value) and (value < 100)`，且中间表达式 `value` **只求值一次**，支持任意比较运算符组合（如 `a < b == c is not None`）。

### 3.6 条件表达式

~~~python
label = "adult" if age >= 18 else "minor"
~~~

条件表达式是惰性求值的：条件为真时不会计算 `else` 分支。

### 3.7 赋值表达式（`:=`）

~~~python
if (match := pattern.search(text)) is not None:
    print(match.group())

while chunk := stream.read(4096):
    process(chunk)
~~~

使用限制与常见坑点：

- 优先级极低，作为子表达式时通常必须加括号。
- 左侧只能是单个标识符，不支持属性（`obj.x := 1`）、下标（`a[0] := 1`）或解包目标。
- 不能用作无括号顶层语句；在 **f-string 中必须加括号**（`f"{(x := 10)}"`），否则 `:` 会被解析为格式说明符起始符。

### 3.8 `lambda` 表达式

~~~python
users.sort(key=lambda user: user.age)
~~~

`lambda` 支持与 `def` 相同的完整参数语法（包括 `/`、`*`、`*args`、`**kwargs`），但函数体只能是单个表达式，不能包含语句或类型注解。复杂逻辑应使用 `def`。

### 3.9 运算符优先级、结合性与求值顺序

从高到低排列（同一行优先级相同，除特殊注明外均为左结合）：

| 优先级 | 运算符 / 构造 | 结合性 / 说明 |
|---|---|---|
| 1（最高） | `(...)`、`[...]`、`{...}`、推导式 | 分组与容器显示 |
| 2 | `x[i]`、`x[a:b]`、`x(...)`、`x.attr` | 下标、切片、调用、属性 |
| 3 | `await x` | 等待表达式 |
| 4 | `**` | **右结合**（`2 ** 3 ** 2 == 512`） |
| 5 | `+x`、`-x`、`~x` | 一元运算（注意 `**` 右侧的一元运算优先于 `**`） |
| 6 | `*`、`@`、`/`、`//`、`%` | 乘除、矩阵乘、取模 |
| 7 | `+`、`-` | 加减 |
| 8 | `<<`、`>>` | 移位 |
| 9 | `&` | 按位与 |
| 10 | `^` | 按位异或 |
| 11 | `\|` | 按位或（也是联合类型与字典合并运算符） |
| 12 | `<`、`<=`、`>`、`>=`、`!=`、`==`、`in`、`not in`、`is`、`is not` | 比较（支持链式比较） |
| 13 | `not x` | 逻辑非 |
| 14 | `and` | 逻辑与 |
| 15 | `or` | 逻辑或 |
| 16 | `a if cond else b` | 条件表达式（右结合） |
| 17 | `lambda` | 匿名函数 |
| 18 | `:=` | 赋值表达式 |
| 19（最低） | `yield`、`yield from` | 生成器表达式（作子表达式时须加括号） |

`**` 与一元负号的经典差异：

~~~python
-2 ** 2        # -4，等价于 -(2 ** 2)
(-2) ** 2      # 4
2 ** -3        # 0.125，等价于 2 ** (-3)
2 ** 3 ** 2    # 512，等价于 2 ** (3 ** 2)
~~~

**表达式求值顺序**：Python 严格按**从左到右**求值子表达式（包括函数调用实参、容器字面量、字典键先于值），但**赋值语句先求值右侧表达式，再从左到右求值并绑定左侧目标**（如 `expr3, expr4 = expr1, expr2` 求值顺序为 `1 → 2 → 3 → 4`）。

---

## 4. 简单语句

### 4.1 表达式语句

任何独立表达式都是一条合法简单语句，最常见于函数调用、占位省略号 `...` 以及文档字符串。

### 4.2 赋值、名称绑定与解包赋值

赋值本质是**对象引用绑定**，不会自动复制对象：

~~~python
left = [1, 2]
right = left
right.append(3)
print(left)                    # [1, 2, 3]

# 链式赋值（注意：a = b = [] 会让两个变量共享同一个可变列表）
x = y = 0
~~~

**序列与可迭代解包赋值（含星号目标 PEP 3132）**：

~~~python
# 变量交换与普通解包
a, b = 1, 2
a, b = b, a

# 星号目标：最多出现一个，收集剩余元素为 list
first, *middle, last = [10, 20, 30, 40, 50]
# first=10, middle=[20, 30, 40], last=50

# 嵌套解包
name, (year, month) = ("Alice", (2026, 11))
~~~

### 4.3 增强赋值

全部 **13 个增强赋值运算符**：

~~~text
+=  -=  *=  @=  /=  //=  %=  **=  >>=  <<=  &=  ^=  |=
~~~

（Python 没有 `and=`、`or=`、`++`、`--`。）

增强赋值优先调用就地协议（如 `__iadd__`、`__ior__`），若未实现则回退到普通二元运算（如 `__add__`）并重新绑定。因此对可变对象（如 `list` 的 `+=`、`dict` 的 `|=`）通常是原地修改，对不可变对象（如 `int`、`tuple`、`str`）则创建新对象：

~~~python
count += 1
items += [4, 5]                # 原地扩展 list
config |= {"timeout": 30}      # 原地合并 dict（Python 3.9+）
~~~

### 4.4 注解赋值

~~~python
name: str = "Alice"
count: int                     # 仅记录注解，不创建局部/全局绑定（读取会抛 NameError）
self.port: int = 8080          # 属性或下标注解语法合法，但不会写入类的 __annotations__
~~~

注解赋值目标只能是单个名称、属性或下标，不支持多目标解包；类型注解在运行时不会自动触发类型校验。

### 4.5 `assert`

~~~python
assert condition, "错误信息"
~~~

- 使用 `python -O` 优化模式运行时，所有 `assert` 语句会被编译器完全移除（`__debug__` 为 `False`）。因此 `assert` 仅用于内部不变量检查与测试，**绝不可用于生产业务逻辑校验或权限校验**（应显式 `raise ValueError` / `PermissionError`）。
- **常见错误**：不要写成 `assert (condition, "msg")`，带括号的非空二元组真值永远为 `True`，会导致断言彻底失效（编译器会发出 `SyntaxWarning`）。

### 4.6 `pass`

空操作占位语句，适用于语法要求非空语句块的空类、空函数或空分支（也可用 `...` 替代）：

~~~python
class Placeholder:
    pass
~~~

### 4.7 `del`

~~~python
del variable
del obj.attribute
del items[index]
del items[1:3]
del mapping[key]
~~~

`del` 删除的是名称绑定、属性或容器项，不保证底层对象立即被垃圾回收（取决于引用计数与循环回收器）。

### 4.8 `return`

~~~python
def add(left: int, right: int) -> int:
    return left + right


def append_tag(items: list[str], tag: str) -> tuple[str, ...]:
    return *items, tag         # Python 3.8+ 允许无括号星号解包返回元组
~~~

省略表达式的 `return` 或函数执行到末尾均等价于 `return None`。在生成器函数中，`return value` 会抛出 `StopIteration(value)`，其值可由调用方的 `yield from` 捕获。

### 4.9 `yield` 与 `yield from`

包含 `yield` 或 `yield from` 的普通函数是**生成器函数**；调用它只返回生成器对象，不立即执行函数体：

~~~python
def numbers():
    yield 1
    yield *range(2, 5)         # Python 3.8+ 支持无括号星号解包产出元组 (2, 3, 4)


def sub_generator() -> object:
    yield "a"
    yield "b"
    return "done"


def combined():
    result = yield from sub_generator()   # 委派迭代并接收子生成器的 return 值
    yield result
~~~

`yield` 同时也是表达式，支持通过 `gen.send(val)`、`gen.throw(exc)`、`gen.close()` 与调用方双向通信：

~~~python
def accumulator():
    total = 0
    while True:
        incoming = yield total
        if incoming is None:
            break
        total += incoming
~~~

### 4.10 `raise` 与异常链 / 附注

~~~python
# 1. 抛出异常实例或异常类
raise ValueError("无效参数")

# 2. 裸 raise：在 except 块中重新抛出当前活跃异常并完整保留原始调用栈
try:
    risky_call()
except ValueError:
    log_error()
    raise

# 3. 显式异常链（设置 __cause__）
try:
    value = int(text)
except ValueError as exc:
    raise RuntimeError("配置格式错误") from exc

# 4. 抑制自动附带的直接上下文（__suppress_context__ = True）
try:
    value = int(text)
except ValueError:
    raise RuntimeError("配置格式错误") from None

# 5. Python 3.11+ 异常附注（add_note / __notes__）：不替换原异常类型即可附加诊断上下文
try:
    process_record(record_id)
except ValueError as exc:
    exc.add_note(f"处理记录失败：record_id={record_id}")
    raise
~~~

异常链三个核心属性：`__context__`（在 `except` 内直接 `raise` 新异常时自动记录的隐式上下文）、`__cause__`（`raise ... from exc` 设置的显式根因）、`__suppress_context__`（`from None` 设为 `True` 以隐藏隐式上下文）。

### 4.11 `break` 与 `continue`

`break` 立即终止最内层循环并跳过该循环的 `else` 子句；`continue` 跳过本次迭代剩余代码并进入下一次迭代：

~~~python
for item in items:
    if should_skip(item):
        continue
    if should_stop(item):
        break
    process(item)
~~~

### 4.12 `global` 与 `nonlocal`

- `global` 声明在当前作用域内对指定名称的绑定指向**模块全局命名空间**。
- `nonlocal` 声明绑定指向**最近一层外层函数作用域**（不能绑定到全局作用域，且外层必须已存在该名称）。

~~~python
counter = 0


def increment_global() -> None:
    global counter
    counter += 1


def create_counter():
    count = 0

    def increment() -> int:
        nonlocal count
        count += 1
        return count

    return increment
~~~

### 4.13 `type` 类型别名语句（Python 3.12+ / 3.13+）

~~~python
type UserId = int
type Coordinates = tuple[float, float]
type Result[T] = T | Exception
type JsonMap[V = object] = dict[str, V]   # Python 3.13+ 类型参数默认值（PEP 696）
~~~

`type` 语句创建 `typing.TypeAliasType` 实例，右侧表达式采用**延迟求值**（允许直接写递归类型别名与前向引用，无需字符串引号），且类型参数位于独立的注解作用域内。

### 4.14 `import` 与 `from __future__ import`

`import` 的完整用法见第 9 章。`from __future__ import ...` 是编译期语法指令，必须出现在模块顶部（仅允许在模块 docstring 和注释之后）：

~~~python
from __future__ import annotations
~~~

---

## 5. 复合语句

### 5.1 单行套件与块结构

冒号 `:` 后若仅有一条或多条用 `;` 分隔的简单语句，可写在同一行（如 `if debug: print(x)`），但不允许把复合语句写在同一行。工程代码推荐统一换行缩进。

### 5.2 `if` / `elif` / `else`

~~~python
if score >= 90:
    grade = "A"
elif score >= 80:
    grade = "B"
else:
    grade = "C"
~~~

### 5.3 `while ... else` 与 `for ... else`

循环**正常耗尽（未执行 `break`）**时才会执行 `else` 分支；循环体中一旦触发 `break`、`return` 或未捕获异常，`else` 不会执行：

~~~python
attempt = 0
while attempt < 3:
    if operation_succeeded():
        break
    attempt += 1
else:
    raise RuntimeError("所有尝试均失败")
~~~

~~~python
for index, user in enumerate(users):
    if user.identifier == target_id:
        found = user
        break
else:
    raise LookupError("用户不存在")
~~~

**作用域差异**：与推导式不同，普通 `for x in seq:` 的循环目标变量 `x` **不会创建独立作用域**——循环结束后 `x` 仍留在当前作用域并保持最后一次迭代的值；若 `seq` 为空，则 `x` 根本不会被绑定（后续读取可能抛出 `UnboundLocalError` / `NameError`）。

### 5.4 `try` / `except` / `else` / `finally`

~~~python
try:
    value = load_value()
except FileNotFoundError:
    value = default_value()
except (ValueError, KeyError) as exc:
    raise RuntimeError("配置格式错误") from exc
else:
    # 仅在 try 块未抛出任何异常时执行
    use_value(value)
finally:
    # 无论是否发生异常都会执行
    release_resources()
~~~

关键规则与版本特性：

1. **排列顺序**：`except` 分支从具体子类到宽泛基类排列。
2. **避免裸 `except:`**：裸 `except:` 会捕获 `BaseException`（包括 `KeyboardInterrupt`、`SystemExit`），通常应捕获具体异常或 `except Exception:`。
3. **Python 3.14+ 无括号多异常捕获（PEP 758）**：不带 `as` 时可省略括号；**带 `as` 绑定目标时仍必须加括号**：

   ~~~python
   # Python 3.14+ 合法
   try:
       parse(raw)
   except ValueError, TypeError:
       fallback()

   # 需要绑定异常变量时，3.13 与 3.14 均必须加括号
   try:
       parse(raw)
   except (ValueError, TypeError) as exc:
       handle(exc)
   ~~~

4. **`finally` 中不要使用 `return` / `break` / `continue`**：它们会静默丢弃 `try` 块中正在传播的异常。Python 3.14（PEP 765）起，对离开 `finally` 块的 `return`、`break`、`continue` 发出 `SyntaxWarning`。
5. **异常变量退出 `except` 块后自动删除**：为防止异常对象的 `__traceback__` 与当前栈帧形成引用环，Python 会在离开 `except E as exc:` 分支时自动执行 `del exc`；若需在块外保留异常对象，应显式赋给另一变量（如 `saved_exc = exc`）。

### 5.5 `except*` 与异常组（Python 3.11+）

用于按类型拆分并并行处理 `ExceptionGroup` / `BaseExceptionGroup` 中的多个并发异常（与传统 `except` 不同，一个异常组可同时命中多个 `except*` 分支）：

~~~python
try:
    raise ExceptionGroup(
        "多个错误",
        [ValueError("值错误"), TypeError("类型错误")],
    )
except* ValueError as group:
    print("处理值错误：", group.exceptions)
except* TypeError as group:
    print("处理类型错误：", group.exceptions)
~~~

- 同一个 `try` 语句中**不能混用**普通 `except` 与 `except*`。
- `except*` 内部不允许 `break`、`continue`、`return`。
- Python 3.14+ 同样支持不带 `as` 的无括号多类型写法：`except* ValueError, TypeError:`。

### 5.6 `with` 上下文管理

~~~python
with open("data.txt", encoding="utf-8") as file:
    content = file.read()

# 括号式多上下文（Python 3.10+）：按从左到右进入，按逆序退出
with (
    open("source.txt", encoding="utf-8") as source,
    open("target.txt", "w", encoding="utf-8") as target,
):
    target.write(source.read())
~~~

同步上下文管理器需实现 `__enter__(self)` 与 `__exit__(self, exc_type, exc_value, traceback)`；`__exit__()` 返回真值时会抑制 `with` 块内抛出的异常。多上下文 `with A() as a, B() as b:` 语义等价于嵌套 `with`：若 `B().__enter__()` 抛出异常，`A().__exit__()` 仍保证被安全调用。

### 5.7 `match` 与 `case` 结构模式匹配

`match` / `case` 完整支持字面量、值模式（限定名称）、捕获、通配符 `_`、OR（`|`）、AS（`as`）、序列模式（含 `*rest`）、映射模式（含 `**rest`）、类模式（位置/关键字）以及 Guard（`if`）：

~~~python
from dataclasses import dataclass
from enum import Enum


class Color(Enum):
    RED = "red"
    GREEN = "green"


@dataclass
class Point:
    x: int
    y: int


def dispatch(event: object) -> str:
    match event:
        # 1. 字面量与 OR 模式
        case 0 | 1:
            return "binary"

        # 2. 值模式：必须使用带点号的限定名称（裸名 RED 会变成捕获变量！）
        case Color.RED:
            return "stop"

        # 3. 序列模式、星号捕获与 AS 模式
        case ["move", x, y] as cmd:
            return f"move to ({x}, {y}) from {cmd}"
        case ["batch", first, *rest]:
            return f"first={first}, rest={rest}"

        # 4. 映射模式（默认忽略多余键；**extra 收集剩余键）
        case {"type": "text", "content": str(content), **extra}:
            return f"{content} ({len(extra)} extra)"

        # 5. 类模式（位置参数依赖类的 __match_args__）与 Guard 条件
        case Point(x, y) if x == y:
            return f"diagonal {x}"
        case Point(x=x, y=y):
            return f"point ({x}, {y})"

        # 6. 通配符（不绑定变量）
        case _:
            return "unknown"
~~~

模式匹配必须掌握的 6 条严格语法规则：

1. **裸名称陷阱**：`case TARGET:` 中的裸名称 `TARGET` 是**捕获模式**（匹配任何值并赋值给 `TARGET`），不是常量比较；匹配常量必须用字面量或带点号的限定名称（如 `Color.RED`、`Status.OK`）。
2. **序列模式排除字符串与字节**：序列模式 `[...]` / `(...)` 专门**不会匹配 `str`、`bytes`、`bytearray`**，防止字符串被意外按单字符拆解。
3. **不可重复绑定同名变量**：同一模式内禁止重复绑定（如 `case [x, x]:` 是语法错误），相等性检查必须用 Guard：`case [x, y] if x == y:`。
4. **OR 模式变量集必须一致**：`case Point(x, 0) | Point(0, x):` 合法，但 `case [1, x] | [2, y]:` 是语法错误。
5. **映射键只能是字面量或限定值**：映射模式中的键不能是裸变量；且映射模式默认允许额外未列出的键。
6. **内置单参类模式特例与不可达分支**：`bool`、`bytearray`、`bytes`、`dict`、`float`、`frozenset`、`int`、`list`、`set`、`str`、`tuple` 作为类模式（如 `int(n)`）时将整个被匹配对象作为单个位置参数绑定；无 Guard 的捕获模式或通配符 `_` 只能出现在最后一个 `case` 分支，否则触发 `SyntaxError`。

### 5.8 异步复合语句与异步生成器

~~~python
from collections.abc import AsyncIterator


async def fetch_data() -> str:
    return "data"


async def stream_items() -> AsyncIterator[int]:
    # 异步生成器：async def 中使用 yield（禁止使用 yield from）
    for number in range(3):
        yield number


async def main() -> None:
    result = await fetch_data()

    async for item in stream_items():
        if item == 99:
            break
    else:
        print("流正常结束")

    async with client.session() as session:
        await session.send(result)
~~~

对应底层协议与生命周期注意点：

| 语法 | 所需特殊方法 |
|---|---|
| `await obj` | `__await__` |
| `async for x in obj` | `__aiter__`、`__anext__` |
| `async with obj` | `__aenter__`、`__aexit__` |

- 调用 `async def` 协程函数仅返回协程对象，若从未 `await` 或调度，回收时会发出 `RuntimeWarning: coroutine ... was never awaited`。
- 提前跳出 `async for` 时，含 `try / finally` 清理逻辑的异步生成器应配合 `contextlib.aclosing(agen)` 或显式 `await agen.aclose()` 及时释放资源。

---

## 6. 函数、作用域、装饰器与泛型语法

### 6.1 完整参数形式与调用解包

参数定义必须遵循固定顺序：`位置仅限 /` → `普通参数` → `*args`（或单独 `*`）→ `关键字仅限` → `**kwargs`：

~~~python
def request(
    url: str,
    /,
    method: str = "GET",
    *path_parts: str,
    timeout: float = 10.0,
    **headers: str,
) -> dict[str, object]:
    return {
        "url": url,
        "method": method,
        "parts": path_parts,
        "timeout": timeout,
        "headers": headers,
    }


request("/users", "POST", "active", timeout=5.0, authorization="token")
~~~

调用时解包（同一参数不能重复传递）：

~~~python
def add(left: int, right: int) -> int:
    return left + right


pos_args = (10, 20)
kw_args = {"left": 10, "right": 20}

add(*pos_args)
add(**kw_args)
~~~

### 6.2 可变默认参数陷阱

默认参数表达式在 **`def` 执行时只求值一次**，而不是每次调用重新创建：

~~~python
# 错误：多次调用共享同一个 list
def bad_append(item: int, bucket: list[int] = []) -> list[int]:
    bucket.append(item)
    return bucket


# 正确：使用 None 哨兵
def good_append(item: int, bucket: list[int] | None = None) -> list[int]:
    if bucket is None:
        bucket = []
    bucket.append(item)
    return bucket
~~~

### 6.3 LEGB 作用域规则、闭包与晚绑定

Python 按 **LEGB** 顺序解析非限定名称：

1. **L（Local）**：当前函数/推导式/类体局部作用域。
2. **E（Enclosing）**：外层嵌套函数的闭包作用域（**注意：类体不构成方法或嵌套类的 Enclosing 作用域**）。
3. **G（Global）**：当前模块全局命名空间。
4. **B（Built-in）**：`builtins` 内置命名空间。

**编译期局部判定与 `UnboundLocalError`**：只要函数体内某处对变量 `x` 有赋值（含 `x += 1`、`for x in ...`、`import x`），且未声明 `global x` / `nonlocal x`，`x` 在整个函数内都被编译为局部变量；在赋值前读取它会抛出 `UnboundLocalError`。

**类体作用域特殊规则**：类体不是闭包外层作用域（方法内无法直接访问类体局部变量，必须通过 `self.attr` 或 `Cls.attr`）；类体中的推导式只有最外层 `for` 的可迭代对象在类作用域求值，推导式体内部同样看不到类体变量。

**循环变量晚绑定**：闭包捕获的是 cell 单元本身而非当时的值：

~~~python
# 晚绑定：循环结束后 index 为 2，所有 lambda 返回 2
late_funcs = [lambda: index for index in range(3)]
[fn() for fn in late_funcs]             # [2, 2, 2]

# 正确：用默认参数在创建时绑定当前值
bound_funcs = [lambda index=index: index for index in range(3)]
[fn() for fn in bound_funcs]            # [0, 1, 2]
~~~

**函数对象核心属性**：`__name__`、`__qualname__`、`__doc__`、`__defaults__`（位置默认参数元组）、`__kwdefaults__`（关键字仅限默认值字典）、`__annotations__`、`__type_params__`（3.12+ 泛型参数元组）、`__closure__`（闭包 cell 元组）、`__code__`、`__globals__`。

### 6.4 `locals()` 在 Python 3.13+ 的快照语义（PEP 667）

自 Python 3.13 起，在函数、生成器、协程等优化作用域中，`locals()` 返回独立快照字典，**修改它不会写回局部变量**；模块级与类体级作用域中 `locals()` 仍直接返回底层命名空间字典：

~~~python
def example() -> None:
    value = 10
    namespace = locals()
    namespace["value"] = 99
    print(value)               # 仍为 10
~~~

动态执行代码时应显式传入独立的 `globals`/`locals` 字典：

~~~python
def execute() -> dict[str, object]:
    namespace: dict[str, object] = {}
    exec("result = 10 + 20", {}, namespace)
    return namespace
~~~

### 6.5 装饰器（函数装饰器、带参工厂、类装饰器与可调用类）

装饰器可用于 `def`、`async def` 和 `class`；Python 3.9+（PEP 614）允许 `@` 后接任意合法赋值表达式（例如 `@registry["cache"]`）。多层叠加时的完整时序：

- **表达式求值阶段（自上而下）**：若 `@dec1(a)` 在 `@dec2(b)` 上方，先求值 `dec1(a)`，再求值 `dec2(b)`。
- **装饰应用阶段（自下而上）**：先用内层返回值包装目标，再交由外层包装（等价于 `d1(d2(target))`）。

~~~python
from collections.abc import Callable
from functools import wraps


# 1. 无参函数装饰器（使用 3.12+ PEP 695 泛型与 ParamSpec 完整保留签名）
def trace[**P, R](function: Callable[P, R]) -> Callable[P, R]:
    @wraps(function)
    def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
        print(f"调用：{function.__qualname__}")
        return function(*args, **kwargs)

    return wrapper


# 2. 带参数的装饰器工厂（三层结构：参数 -> 被装饰函数 -> 包装器）
def retry(times: int = 3):
    def decorator[**P, R](function: Callable[P, R]) -> Callable[P, R]:
        @wraps(function)
        def wrapper(*args: P.args, **kwargs: P.kwargs) -> R:
            last_error: Exception | None = None
            for _ in range(times):
                try:
                    return function(*args, **kwargs)
                except Exception as exc:
                    last_error = exc
            assert last_error is not None
            raise last_error

        return wrapper

    return decorator


# 3. 类装饰器（修饰 class 定义）
def add_repr[T](cls: type[T]) -> type[T]:
    cls.__repr__ = lambda self: f"{cls.__name__}({vars(self)!r})"  # type: ignore[method-assign]
    return cls


@add_repr
class Config:
    def __init__(self, host: str) -> None:
        self.host = host


# 4. 可调用类作为装饰器（实现 __call__ 保存状态）
class CallCounter[**P, R]:
    def __init__(self, function: Callable[P, R]) -> None:
        self.function = function
        self.count = 0

    def __call__(self, *args: P.args, **kwargs: P.kwargs) -> R:
        self.count += 1
        return self.function(*args, **kwargs)
~~~

### 6.6 PEP 695 泛型语法与 PEP 696 类型参数默认值（3.12 / 3.13+）

Python 3.12 引入原生方括号类型参数语法，Python 3.13（PEP 696）进一步新增**类型参数默认值**，彻底取代绝大多数繁琐的 `TypeVar` / `ParamSpec` / `TypeVarTuple` 样板代码：

~~~python
from collections.abc import Callable, Sequence


# 1. 泛型函数与上界（: Base）、约束（: (T1, T2)）
def first[T](items: Sequence[T]) -> T:
    return items[0]


def clamp[N: (int, float)](value: N, low: N, high: N) -> N:
    return max(low, min(high, value))


# 2. 泛型类与 Python 3.13+ 类型参数默认值（PEP 696）
class Box[T = str]:
    def __init__(self, content: T) -> None:
        self.content = content


# 3. ParamSpec（**P）与 TypeVarTuple（*Ts），均支持 3.13+ 默认值
class Handler[**P = [str], R = None]:
    def __init__(self, callback: Callable[P, R]) -> None:
        self.callback = callback


class Array[DType, *Shape = *tuple[int, ...]]:
    pass
~~~

泛型语法关键约束：

- **注解作用域（Annotation Scope）**：`class C[T]:`、`def f[T]():`、`type A[T] = ...` 中的类型参数与上界/约束/默认值均在独立注解作用域中**惰性求值**；该作用域内禁止使用 `yield`、`yield from`、`await` 和 `:=`。
- **默认值顺序规则（PEP 696）**：无默认值的类型参数不能出现在有默认值的类型参数之后（如 `class Bad[T = int, U]:` 是语法错误）。

### 6.7 注解求值模型（Python 3.13 vs 3.14 PEP 649 / 749）

- **Python 3.13**：默认在模块/类/函数定义时立即求值注解（前向引用需写引号如 `"Node"` 或启用 `from __future__ import annotations`）。
- **Python 3.14+**：注解默认采用**延迟求值**（编译为内部 `__annotate__` 函数，仅在访问 `__annotations__` 或调用 `annotationlib.get_annotations()` 时才求值），绝大多数前向引用不再需要引号，也不再需要 `from __future__ import annotations`：

~~~python
# Python 3.14+：直接前向引用未定义的 Node，并可按多种格式检查注解
class Node:
    def __init__(self, value: int, next_node: Node | None = None) -> None:
        self.value = value
        self.next_node = next_node


# Python 3.14+ 运行时通过 annotationlib 控制求值策略：
# from annotationlib import Format, get_annotations
# get_annotations(Node.__init__, format=Format.VALUE)       # 真实对象
# get_annotations(Node.__init__, format=Format.FORWARDREF)  # 未定义名称以 ForwardRef 占位
# get_annotations(Node.__init__, format=Format.STRING)      # 字符串形式
~~~

---

## 7. 类、继承、描述符与数据模型

### 7.1 类定义、继承、MRO 与协作式 `super()`

~~~python
from typing import Self


class Base:
    def __init__(self, name: str) -> None:
        self.name = name

    def describe(self) -> str:
        return f"Base({self.name})"


class LoggedMixin:
    def describe(self) -> str:
        text = super().describe()  # 按 MRO 委托给下一个类，而非硬编码父类
        return f"[logged] {text}"


class User(LoggedMixin, Base):
    total = 0

    def __init__(self, name: str) -> None:
        super().__init__(name)
        type(self).total += 1

    @classmethod
    def anonymous(cls) -> Self:
        return cls("anonymous")

    @staticmethod
    def normalize_name(name: str) -> str:
        return name.strip().title()
~~~

- **MRO（方法解析顺序）**：Python 使用 C3 线性化算法计算 `cls.__mro__`，保证子类优先于父类且保留基类声明顺序。
- **方法类型对比**：

| 类型 | 隐式首参 | 典型用途 |
|---|---|---|
| 实例方法 | `self` | 访问/修改实例状态 |
| 类方法（`@classmethod`） | `cls` | 替代构造器或访问类状态 |
| 静态方法（`@staticmethod`） | 无 | 与类语义相关、不依赖实例/类的工具函数（3.10+ 对象本身可直接调用） |

### 7.2 类创建流程、`__init_subclass__`、元类与实例化机制

执行 `class C(Base, metaclass=Meta, **kw): ...` 的完整 4 步协议：

1. **确定元类**：从显式 `metaclass=` 与所有基类的元类中选取最派生子类（若存在冲突则抛 `TypeError: metaclass conflict`）。
2. **准备命名空间**：调用 `Meta.__prepare__(name, bases, **kw)` 创建用于执行类体的映射（默认返回普通 `dict`）。
3. **执行类体**：在准备好的命名空间中执行类体语句。
4. **构造类对象**：调用 `Meta(name, bases, namespace, **kw)`（依次执行 `Meta.__new__` 与 `Meta.__init__`），期间自动触发基类的 `__init_subclass__` 和所有类属性描述符的 `__set_name__`。

**实例创建机制（`type.__call__`）**：调用 `Cls(*args, **kw)` 时先执行 `obj = Cls.__new__(Cls, *args, **kw)`；**仅当 `isinstance(obj, Cls)` 为真时**才会继续调用 `obj.__init__(*args, **kw)`（若 `__new__` 返回其他类型对象，则跳过 `__init__`）。

大多数类注册、字段校验场景优先使用轻量的 `__init_subclass__`；需要拦截类体命名空间或深度定制类行为时才使用元类：

~~~python
class PluginBase:
    registry: dict[str, type["PluginBase"]] = {}

    def __init_subclass__(cls, *, plugin_name: str, **kwargs: object) -> None:
        super().__init_subclass__(**kwargs)
        PluginBase.registry[plugin_name] = cls


class JsonPlugin(PluginBase, plugin_name="json"):
    pass


class NoDuplicateAttrMeta(type):
    @classmethod
    def __prepare__(mcls, name: str, bases: tuple[type, ...], **kw: object) -> dict[str, object]:
        return {}

    def __new__(mcls, name: str, bases: tuple[type, ...], namespace: dict[str, object], **kw: object):
        return super().__new__(mcls, name, bases, namespace, **kw)
~~~

### 7.3 描述符协议完整说明

实现 `__get__`、`__set__`、`__delete__` 中任意一个方法的类即描述符：

- **数据描述符（Data Descriptor）**：定义了 `__set__` 或 `__delete__`（即使只定义其一）。优先级**高于**实例 `__dict__`。
- **非数据描述符（Non-data Descriptor）**：仅定义了 `__get__`（如普通函数/方法、`functools.cached_property`）。优先级**低于**实例 `__dict__`。
- **绑定方法（Bound Method）的描述符本质**：函数对象实现了 `__get__`。通过实例访问 `obj.method` 时会触发 `Cls.method.__get__(obj, Cls)` 动态返回一个绑定方法对象（含 `__self__` 和 `__func__`）；因此 `obj.method is obj.method` 为 `False`，但 `obj.method == obj.method` 为 `True`。
- **重要细节**：内置 `property` 类型本身始终实现了 `__get__`、`__set__`、`__delete__`——哪怕未定义 `@prop.setter`，**只读 `@property` 依然是数据描述符**，不会被实例 `__dict__` 中的同名键遮蔽。

~~~python
class PositiveInt:
    def __set_name__(self, owner: type[object], name: str) -> None:
        self.storage_name = f"_{name}"

    def __get__(self, instance: object | None, owner: type[object]) -> object:
        if instance is None:
            return self
        return getattr(instance, self.storage_name)

    def __set__(self, instance: object, value: int) -> None:
        if not isinstance(value, int) or value <= 0:
            raise ValueError("必须为正整数")
        setattr(instance, self.storage_name, value)

    def __delete__(self, instance: object) -> None:
        delattr(instance, self.storage_name)


class Order:
    quantity = PositiveInt()

    def __init__(self, quantity: int) -> None:
        self.quantity = quantity
~~~

### 7.4 `__slots__` 与双下划线名称改写

- **`__slots__`**：固定实例允许的属性槽位，显著节省内存并默认移除实例的 `__dict__` 与 `__weakref__`（无 `__dict__` 时无法动态添加未声明属性，且 `vars(instance)` 抛 `TypeError`）。
  - 如需在节省内存的同时支持弱引用或动态属性，可在 `__slots__` 中显式包含 `"__weakref__"` 或 `"__dict__"`。
  - **继承注意**：子类若未重新定义 `__slots__`（哪怕是 `__slots__ = ()`），子类实例会自动重新获得 `__dict__`；子类只需声明**新增**槽位，不要重复列出父类已有槽位。

~~~python
class Point2D:
    __slots__ = ("x", "y", "__weakref__")

    def __init__(self, x: float, y: float) -> None:
        self.x = x
        self.y = y
~~~

- **双下划线名称改写（Name Mangling）**：类体中以双下划线开头、且末尾不超过一个下划线的标识符（如 `__token`），会在**编译阶段**自动改写为 `_ClassName__token`：

~~~python
class Account:
    def __init__(self) -> None:
        self.__token = "secret"


account = Account()
print(account.__dict__)                        # {'_Account__token': 'secret'}
getattr(account, "_Account__token")            # 动态反射必须使用改写后名称
~~~

这只是避免子类属性名冲突的语法约定，不是安全访问控制。

### 7.5 特殊方法全览、运算符协议与隐式查找规则

| 分类 | 特殊方法 | 触发位置 / 说明 |
|---|---|---|
| 生命周期 | `__new__`、`__init__`、`__del__` | 创建实例、初始化实例、回收终结器 |
| 表示与格式化 | `__repr__`、`__str__`、`__format__`、`__bytes__` | `repr()`、`str()`、`format()`、`bytes()` |
| 真值与数值转换 | `__bool__`、`__int__`、`__float__`、`__complex__`、`__index__`、`__round__`、`__floor__`、`__ceil__`、`__trunc__` | `bool()`、`int()`、`float()`、切片/进制索引、舍入协议 |
| 容器与缓冲区 | `__len__`、`__length_hint__`、`__getitem__`、`__setitem__`、`__delitem__`、`__contains__`、`__missing__`、`__buffer__`、`__release_buffer__` | 容器协议与 Python 3.12+ 缓冲区协议（PEP 688） |
| 迭代与异步迭代 | `__iter__`、`__next__`、`__reversed__`、`__aiter__`、`__anext__` | `iter()`、`next()`、`reversed()`、`for`、`async for` |
| 上下文管理 | `__enter__`、`__exit__`、`__aenter__`、`__aexit__` | `with`、`async with` |
| 属性与描述符 | `__getattribute__`、`__getattr__`、`__setattr__`、`__delattr__`、`__dir__`、`__get__`、`__set__`、`__delete__`、`__set_name__` | 属性读写删、`dir()`、描述符绑定 |
| 比较与哈希 | `__eq__`、`__ne__`、`__lt__`、`__le__`、`__gt__`、`__ge__`、`__hash__` | 富比较与哈希（不支持对方类型时返回 `NotImplemented`） |
| 数值与位运算 | `__add__` / `__radd__` / `__iadd__` 等、`__matmul__`、`__pos__`、`__neg__`、`__abs__`、`__invert__` | 二元/反射/就地/一元算术与位运算 |
| 类定制与类型检查 | `__init_subclass__`、`__prepare__`、`__class_getitem__`、`__instancecheck__`、`__subclasscheck__`、`__annotate__` | 继承钩子、元类、泛型下标、自定义 `isinstance`/`issubclass`、3.14 延迟注解 |
| 可调用、匹配与序列化 | `__call__`、`__match_args__`、`__fspath__`、`__copy__`、`__deepcopy__`、`__reduce__`、`__getstate__`、`__setstate__` | 调用、模式匹配、路径协议、拷贝与 `pickle` |

**核心数据模型铁律**：

1. **二元运算反射规则**：计算 `a + b` 时优先调用 `type(a).__add__(a, b)`；若返回 `NotImplemented`，Python 会自动回退尝试 `type(b).__radd__(b, a)`；若仍返回 `NotImplemented` 才抛出 `TypeError`。**特例**：若 `type(b)` 是 `type(a)` 的真子类且重写了 `__radd__`，则**优先调用 `b.__radd__(a)`**。
2. **`__eq__` 与 `__hash__` 规则**：一旦类重写了 `__eq__` 而未显式定义 `__hash__`，Python 会自动将 `Cls.__hash__ = None`（实例变为不可哈希），以强制维护 `a == b => hash(a) == hash(b)` 的哈希不变量。
3. **可迭代对象（Iterable）与迭代器（Iterator）协议区分**：
   - **Iterable**：实现 `__iter__(self)` 返回新迭代器（或旧式从 `0` 开始的整数下标 `__getitem__`），可被反复遍历。
   - **Iterator**：同时实现 `__iter__(self) -> self` 与 `__next__(self)`（耗尽时抛 `StopIteration`），本身也是 Iterable，但**只能单次消费**。
4. **`bool` 继承 `int` 与 `NaN` 比较特例**：
   - `bool` 是 `int` 的子类：`isinstance(True, int)` 为 `True`，且 `True == 1`、`hash(True) == hash(1)`，因此在同一字典中 `{1: "a", True: "b"}` 会发生键覆盖，结果为 `{1: "b"}`。
   - `nan = float("nan")` 满足 `nan != nan`（不自反），但在列表/元组等容器中 `nan in [nan]` 为 `True`（成员测试先按身份 `is` 比较，再按 `==` 比较）。

**隐式特殊方法查找规则**：内置操作（如 `len(x)`、`x + y`、`with x`）直接在**类型（`type(x)`）**上查找特殊方法，跳过实例 `__dict__`（且**不会触发实例的 `__getattr__`**）：

~~~python
class Sized:
    def __len__(self) -> int:
        return 10


value = Sized()
value.__len__ = lambda: 99     # 写入实例字典

print(value.__len__())         # 99（显式属性查找命中实例 __dict__）
print(len(value))              # 10（隐式协议查找直接查类型 Sized.__len__）
~~~

---

## 8. 属性反射与动态访问

### 8.1 反射函数对照表

| 函数 | 作用 | 常见等价形式 / 备注 |
|---|---|---|
| `getattr(obj, name[, default])` | 动态读取属性 | `obj.name` |
| `setattr(obj, name, value)` | 动态设置属性 | `obj.name = value` |
| `delattr(obj, name)` | 动态删除属性 | `del obj.name` |
| `hasattr(obj, name)` | 判断读取是否触发 `AttributeError` | 底层调用 `getattr()` 并捕获 `AttributeError` |
| `dir([obj])` | 获取交互式探索名称列表 | 不保证是完整、稳定的公共 API 清单 |
| `vars([obj])` | 无参同 `locals()`；有参返回 `obj.__dict__` | 对无 `__dict__` 的 `__slots__` 实例抛 `TypeError` |
| `type(obj)` | 获取精确运行时类型 | `obj.__class__` |
| `isinstance(obj, T)` | 判断实例及子类关系 | 推荐的类型判断方式（`T` 可为元组或 `A \| B`） |
| `issubclass(C, T)` | 判断类继承关系 | 类级别类型判断 |
| `callable(obj)` | 判断对象是否看起来可调用 | 检查 `__call__` 能力，返回 `True` 仍可能调用失败 |

### 8.2 `getattr()`、`setattr()`、`delattr()` 与 `hasattr()`

**`getattr()` 与唯一哨兵**（用于区分“属性不存在”与“属性值恰好是 `None`”）：

~~~python
MISSING = object()

value = getattr(user, "nickname", MISSING)
if value is MISSING:
    print("属性不存在")
else:
    print(f"属性存在：{value!r}")
~~~

属性名只要求是 `str`，不要求是合法 Python 标识符（如 `setattr(user, "display-name", "Alice")` 可写入并通过 `getattr(user, "display-name")` 读取，但点号语法无法访问）。

**`setattr()` 白名单防护**：`setattr()` 返回 `None`，不会绕过 `property` setter、`__setattr__` 或 `__slots__` 限制。来自外部输入的字段名必须白名单过滤：

~~~python
ALLOWED_FIELDS = {"name", "age"}

for field_name, field_value in payload.items():
    if field_name not in ALLOWED_FIELDS:
        raise ValueError(f"不允许设置字段：{field_name}")
    setattr(user, field_name, field_value)
~~~

**`hasattr()` 的诊断陷阱**：`hasattr()` 内部调用 `getattr()` 并吞掉所有 `AttributeError`（不会吞掉 `ValueError`、`RuntimeError` 等其他异常）。如果 `@property` getter 内部意外抛出 `AttributeError`，`hasattr()` 会误报为 `False`：

~~~python
class BrokenConfig:
    @property
    def token(self) -> str:
        raise AttributeError("读取底层配置失败")


print(hasattr(BrokenConfig(), "token"))    # False（掩盖了真实 bug）
~~~

需要诊断异常时，直接访问属性并用 `try / except AttributeError` 捕获。

### 8.3 实例与类的属性查找顺序、自定义 `__getattribute__`

1. **实例属性查找（`object.__getattribute__`）**，读取 `obj.name` 严格遵循以下顺序：

~~~text
obj.name
  |
  +-- 1. 类及 MRO 中的数据描述符（实现 __set__ 或 __delete__，包括只读 property）
  |
  +-- 2. 实例自身的 __dict__
  |
  +-- 3. 类及 MRO 中的普通类属性或非数据描述符（仅实现 __get__，如普通方法）
  |
  +-- 4. 查找失败时回退调用 __getattr__(self, name)
  |
  +-- 5. 若仍失败则抛出 AttributeError
~~~

2. **类属性查找（`type.__getattribute__`）**，读取 `Cls.name` 遵循：
   - 元类及元类 MRO 中的数据描述符 → `Cls` 及 `Cls.__mro__` 自身的 `__dict__`（若命中描述符则调用 `desc.__get__(None, Cls)`）→ 元类及元类 MRO 中的非数据描述符/属性 → 元类的 `__getattr__`。

重写 `__getattribute__()` 时必须委托 `object.__getattribute__(self, name)` 或 `super().__getattribute__(name)`，**切勿在其中直接访问 `self.__dict__`**（会引发无限递归）：

~~~python
class LoggedObject:
    def __getattribute__(self, name: str) -> object:
        print(f"读取属性：{name}")
        return super().__getattribute__(name)
~~~

### 8.4 `dir()`、`vars()`、静态属性检查与动态方法调用

- 对象实现 `__dir__()` 时，`dir(obj)` 会调用它并排序返回结果。
- 普通 `getattr()` 会触发描述符和动态属性代码；需要无副作用地检查原始类结构时，使用 `inspect.getattr_static()` 和 `inspect.getmembers_static()`：

~~~python
import inspect


raw_descriptor = inspect.getattr_static(user, "age")
static_members = inspect.getmembers_static(user)
~~~

- **动态方法调用**：命令集合固定时，优先用显式字典映射而非 `getattr()`：

~~~python
handlers = {
    "start": service.start,
    "stop": service.stop,
}
print(handlers[command]())
~~~

### 8.5 模块级 `__getattr__` 与 `__dir__`（PEP 562）

模块本身也可以定义顶层函数 `__getattr__(name)` 和 `__dir__()`，常用于**延迟导入（Lazy Import）**重型子模块或发出弃用警告：

~~~python
from importlib import import_module

_LAZY_SUBMODULES = {"heavy_client"}


def __getattr__(name: str) -> object:
    if name in _LAZY_SUBMODULES:
        return import_module(f".{name}", __name__)
    raise AttributeError(f"module {__name__!r} has no attribute {name!r}")


def __dir__() -> list[str]:
    return sorted([*globals(), *_LAZY_SUBMODULES])
~~~

---

## 9. 模块与导入系统语法

### 9.1 绝对导入、别名与相对导入

~~~python
import pathlib
from pathlib import Path
import numpy as np

# 相对导入（仅限包内模块，依赖 __package__ 上下文）
from . import sibling
from .submod import helper
from ..parent_mod import Config
~~~

### 9.2 星号导入与 `__all__`

~~~python
from module import *
~~~

`from module import *` 会导入目标模块 `__all__` 列表中的名称（若未定义 `__all__`，则导入所有不以单下划线 `_` 开头的全局名称）。工程中不推荐使用，因为来源不清晰、易覆盖已有绑定且不利于静态分析。

### 9.3 动态导入

日常动态按字符串加载模块应使用 `importlib.import_module()`，而不是底层内置函数 `__import__()`：

~~~python
from importlib import import_module


module = import_module("package.submodule")
~~~

### 9.4 导入执行模型、包类型与脚本入口

- **`sys.modules` 缓存**：每个模块在同一解释器进程中首次导入时执行顶层代码并缓存到 `sys.modules`，后续导入直接复用缓存对象。
- **常规包 vs 命名空间包（PEP 420）**：包含 `__init__.py` 的目录是常规包；不含 `__init__.py` 的目录在 Python 3 中可作为命名空间包跨多个 `sys.path` 目录合并。
- **脚本入口与 `-m` 模式**：直接运行 `python pkg/mod.py` 时 `__name__ == "__main__"` 且 `__package__` 为空（相对导入会失败）；使用 `python -m pkg.mod` 运行可保留完整包上下文。入口惯用法：

~~~python
if __name__ == "__main__":
    main()
~~~

- **循环导入规避**：尽量将共享类型/常量抽离到独立底层模块；仅用于类型检查的导入放入 `if typing.TYPE_CHECKING:` 块内；确需运行时延迟引用时再将 `import` 移入函数内部。

---

## 10. 全部 71 个内置函数、构造器与装饰器

官方 Built-in Functions 页面将普通函数、内置类型构造器与装饰器统一列在同一索引中，共 **71 个条目**，按功能分为 6 组：

### 10.1 属性、类型与对象模型（19 个）

| 名称 | 签名 | 作用与关键注意点 |
|---|---|---|
| `callable` | `callable(obj, /)` | 判断对象是否看起来可调用；返回 `True` 不保证实际调用成功 |
| `classmethod` | `classmethod(function, /)` | 转换为类方法，首参隐式绑定类 `cls`；3.13 已移除包装其他描述符 |
| `delattr` | `delattr(obj, name, /)` | 动态删除属性，触发 `__delattr__` 或描述符 `__delete__` |
| `dir` | `dir()`、`dir(obj, /)` | 返回用于交互探索的名称列表，不保证完整 |
| `getattr` | `getattr(obj, name[, default], /)` | 动态读取属性，缺失且无 `default` 时抛 `AttributeError` |
| `globals` | `globals()` | 返回当前模块全局命名空间的实际字典 |
| `hasattr` | `hasattr(obj, name, /)` | 调用 `getattr()` 并捕获 `AttributeError` |
| `hash` | `hash(obj, /)` | 返回哈希值；逻辑相等的对象必须具有相等哈希 |
| `id` | `id(obj, /)` | 对象生命周期内唯一整数标识，不可作持久化 ID |
| `isinstance` | `isinstance(obj, classinfo, /)` | 判断实例及子类关系（`classinfo` 支持类、元组或 `A \| B`） |
| `issubclass` | `issubclass(cls, classinfo, /)` | 判断类继承关系 |
| `locals` | `locals()` | 返回当前局部命名空间；3.13+ 函数优化作用域中为独立快照 |
| `object` | `object()` | 所有类的最终基类，常用于创建唯一哨兵对象 |
| `property` | `property(fget=None, fset=None, fdel=None, doc=None)` | 创建数据描述符属性（即使只读也是数据描述符）；3.13+ 新增可读写 `__name__` |
| `setattr` | `setattr(obj, name, value, /)` | 动态设置属性，返回 `None` |
| `staticmethod` | `staticmethod(function, /)` | 创建不绑定实例/类的静态方法（3.10+ 对象本身可直接调用） |
| `super` | `super()`、`super(type, /)`、`super(type, obj_or_type, /)` | 按 MRO 返回后续代理；3.14+ 支持 `copy` 与 `pickle` |
| `type` | `type(obj, /)`、`type(name, bases, dict, /, **kwds)` | 获取精确类型或动态创建类（`**kwds` 透传给 `__init_subclass__`） |
| `vars` | `vars()`、`vars(obj, /)` | 无参行为跟随 `locals()`；有参返回 `obj.__dict__` |

### 10.2 动态执行、导入、帮助与调试（6 个）

| 名称 | 签名 | 作用与关键注意点 |
|---|---|---|
| `breakpoint` | `breakpoint(*args, **kwargs)` | 进入调试器，默认调用 `sys.breakpointhook()`；设 `PYTHONBREAKPOINT=0` 禁用 |
| `compile` | `compile(source, filename, mode, flags=0, dont_inherit=False, optimize=-1)` | 将源码或 AST 编译为 code object（`mode` 为 `'exec'` / `'eval'` / `'single'`） |
| `eval` | `eval(source, /, globals=None, locals=None)` | 求值单个表达式并返回结果；3.13+ `globals`/`locals` 支持关键字传参 |
| `exec` | `exec(source, /, globals=None, locals=None, *, closure=None)` | 执行语句块并返回 `None`；3.13+ `globals`/`locals` 支持关键字传参 |
| `help` | `help()`、`help(request)` | 启动交互式帮助或输出对象帮助文档 |
| `__import__` | `__import__(name, globals=None, locals=None, fromlist=(), level=0)` | `import` 语句底层钩子；日常代码应使用 `importlib.import_module()` |

### 10.3 迭代、异步迭代与聚合（17 个）

| 名称 | 签名 | 作用与关键注意点 |
|---|---|---|
| `aiter` | `aiter(async_iterable, /)` | 获取异步迭代器（无双参数哨兵形式） |
| `anext` | `anext(async_iterator[, default], /)` | 获取异步迭代器下一项，返回可等待对象 |
| `all` | `all(iterable, /)` | 所有元素为真时返回 `True`；空迭代对象返回 `True`（短路） |
| `any` | `any(iterable, /)` | 任意元素为真时返回 `True`；空迭代对象返回 `False`（短路） |
| `enumerate` | `enumerate(iterable, start=0)` | 惰性产生 `(序号, 元素)` 二元组 |
| `filter` | `filter(function, iterable, /)` | 惰性过滤；`function=None` 时保留所有真值元素 |
| `iter` | `iter(obj, /)`、`iter(callable, sentinel, /)` | 创建迭代器，或反复调用无参 `callable` 直至返回 `sentinel` |
| `len` | `len(obj, /)` | 调用 `__len__()` 返回非负整数长度 |
| `map` | 3.13：`map(func, iter, *iters)`；3.14：增加 `strict=False` | 惰性映射；3.14+ 支持 `strict=True` 校验等长 |
| `max` | `max(iterable, /, *, key=None, default=...)`、`max(arg1, arg2, *args, key=None)` | 返回最大元素；单迭代对象为空且未传 `default` 时抛 `ValueError` |
| `min` | `min(iterable, /, *, key=None, default=...)`、`min(arg1, arg2, *args, key=None)` | 返回最小元素；规则同 `max` |
| `next` | `next(iterator[, default], /)` | 获取下一项；耗尽且无 `default` 时抛 `StopIteration` |
| `range` | `range(stop, /)`、`range(start, stop[, step], /)` | 不可变惰性整数序列，支持 `in`、`len` 与切片 |
| `reversed` | `reversed(seq, /)` | 返回反向迭代器（要求实现 `__reversed__` 或序列协议） |
| `sorted` | `sorted(iterable, /, *, key=None, reverse=False)` | 返回新的稳定排序 `list`（Timsort） |
| `sum` | `sum(iterable, /, start=0)` | 数值求和；禁止用于拼接字符串（应用 `"".join()`）；3.14 改进复数精度 |
| `zip` | `zip(*iterables, strict=False)` | 并行组合；默认按最短截断，`strict=True` 检查等长 |

### 10.4 数值、字符、字符串与对象表示（17 个）

| 名称 | 签名 | 作用与关键注意点 |
|---|---|---|
| `abs` | `abs(number, /)` | 绝对值；复数返回模长 |
| `ascii` | `ascii(obj, /)` | 类似 `repr()`，但非 ASCII 字符转为 `\x`/`\u`/`\U` 转义 |
| `bin` | `bin(integer, /)` | 转为带 `0b` 前缀的二进制字符串 |
| `bool` | `bool(obj=False, /)` | 按真值规则转换；3.14+ `bool(NotImplemented)` 抛 `TypeError` |
| `chr` | `chr(codepoint, /)` | Unicode 码点（`0`–`0x10FFFF`）转单字符 |
| `complex` | `complex(real=0, imag=0)`、`complex(string, /)` | 创建复数；3.14 弃用向 `real`/`imag` 传复数的旧行为 |
| `divmod` | `divmod(a, b, /)` | 返回 `(商, 余数)` 二元组 |
| `float` | `float(x=0.0, /)` | 转为浮点数（支持 `inf`、`-inf`、`nan` 字符串） |
| `format` | `format(value, format_spec="", /)` | 调用 `type(value).__format__(value, format_spec)` |
| `hex` | `hex(integer, /)` | 转为带 `0x` 前缀的十六进制字符串 |
| `int` | `int(x=0, /)`、`int(x, /, base=10)` | 转整数（浮点向零截断）；3.14 不再委托 `__trunc__()` |
| `oct` | `oct(integer, /)` | 转为带 `0o` 前缀的八进制字符串 |
| `ord` | `ord(character, /)` | 单字符转 Unicode 整数码点 |
| `pow` | `pow(base, exp, mod=None)` | 幂运算；三参执行模幂，支持 `exp < 0` 求模逆元 |
| `repr` | `repr(obj, /)` | 面向开发/调试的对象官方表示 |
| `round` | `round(number, ndigits=None)` | 舍入（银行家舍入法：半数向偶数舍入）；`ndigits` 可为负数 |
| `str` | `str(obj="")`、`str(bytes_or_buffer, encoding="utf-8", errors="strict")` | 构造文本或按编码解码缓冲区对象 |

### 10.5 容器、二进制数据与切片（9 个）

| 名称 | 签名 | 作用与关键注意点 |
|---|---|---|
| `bytearray` | `bytearray()`、`bytearray(iterable_of_ints)`、`bytearray(string, encoding[, errors])`、`bytearray(int)`、`bytearray(buffer)` | 可变字节序列；传入整数 `n` 生成 `n` 个零字节 |
| `bytes` | `bytes()`、`bytes(iterable_of_ints)`、`bytes(string, encoding[, errors])`、`bytes(int)`、`bytes(buffer)` | 不可变字节序列；传入整数 `n` 生成 `n` 个零字节 |
| `dict` | `dict(**kw)`、`dict(mapping, **kw)`、`dict(iterable, **kw)` | 哈希映射，保证插入顺序 |
| `frozenset` | `frozenset(iterable=(), /)` | 不可变集合，可哈希（可作字典键） |
| `list` | `list(iterable=(), /)` | 可变有序序列 |
| `memoryview` | `memoryview(obj)` | 零拷贝访问缓冲区协议对象；3.14+ 支持泛型下标 `memoryview[int]` |
| `set` | `set(iterable=(), /)` | 可变无序去重集合 |
| `slice` | `slice(stop, /)`、`slice(start, stop[, step], /)` | 构造切片对象（供下标协议与 `indices()` 使用） |
| `tuple` | `tuple(iterable=(), /)` | 不可变有序序列 |

### 10.6 输入、输出与文件（3 个）

| 名称 | 签名 | 作用与关键注意点 |
|---|---|---|
| `input` | `input(prompt="", /)` | 从标准输入读取一行（去掉末尾换行）并返回 `str` |
| `open` | `open(file, mode="r", buffering=-1, encoding=None, errors=None, newline=None, closefd=True, opener=None)` | 打开文件；文本模式强烈建议显式指定 `encoding="utf-8"` |
| `print` | `print(*objects, sep=" ", end="\n", file=None, flush=False)` | 将对象转为文本输出到目标流 |

### 10.7 高频内置函数实用示例与坑点

**真值测试**：`False`、`None`、`0`、`0.0`、`0j`、`""`、`b""`、`[]`、`()`、`{}`、`set()`、`range(0)` 为假；非空容器与非空字符串均为真（如 `bool("False")` 是 `True`）。

**数值截断、舍入、商余与进制转换**：

~~~python
int("101", 2)                  # 5
int("ff", 16)                  # 255
int(3.9)                       # 3（向零截断，非向下取整）
int(-3.9)                      # -3
divmod(17, 5)                  # (3, 2)
round(2.5), round(3.5)         # (2, 4)（银行家舍入法：半数向偶数舍入）
round(1234, -2)                # 1200
pow(3, -1, 11)                 # 4（3 * 4 ≡ 1 mod 11）
~~~

**`str`、`repr`、`ascii` 与字符码点**：

~~~python
ord("A")                       # 65
chr(65)                        # 'A'

text = "你好"
str(text)                      # 你好
repr(text)                     # "'你好'"
ascii(text)                    # "'\\u4f60\\u597d'"（打印输出为 '\u4f60\u597d'）
~~~

**聚合、过滤、联合类型判断与动态建类**：

~~~python
all(x > 0 for x in [1, 2, 3])            # True（空序列也为 True）
any(x > 5 for x in [1, 2, 3])            # False（空序列也为 False）
list(filter(None, [0, "", "ok", None]))  # ['ok']
list(enumerate(["a", "b"], start=1))     # [(1, 'a'), (2, 'b')]

# PEP 604：运行时支持 A | B 联合类型判断
isinstance(42, int | str)                # True

# type() 三参数动态创建类
DynamicModel = type("DynamicModel", (object,), {"version": 1})
~~~

**`iter` 哨兵形式与异步迭代 `aiter` / `anext`**：

~~~python
from functools import partial


with open("data.bin", "rb") as file:
    for block in iter(partial(file.read, 4096), b""):
        print(len(block))


async def read_first(async_stream) -> object:
    iterator = aiter(async_stream)
    return await anext(iterator, None)
~~~

**`sorted`、`max`/`min`、`zip(strict=True)`**：

~~~python
records = [
    {"name": "Alice", "score": 90},
    {"name": "Bob", "score": 80},
]

ranked = sorted(records, key=lambda item: item["score"], reverse=True)
best = max(records, key=lambda item: item["score"])
safe_empty = max([], default=None)

pairs = list(zip(["Alice", "Bob"], [20, 30], strict=True))
~~~

**`bytes`、`bytearray` 与 `memoryview` 零拷贝修改**：

~~~python
zeros = bytes(4)               # b'\x00\x00\x00\x00'（经典坑点：传整数不是转字符串！）
data = bytearray(b"abcdef")
view = memoryview(data)
view[1:4] = b"XYZ"
print(data)                    # bytearray(b'aXYZef')
~~~

**`open` 常用模式**：`r`（读）、`w`（截断写）、`a`（追加写）、`x`（独占新建，已存在则报错）、`b`（二进制）、`t`（文本，默认）、`+`（读写）。

### 10.8 内置异常继承层次主干

编写 `except` / `except*` 分支时，务必清楚 `BaseException` 与 `Exception` 的边界（常规业务捕获应基于 `Exception`，不要拦截退出与中断信号）：

~~~text
BaseException
├── SystemExit                 # sys.exit() 触发
├── KeyboardInterrupt          # Ctrl+C 中断触发
├── GeneratorExit              # 生成器/协程 close() 触发
├── BaseExceptionGroup         # 可包含 BaseException 的异常组
└── Exception                  # 常规业务与运行时异常的推荐基类
    ├── ArithmeticError        # ZeroDivisionError, OverflowError, FloatingPointError
    ├── AssertionError
    ├── AttributeError
    ├── EOFError
    ├── ExceptionGroup         # 仅包含 Exception 的异常组（配合 except*）
    ├── ImportError            # ModuleNotFoundError
    ├── LookupError            # IndexError, KeyError
    ├── MemoryError
    ├── NameError              # UnboundLocalError
    ├── OSError                # FileNotFoundError, PermissionError, TimeoutError, ConnectionError
    ├── RuntimeError           # NotImplementedError, RecursionError
    ├── StopIteration
    ├── StopAsyncIteration
    ├── SyntaxError            # IndentationError -> TabError
    ├── TypeError
    ├── ValueError             # UnicodeError
    └── Warning                # DeprecationWarning, SyntaxWarning, RuntimeWarning, UserWarning
~~~

---

## 11. Python 3.13 与 3.14 核心差异总览

| 特性 / 行为 | Python 3.13 | Python 3.14 |
|---|---|---|
| 类型参数默认值（PEP 696） | 新增 `[T = int]`、`[*Ts = ...]`、`[**P = ...]` | 沿用 |
| `@warnings.deprecated`（PEP 702） | 新增静态与运行时双重弃用装饰器 | 沿用 |
| `locals()` / 无参 `vars()`（PEP 667） | 函数优化作用域返回独立快照字典 | 沿用 |
| `eval()` / `exec()` | `globals`、`locals` 支持关键字传参 | 沿用 |
| `property.__name__` | 新增且可读写 | 沿用 |
| `classmethod` 包装其他描述符 | 已移除 | 沿用 |
| t-string 模板字符串（PEP 750） | 不支持 | 新增 `t"..."` / `rt"..."` 返回 `Template` |
| 无括号多异常捕获（PEP 758） | 语法错误 | 新增 `except E1, E2:` 与 `except* E1, E2:`（不带 `as`） |
| 注解求值模型（PEP 649 / 749） | 默认立即求值 | 默认延迟求值（`__annotate__` 与 `annotationlib`） |
| `finally` 中 `return`/`break`/`continue`（PEP 765） | 允许且无编译期警告 | 发出 `SyntaxWarning` |
| `map(strict=...)` | 不支持 | 新增 `strict=False` 关键字参数 |
| `int()` 与 `__trunc__()` | 弃用回退阶段 | 不再委托 `__trunc__()` |
| `complex(real, imag)` 传复数 | 旧行为 | 进入弃用警告 |
| `sum()` 数值精度 | 浮点求和精度改进（Neumaier） | 复数求和改用专门高精度算法 |
| `super` 对象 | 普通代理，不可复制/序列化 | 支持 `copy` 与 `pickle` |
| `memoryview` | 不支持泛型下标 | 支持 `memoryview[T]` 泛型下标 |
| `bool(NotImplemented)` | 发出 `DeprecationWarning` | 抛出 `TypeError` |

**跨 3.13 / 3.14 兼容写法提示**：

- 需要严格等长映射时，用 `zip(..., strict=True)` 替代 3.14 专属的 `map(..., strict=True)`：

  ~~~python
  result = [fn(a, b) for a, b in zip(left, right, strict=True)]
  ~~~

- 需要兼容 3.13 时，多异常捕获仍应保留括号 `except (ValueError, TypeError):`。

---

## 12. 工程安全铁律与常见错误速查

### 12.1 工程安全铁律

1. 绝不向 `eval()`、`exec()` 或动态 `compile()` 传递不可信输入（有限字面量解析改用 `ast.literal_eval()`）。
2. 外部输入驱动 `getattr()` / `setattr()` 时必须经过显式允许列表校验。
3. 生产环境业务校验与鉴权禁止使用 `assert`（`-O` 模式会被完全移除）。
4. 文本文件 `open()` 显式指定 `encoding="utf-8"`，避免跨平台默认编码差异。
5. 不把 `id()` 当作持久化主键，不把 `dir()` 当作稳定公共 API 清单，不把可变对象用作字典键或集合元素。

### 12.2 常见错误速查表

| 常见错误 | 正确做法 |
|---|---|
| 用 `is` 比较普通值（整数/字符串） | 用 `==`；仅对 `None` 等单例使用 `is` / `is not` |
| 认为 `b = a` 会复制对象 | 按需使用切片、`copy.copy()` 或 `copy.deepcopy()` |
| 使用可变默认参数 `def f(x=[])` | 使用 `None` 哨兵并在函数体内初始化 |
| 用 `hasattr()` 做异常诊断 | 直接读取属性并捕获 `AttributeError` |
| 以为只读 `@property` 是非数据描述符 | 只读 `property` 也是数据描述符，优先于实例 `__dict__` |
| 用 `type(obj) is T` 判断子类 | 使用 `isinstance(obj, T)` |
| 用 `sum()` 拼接字符串 | 使用 `"".join(strings)` |
| 忘记 `zip()` 默认按最短截断 | 等长数据并行处理使用 `zip(..., strict=True)` |
| 以为 `bytes(5)` 等价于 `b"5"` | `bytes(5)` 生成 5 个零字节；字符串编码用 `"5".encode()` |
| 误以为生成器已立即执行 | 显式迭代或消费（如 `list(gen)`） |
| 在 `finally` 中写 `return`/`break`/`continue` | 让异常正常传播，清理资源不改写控制流 |
| 把 `match` 中的 `case NAME:` 当常量匹配 | 使用字面量或限定名称（如 `Color.RED`） |
| 修改函数内 `locals()` 期望改变局部变量 | 3.13+ 为快照；动态执行显式传入命名空间字典 |
| 在 `r"..."` 中多写双反斜杠或结尾放单 `\` | 写 `r"C:\dir\file"`，末尾需反斜杠时用普通字符串拼接 |
| 认为类型注解自动在运行时校验 | 配合静态类型检查器（mypy/pyright）或显式运行时校验 |

---

## 13. 内置与标准库装饰器及配套工具

### 13.1 术语辨析：装饰器（`@decorator`）vs 注解（`: Type`）

与 Java/Kotlin/TypeScript 等语言不同，Python 将两者严格区分：

- **装饰器（Decorator）**：写作 `@expr`，本质是编译后对函数或类执行包装转换的语法（完整自定义语法见 [6.5](#6-函数作用域装饰器与泛型语法)）。语言仅内置 3 个装饰器，其余如 `@overload`、`@override`、`@dataclass`、`@abstractmethod` 等均由标准库模块提供。
- **注解（Annotation）**：写作 `x: int`、`def f(a: str) -> bool:`，用于附着类型或元数据，默认不改变运行时逻辑（见 [4.4](#4-简单语句)、[6.6](#6-函数作用域装饰器与泛型语法)、[6.7](#6-函数作用域装饰器与泛型语法)）。

### 13.2 内置与标准库装饰器完整速查表

#### 1. 语言内置装饰器（`builtins`，无需导入）

| 装饰器 | 适用对象 | 作用与关键注意点 |
|---|---|---|
| `@property` | 实例方法 | 创建数据描述符只读属性；配合 `@name.setter`、`@name.deleter`、`@name.getter` 扩展 |
| `@classmethod` | 类内方法 | 首参绑定为类 `cls`，用于替代构造器或类状态访问 |
| `@staticmethod` | 类内方法 | 不绑定 `self` 或 `cls`，与类语义相关的独立函数 |

#### 2. 类型系统与弃用标记装饰器（`typing` / `warnings`）

| 装饰器 | 来源模块 / 版本 | 作用与关键注意点 |
|---|---|---|
| `@overload` | `typing` | 声明多组静态重载签名；必须紧跟一个**不带 `@overload`** 的最终实现函数 |
| `@override` | `typing`（3.12+ PEP 698） | 声明子类方法重写父类方法；若父类不存在同名方法，静态检查器直接报错 |
| `@final` | `typing` | 修饰类时禁止继承；修饰方法时禁止子类重写（静态检查生效，运行时不强制抛错） |
| `@runtime_checkable` | `typing` | 使 `typing.Protocol` 支持运行时 `isinstance()` / `issubclass()` 结构化检查 |
| `@dataclass_transform(...)` | `typing`（3.11+ PEP 681） | 告知静态类型检查器自定义类装饰器/元类/基类具备类 `@dataclass` 的字段生成行为 |
| `@no_type_check` | `typing` | 指示静态类型检查器跳过被修饰函数或类的全部类型注解检查 |
| `@no_type_check_decorator` | `typing` | 标记自定义装饰器本身不触发静态类型检查 |
| `@type_check_only` | `typing`（仅 `.pyi` 存根） | 标记仅存在于类型存根中的虚拟类/函数；**运行时 `typing` 模块中不存在，不可在 `.py` 直接导入** |
| `@deprecated("msg")` | `warnings`（3.13+ PEP 702） | 同时触发静态检查器弃用提示与运行时 `DeprecationWarning`；支持修饰类、函数、方法与 `@overload` |

#### 3. 类构建、抽象接口与枚举装饰器（`dataclasses` / `abc` / `functools` / `enum`）

| 装饰器 | 来源模块 / 版本 | 作用与关键注意点 |
|---|---|---|
| `@dataclass(...)` | `dataclasses` | 自动生成 `__init__`、`__repr__`、`__eq__` 等；推荐按需开启 `slots=True`、`frozen=True`、`kw_only=True` |
| `@abstractmethod` | `abc` | 声明抽象方法（须配合 `ABC`/`ABCMeta`）；与其他描述符叠加时**必须放在最内层** |
| `@total_ordering` | `functools` | 定义 `__eq__` 及 `<`/`<=`/`>`/`>=` 中任意一个，自动补全其余比较方法 |
| `@unique` | `enum` | 禁止枚举类中出现相同成员值（杜绝隐式别名） |
| `@verify(...)` | `enum`（3.11+） | 按 `UNIQUE`、`CONTINUOUS`、`NAMED_FLAGS` 约束校验枚举值完整性 |
| `@enum.property` | `enum`（3.11+） | 专用于 `Enum` 类的属性装饰器，避免与同名枚举成员冲突 |
| `@member` / `@nonmember` | `enum`（3.11+） | 显式声明枚举类体内的对象作为/不作为枚举成员 |
| `@global_enum` | `enum`（3.11+） | 将枚举成员名直接导出至模块全局命名空间 |

#### 4. 函数包装、缓存与单分派装饰器（`functools`）

| 装饰器 | 来源模块 / 版本 | 作用与关键注意点 |
|---|---|---|
| `@wraps(wrapped)` | `functools` | 编写自定义装饰器时复制原函数 `__name__`、`__doc__`、`__annotations__`、`__wrapped__` |
| `@cache` | `functools`（3.9+） | 无界内存记忆化缓存（等价于 `@lru_cache(maxsize=None)`）；实参须可哈希 |
| `@lru_cache(maxsize=128, typed=False)` | `functools` | 带 LRU 上限的缓存；提供 `.cache_info()` / `.cache_clear()`；**慎用于实例方法**（缓存持有 `self` 易致内存泄漏） |
| `@cached_property` | `functools` | 非数据描述符：首次访问计算并缓存到实例 `__dict__`；`del obj.prop` 可清除缓存 |
| `@singledispatch` | `functools` | 按第一个位置参数的运行时类型分派函数实现；配合 `@fn.register` 注册分支 |
| `@singledispatchmethod` | `functools` | 方法版单分派，按 `self`/`cls` 后的第一个非绑定参数类型分派 |

#### 5. 上下文管理、生命周期与测试装饰器（`contextlib` / `atexit` / `unittest` / `types`）

| 装饰器 | 来源模块 / 版本 | 作用与关键注意点 |
|---|---|---|
| `@contextmanager` | `contextlib` | 将含单个 `yield` 的生成器转为同步上下文管理器；清理代码务必放进 `try / finally` |
| `@asynccontextmanager` | `contextlib` | 将含单个 `yield` 的异步生成器转为 `async with` 上下文管理器 |
| `@atexit.register` | `atexit` | 注册解释器正常退出时按 LIFO 顺序执行的清理回调 |
| `@skip` / `@skipIf` / `@skipUnless` / `@expectedFailure` | `unittest` | 单元测试条件跳过与预期失败标记 |
| `@patch(...)` / `@patch.object(...)` | `unittest.mock` | 在测试方法或测试类生命周期内临时替换目标对象 |
| `@types.coroutine` | `types` | 将旧式基于生成器的协程标记为可 `await`（历史兼容） |

### 13.3 核心标准库装饰器实战示例与坑点

#### 1. `@overload`（多签名重载）与 Python 3.13 `@warnings.deprecated`

~~~python
from typing import overload
from warnings import deprecated


@overload
def parse_id(raw: int) -> int: ...


@overload
def parse_id(raw: str) -> str: ...


@overload
@deprecated("传入 None 已弃用，请改用显式默认值")
def parse_id(raw: None) -> None: ...


# 真实运行时实现必须位于所有 @overload 之后，且自身不加 @overload
def parse_id(raw: int | str | None) -> int | str | None:
    return raw
~~~

- 运行时每个 `@overload` 都会被后续最终实现覆盖，但可通过 `typing.get_overloads(parse_id)` 反射读取所有重载签名。

#### 2. `@abstractmethod`、`@override`、`@final` 与叠加顺序

~~~python
from abc import ABC, abstractmethod
from typing import final, override


class Storage(ABC):
    # 与 @classmethod / @staticmethod / @property 叠加时，@abstractmethod 必须在最内层
    @classmethod
    @abstractmethod
    def scheme(cls) -> str:
        ...

    @property
    @abstractmethod
    def readonly(self) -> bool:
        ...


@final
class MemoryStorage(Storage):
    @classmethod
    @override
    def scheme(cls) -> str:
        return "memory"

    @property
    @override
    def readonly(self) -> bool:
        return False
~~~

#### 3. `@dataclass`、`@total_ordering` 与 `@runtime_checkable`

~~~python
from dataclasses import dataclass
from functools import total_ordering
from typing import Protocol, runtime_checkable


@runtime_checkable
class Closable(Protocol):
    def close(self) -> None: ...


@total_ordering
@dataclass(frozen=True, slots=True, kw_only=True)
class Version:
    major: int
    minor: int

    def __lt__(self, other: object) -> bool:
        if not isinstance(other, Version):
            return NotImplemented
        return (self.major, self.minor) < (other.major, other.minor)
~~~

#### 4. `@lru_cache`、`@cached_property` 与 `@singledispatch`

~~~python
from functools import cached_property, lru_cache, singledispatch


@lru_cache(maxsize=256)
def fib(n: int) -> int:
    return n if n < 2 else fib(n - 1) + fib(n - 2)


class Report:
    def __init__(self, rows: list[int]) -> None:
        self.rows = rows

    @cached_property
    def total(self) -> int:
        # 仅在首次读取时计算，结果缓存至实例 __dict__（要求实例支持 __dict__）
        return sum(self.rows)


@singledispatch
def serialize(value: object) -> str:
    return repr(value)


@serialize.register
def _(value: int | float) -> str:
    return f"num:{value}"


@serialize.register
def _(value: list) -> str:
    return ",".join(serialize(item) for item in value)
~~~

#### 5. `@contextmanager` 与 `@asynccontextmanager`

~~~python
from collections.abc import AsyncIterator, Iterator
from contextlib import asynccontextmanager, contextmanager


@contextmanager
def managed_lock(lock) -> Iterator[None]:
    lock.acquire()
    try:
        yield
    finally:
        # 必须放在 finally 中，否则 with 块内抛异常会跳过释放逻辑
        lock.release()


@asynccontextmanager
async def managed_session(client) -> AsyncIterator[object]:
    session = await client.open()
    try:
        yield session
    finally:
        await session.close()
~~~

#### 6. `@enum.unique` 与 `@enum.verify`

~~~python
from enum import CONTINUOUS, IntEnum, unique, verify


@unique
@verify(CONTINUOUS)
class Step(IntEnum):
    INIT = 1
    RUN = 2
    DONE = 3
~~~

### 13.4 其他高频配套标准库工具

以下工具不属于内置函数，但与核心语法、反射和 3.14 新特性配合最紧密：

| 工具 | 用途 |
|---|---|
| `operator.attrgetter()` | 高效按属性读取（适合 `sorted()`、`map()`） |
| `operator.itemgetter()` | 高效按下标或键读取 |
| `operator.methodcaller()` | 动态调用指定名称的方法 |
| `inspect.getattr_static()` / `getmembers_static()` | 不触发描述符与 `__getattr__` 的静态成员检查 |
| `inspect.signature()` | 检查可调用对象的完整参数签名 |
| `ast.literal_eval()` | 安全解析受限 Python 字面量表达式 |
| `importlib.import_module()` | 推荐的动态导入接口 |
| `string.templatelib`（3.14+） | 处理 `t"..."` 模板字符串的 `Template` 与 `Interpolation` |
| `annotationlib`（3.14+） | 以不同格式检查延迟求值的对象注解 |

---

## 14. 文档集拆分建议

若后续需要扩展每个专题的深度细节，建议拆分为以下目录结构长期维护：

~~~text
docs/07_语言参考与架构图/Python3.13+/
├── README.md
├── 00-范围与版本约定.md
├── 01-词法分析与字面量.md
├── 02-表达式与运算符.md
├── 03-简单语句.md
├── 04-复合语句.md
├── 05-函数、作用域与泛型.md
├── 06-类、描述符与对象模型.md
├── 07-属性反射与动态访问.md
├── 08-导入系统语法.md
├── 09-内置函数总览.md
├── 10-Python-3.13-3.14版本差异.md
└── 11-安全铁律与错误速查.md
~~~
