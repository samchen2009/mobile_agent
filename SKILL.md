---
name: mobile-agent-cli
description: 通过 mobile_agent_cli.py 调用 MobileAgent / UIAutomator（连接设备、click、app-start、search、dump 等）。适用于跨平台 UI 自动化、业务层封装，底层可接 uiautomator_android。
---

# mobile_agent_cli 用法

本层对应 **MobileAgent / UIAutomator**，在设备连接之上提供统一业务 API。依赖见 `requirements.txt`（含 uiautomator_android）。

## 运行方式

在仓库根目录（或 PYTHONPATH 含 mobile_agent、uiautomator_android）：

```bash
PYTHONPATH=. python -m mobile_agent.mobile_agent_cli --help
PYTHONPATH=. python -m mobile_agent.mobile_agent_cli --device 192.168.1.100:5555 click --text "登录"
PYTHONPATH=. python -m mobile_agent.mobile_agent_cli app-start com.xunmeng.pinduoduo
PYTHONPATH=. python -m mobile_agent.mobile_agent_cli app-current --json
PYTHONPATH=. python -m mobile_agent.mobile_agent_cli dump --output hierarchy.xml
```

在 mobile_agent 目录下也可直接运行：

```bash
python mobile_agent_cli.py dump --output hierarchy.xml
```

兼容入口：`python -m mobile_agent.cli` 等同于 `mobile_agent_cli`。

## 常用子命令

| 子命令 | 说明 |
|--------|------|
| `click` | 点击（--text / --resource-id / --x --y） |
| `longpress` | 长按 |
| `wait` | 等待元素 |
| `set-text` / `send-keys` | 输入文本 |
| `swipe` / `drag` | 滑动 / 拖拽 |
| `press` | 按键 back/home/menu 等 |
| `app-start` | 启动应用 |
| `app-stop` / `app-current` / `app-wait` | 应用生命周期 |
| `screenshot` | 截图 |
| `shell` | shell 命令 |
| `window-size` | 屏幕宽高 |
| `dump` | dump 层级（--mode current\|all\|several；--output 保存 XML） |
| `element-exists` / `get-text` / `get-window-name` | 查询 |

## 全局参数

- `--device`, `-d`：Android 设备序列号或 IP:port；省略则自动检测。
- `--json`：输出 JSON。

## ensure_*_page（通用「进入某页并返回关键元素」）

以下为 **mobile_agent** 内通用实现，基于 **dump 当前页 → 解析 hierarchy → 返回关键元素（bounds/center/resource_id）**。若某 App 页面结构特殊，可在子类覆盖对应方法。

| 方法 | 说明 | 返回 result 字段 |
|------|------|------------------|
| `ensure_search_page(app=..., package=...)` | 打开 app（可选）、dump、解析搜索框/搜索按钮；若仅发现「搜索」入口则点击后再 dump | `search_input`, `search_button`, `search_entry` |
| `ensure_login_page(app=..., package=...)` | 确保在登录页，解析用户名框/密码框/登录按钮 | `username_input`, `password_input`, `login_button` |
| `ensure_video_page(app=..., package=...)` | 确保在视频/播放页，解析播放按钮等 | `play_button` |
| `ensure_pay_page(app=..., package=...)` | 确保在支付页，解析支付按钮等 | `pay_button`, `amount` |

各元素为 `{bounds, center, resource_id, text, content_desc}`，可供后续 `search(..., search_input=..., search_button=...)` 等按坐标或 resource_id 操作。

## 搜索流程约定（search）

App 常见搜索行为：**(1)** 有搜索框+按钮时，点搜索框→进入搜索中间页，点按钮→直接进结果页；(2) **搜索中间页**焦点在输入框；(3) 直接 send text 或点框弹出键盘；(4) 可选点「完成」等收起键盘；(5) 点「搜索」按钮进结果页。  
先调用 `ensure_search_page(app=..., package=...)` 获取 `search_input`/`search_button`，再调用 `search(keyword, search_input=..., search_button=...)` 使用解析出的位置。本层 `search` 会优先用 `search_input`/`search_button` 的 center 或 resource_id。参数 `clear=False` 避免部分应用清空广播报错。

## dump 模式

`dump` 支持三种模式（`--mode`）：

| 模式 | 说明 | 用途 |
|------|------|------|
| `current` | 只 dump 当前可见页（默认） | 明确目标信息就在当前页 |
| `all` | 不停下滑到底，每屏 dump，直到连续 `--no-new-limit` 次无新内容或出现 `--end-marker` 文案 | 目标信息是全部 |
| `several` | 下滑 `--scroll-count` 次（默认 3），每次 dump | 目标信息可能需要滑几次 |

- `--scroll-count N`：`several` 时下滑次数（默认 3）。
- `--no-new-limit N`：`all` 时连续几次无新内容则停（默认 5）。
- `--end-marker "文案"`：`all` 时页面出现该文案即停止。

`all` / `several` 时返回的 result 含 `xml`（最后一屏）和 `xml_list`（按顺序的每屏 XML 列表）。`--output FILE` 保存的是最后一屏；完整数据可用 `--json` 查看。

## 依赖

见 `requirements.txt`。运行时需至少一个底层实现（如 uiautomator_android）。
