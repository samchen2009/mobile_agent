---
name: mobile-agent-cli
description: Invoke MobileAgent / UIAutomator via mobile_agent_cli.py (connect device, click, app-start, search, dump, etc.). For cross-platform UI automation and business-layer encapsulation; backend can be uiautomator_android.
---

# mobile_agent_cli usage

This layer corresponds to **MobileAgent / UIAutomator**, providing a unified business API on top of device connection. See `requirements.txt` for dependencies (includes uiautomator_android).

## How to run

From the repo root (or with PYTHONPATH including mobile_agent and uiautomator_android):

```bash
PYTHONPATH=. python -m mobile_agent.mobile_agent_cli --help
PYTHONPATH=. python -m mobile_agent.mobile_agent_cli --device 192.168.1.100:5555 click --text "登录"
PYTHONPATH=. python -m mobile_agent.mobile_agent_cli app-start com.xunmeng.pinduoduo
PYTHONPATH=. python -m mobile_agent.mobile_agent_cli app-current --json
PYTHONPATH=. python -m mobile_agent.mobile_agent_cli dump --output hierarchy.xml
```

You can also run from the mobile_agent directory:

```bash
python mobile_agent_cli.py dump --output hierarchy.xml
```

Alias: `python -m mobile_agent.cli` is the same as `mobile_agent_cli`.

## Common subcommands

| Subcommand | Description |
|------------|-------------|
| `click` | Click (--text / --resource-id / --x --y) |
| `longpress` | Long press |
| `wait` | Wait for element |
| `set-text` / `send-keys` | Input text |
| `swipe` / `drag` | Swipe / drag |
| `press` | Key press (back/home/menu, etc.) |
| `app-start` | Start app |
| `app-stop` / `app-current` / `app-wait` | App lifecycle |
| `screenshot` | Screenshot |
| `shell` | Shell command |
| `window-size` | Screen width/height |
| `dump` | Dump hierarchy (--mode current\|all\|several; --output to save XML) |
| `element-exists` / `get-text` / `get-window-name` | Query |

## Global options

- `--device`, `-d`: Android device serial or IP:port; omit for auto-detect.
- `--json`: Output JSON.

## ensure_*_page (generic “go to page and return key elements”)

These are **mobile_agent** generic implementations: **dump current page → parse hierarchy → return key elements (bounds/center/resource_id)**. If an app has a different layout, override the corresponding method in a subclass.

| Method | Description | result fields |
|--------|-------------|---------------|
| `ensure_search_page(app=..., package=...)` | Open app (optional), dump, parse search box/button; if only “search” entry is found, click then dump again | `search_input`, `search_button`, `search_entry` |
| `ensure_login_page(app=..., package=...)` | Ensure on login page; parse username, password, login button | `username_input`, `password_input`, `login_button` |
| `ensure_video_page(app=..., package=...)` | Ensure on video/play page; parse play button, etc. | `play_button` |
| `ensure_pay_page(app=..., package=...)` | Ensure on pay page; parse pay button, etc. | `pay_button`, `amount` |

Each element is `{bounds, center, resource_id, text, content_desc}` and can be used by `search(..., search_input=..., search_button=...)` etc. for coordinate or resource_id operations.

## Search flow (search)

Typical app search: **(1)** With search box + button, tap box → search intermediate page, tap button → result page; **(2)** **Search intermediate page** has focus in input; **(3)** Send text or tap box to open keyboard; **(4)** Optionally tap “Done” to dismiss keyboard; **(5)** Tap “Search” to go to results.  
Call `ensure_search_page(app=..., package=...)` first to get `search_input`/`search_button`, then `search(keyword, search_input=..., search_button=...)`. This layer’s `search` prefers center or resource_id of `search_input`/`search_button`. Use `clear=False` to avoid clear-broadcast errors on some apps.

## dump modes

`dump` supports three modes (`--mode`):

| Mode | Description | Use when |
|------|-------------|----------|
| `current` | Dump only the current visible screen (default) | Target info is on current page |
| `all` | Scroll to bottom, dump each screen, until `--no-new-limit` consecutive scrolls with no new content or until `--end-marker` text appears | Target is full list |
| `several` | Scroll `--scroll-count` times (default 3), dump each time | Target may need a few scrolls |

- `--scroll-count N`: For `several`, number of scrolls (default 3).
- `--no-new-limit N`: For `all`, stop after this many scrolls with no new content (default 5).
- `--end-marker "text"`: For `all`, stop when this text appears on screen.

For `all` / `several`, result includes `xml` (last screen) and `xml_list` (ordered list of screen XMLs). `--output FILE` saves the last screen; use `--json` for full data.

## Dependencies

See `requirements.txt`. Runtime needs at least one backend (e.g. uiautomator_android).
