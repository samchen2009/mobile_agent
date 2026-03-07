# mobile_agent

## 目标

- **定义「操作指令」层**：mobile_agent 是一套与设备无关的业务操作指令，只知通过「可操作 App 的抽象」（driver）执行动作，**没有手机、设备、平台概念**。
- **统一驱动契约**：在本仓库内定义统一的 uiautomator 接口（`UiautomatorDriver` Protocol），约定 click、wait、app_start、screenshot 等原子能力及返回格式；各平台（uiautomator_android / ios / harmony）在各自仓库实现该接口。
- **对外入口统一**：通过 UIAutomator 单例与模块级 API（`ua.init()`、`ua.play()`、`ua.open_app()` 等）对外暴露能力；调用方无需传 device/driver，在实现内从单例取 driver 执行。
- **支持链式基础操作**：UIAutomator 实例支持 `click().wait_for_ready().click()` 等链式写法，仅对基础操作（click、wait、wait_to_*、wait_for_ready）做链式，业务编排由模块级 API 或上层 app_skills 完成。
- **为 app_skills 提供稳定 API**：open_app、search、play、get_page_type、dismiss_popup、invoke 等业务 API 保持稳定，供上层按应用定制的 skill 复用与扩展。

## 在整体架构中的位置

- **Layer 1**：各平台驱动（uiautomator_android / ios / harmony）——原子操作与统一 JSON 返回。
- **Layer 2**：mobile_agent——本仓库，操作指令 + 统一 driver 接口 + UIAutomator 单例与模块级 API。
- **Layer 3**：app_skills——按应用封装（如 iqiyi_skills、xianyu_skills），可覆盖或扩展 Layer 2 的 API。

## 仓库结构

```
mobile_agent/
├── README.md       # 本文件
├── mobile_agent.py # ok/err 工具 + 业务指令（open_app、search、play、invoke 等）
├── uiautomator.py  # UIAutomator 单例、init()、链式基础操作
├── cli.py          # 命令行入口，可直接执行各 API
└── __init__.py     # 导出 UIAutomator、init、err_result、ok_result 等
```

## 命令行（CLI）

在仓库根目录执行，通过统一层调用各 API（支持 Android，可选 `--device` 指定设备）：

```bash
PYTHONPATH=. python -m mobile_agent.mobile_agent_cli --help
PYTHONPATH=. python -m mobile_agent.mobile_agent_cli --device 192.168.1.100:5555 click --text "登录"
PYTHONPATH=. python -m mobile_agent.mobile_agent_cli app-start com.xunmeng.pinduoduo
PYTHONPATH=. python -m mobile_agent.mobile_agent_cli app-current --json
PYTHONPATH=. python -m mobile_agent.mobile_agent_cli dump --output hierarchy.xml
```

子命令：`click`、`longpress`、`wait`、`set-text`、`send-keys`、`swipe`、`drag`、`press`、`app-start`、`app-stop`、`app-current`、`app-wait`、`screenshot`、`shell`、`window-size`、`dump`、`element-exists`、`get-text`、`get-window-name`。

## 使用方式

**推荐：先 init 拿到 MobileAgent，再操作**

```python
from mobile_agent import init, MobileAgent

ma = init()   # 自动检测设备，返回 MobileAgent
# 或指定设备：ma = init(device="192.168.1.100:5555")

ma.getUIAutomator().dump()           # 底层 dump
ma.search("3CE")                     # 业务：搜索
ma.open_app("com.xunmeng.pinduoduo") # 业务：打开应用
ma.getUIAutomator().click(text="登录")
```

**兼容：模块级 API（需先 init，内部用全局单例）**

```python
from mobile_agent import init, open_app, search

init()  # 连接设备
open_app("com.example.app")
search("关键词")
```

## 依赖

- 仅定义接口，不依赖具体平台实现。
- 运行时若使用自动检测，需至少有一个平台包可用（如 `uiautomator_android`）；也可通过 `ua.init(driver=...)` 注入自建 driver。
