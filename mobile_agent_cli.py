#!/usr/bin/env python3
"""
MobileAgent / UIAutomator 命令行：通过 mobile_agent_cli.py 调用 UIAutomator 各 API。
支持 Android（可选 --device）；后续可扩展 iOS/Harmony。

用法示例:
  PYTHONPATH=. python -m mobile_agent.mobile_agent_cli --device 192.168.1.100:5555 click --text "登录"
  PYTHONPATH=. python -m mobile_agent.mobile_agent_cli app-start com.xunmeng.pinduoduo
  python mobile_agent_cli.py dump --output hierarchy.xml   # 在 mobile_agent 目录下
"""

import argparse
import sys
from pathlib import Path

# 若直接运行本文件（如在 mobile_agent 目录下），把仓库根加入 path
_cli_dir = Path(__file__).resolve().parent
_repo_root = _cli_dir.parent
if _repo_root not in sys.path:
    sys.path.insert(0, str(_repo_root))

import json
from typing import Any, Callable, Optional


def _ok(result: Any = None) -> dict:
    return {"ok": True, "result": result}


def _err(msg: str, detail: Optional[str] = None) -> dict:
    out = {"ok": False, "error": msg}
    if detail:
        out["detail"] = detail
    return out


def _init_device(device: Optional[str]) -> dict:
    """初始化设备并设置 UIAutomator 单例。"""
    if device:
        try:
            from uiautomator_android import UIAutomatorAndroid
            dev = UIAutomatorAndroid(device)
            out = dev.connect()
            if not out.get("ok"):
                return out
            from mobile_agent.uiautomator import UIAutomator
            UIAutomator.init(device=dev)
            return _ok()
        except Exception as e:
            return _err(type(e).__name__, str(e))
    try:
        from mobile_agent import init
        init()
        return _ok()
    except Exception as e:
        return _err(type(e).__name__, str(e))


def _selector_kw(args: argparse.Namespace) -> dict:
    kw = {}
    if getattr(args, "text", None) is not None:
        kw["text"] = args.text
    if getattr(args, "text_contains", None) is not None:
        kw["text_contains"] = args.text_contains
    if getattr(args, "resource_id", None) is not None:
        kw["resource_id"] = args.resource_id
    if getattr(args, "description", None) is not None:
        kw["description"] = args.description
    if getattr(args, "class_name", None) is not None:
        kw["class_name"] = args.class_name
    if getattr(args, "instance", None) is not None:
        kw["instance"] = args.instance
    return kw


def cmd_click(u: Any, args: argparse.Namespace) -> dict:
    if getattr(args, "x", None) is not None and getattr(args, "y", None) is not None:
        u.click(x=args.x, y=args.y)
    else:
        kw = _selector_kw(args)
        if not kw:
            return _err("selector_required", "需要 --text / --resource-id / --description / --class-name 或 --x --y")
        u.click(**kw)
    return u.last_result


def cmd_longpress(u: Any, args: argparse.Namespace) -> dict:
    duration = getattr(args, "duration", 0.5)
    if getattr(args, "x", None) is not None and getattr(args, "y", None) is not None:
        u.longpress(x=args.x, y=args.y, duration=duration)
    else:
        kw = _selector_kw(args)
        if not kw:
            return _err("selector_required", "需要选择器或 --x --y")
        u.longpress(duration=duration, **kw)
    return u.last_result


def cmd_wait(u: Any, args: argparse.Namespace) -> dict:
    kw = _selector_kw(args)
    if not kw:
        return _err("selector_required", "需要 --text / --resource-id / --description / --class-name 之一")
    kw["timeout"] = getattr(args, "timeout", 10.0)
    u.wait(**kw)
    return u.last_result


def cmd_set_text(u: Any, args: argparse.Namespace) -> dict:
    kw = _selector_kw(args)
    if not kw:
        return _err("selector_required", "需要选择器以定位输入框")
    value = getattr(args, "value", None) or getattr(args, "text", "")
    u.set_text(value, **kw)
    return u.last_result


def cmd_send_keys(u: Any, args: argparse.Namespace) -> dict:
    value = getattr(args, "value", None) or getattr(args, "text", "")
    clear = getattr(args, "clear", False)
    u.send_keys(value, clear=clear)
    return u.last_result


def cmd_swipe(u: Any, args: argparse.Namespace) -> dict:
    u.swipe(args.fx, args.fy, args.tx, args.ty, duration=getattr(args, "duration", 0.1), steps=getattr(args, "steps", None))
    return u.last_result


def cmd_drag(u: Any, args: argparse.Namespace) -> dict:
    u.drag(args.sx, args.sy, args.ex, args.ey, duration=getattr(args, "duration", 0.5))
    return u.last_result


def cmd_press(u: Any, args: argparse.Namespace) -> dict:
    u.press(key=getattr(args, "key", "back"))
    return u.last_result


def cmd_app_start(u: Any, args: argparse.Namespace) -> dict:
    u.app_start(args.package, stop=getattr(args, "stop", False), activity=getattr(args, "activity", None), uri=getattr(args, "uri", None))
    return u.last_result


def cmd_app_stop(u: Any, args: argparse.Namespace) -> dict:
    u.app_stop(args.package)
    return u.last_result


def cmd_app_current(u: Any, args: argparse.Namespace) -> dict:
    u.app_current()
    return u.last_result


def cmd_app_wait(u: Any, args: argparse.Namespace) -> dict:
    u.app_wait(args.package, timeout=getattr(args, "timeout", 20.0), front=getattr(args, "front", True))
    return u.last_result


def cmd_screenshot(u: Any, args: argparse.Namespace) -> dict:
    path = getattr(args, "output", None) or getattr(args, "path", None)
    u.screenshot(path=path)
    return u.last_result


def cmd_shell(u: Any, args: argparse.Namespace) -> dict:
    cmd = args.cmd if isinstance(args.cmd, str) else " ".join(args.cmd)
    u.shell(cmd)
    return u.last_result


def cmd_window_size(u: Any, args: argparse.Namespace) -> dict:
    u.window_size()
    return u.last_result


def cmd_dump(u: Any, args: argparse.Namespace) -> dict:
    u.dump(
        format=getattr(args, "format", None),
        mode=getattr(args, "mode", "current"),
        scroll_count=getattr(args, "scroll_count", 3),
        no_new_limit=getattr(args, "no_new_limit", 5),
        end_marker=getattr(args, "end_marker", None),
    )
    out = u.last_result
    path = getattr(args, "output", None) or getattr(args, "path", None)
    if path and out.get("ok") and out.get("result", {}).get("xml"):
        with open(path, "w", encoding="utf-8") as f:
            f.write(out["result"]["xml"])
        n = len(out["result"].get("xml_list") or [out["result"]["xml"]])
        out = _ok({"saved": path, "size": len(out["result"]["xml"]), "pages": n})
    return out


def cmd_element_exists(u: Any, args: argparse.Namespace) -> dict:
    kw = _selector_kw(args)
    if not kw:
        return _err("selector_required", "需要至少一个选择器")
    kw["timeout"] = getattr(args, "timeout", 0)
    u.element_exists(**kw)
    return u.last_result


def cmd_get_text(u: Any, args: argparse.Namespace) -> dict:
    kw = _selector_kw(args)
    if not kw:
        return _err("selector_required", "需要至少一个选择器")
    u.get_text(**kw)
    return u.last_result


def cmd_get_window_name(u: Any, args: argparse.Namespace) -> dict:
    u.get_window_name()
    return u.last_result


def main() -> int:
    parser = argparse.ArgumentParser(description="MobileAgent / UIAutomator CLI")
    parser.add_argument("--device", "-d", default=None, help="设备：Android 序列号或 IP:port；省略则自动检测")
    parser.add_argument("--json", action="store_true", help="始终输出 JSON")
    sub = parser.add_subparsers(dest="command", required=True)

    p = sub.add_parser("click", help="点击元素或坐标")
    p.add_argument("--x", type=int, default=None)
    p.add_argument("--y", type=int, default=None)
    p.add_argument("--text", default=None)
    p.add_argument("--text-contains", dest="text_contains", default=None)
    p.add_argument("--description", default=None)
    p.add_argument("--resource-id", dest="resource_id", default=None)
    p.add_argument("--class-name", dest="class_name", default=None)
    p.add_argument("--instance", type=int, default=None)
    p.set_defaults(run=cmd_click)

    p = sub.add_parser("longpress", help="长按")
    p.add_argument("--x", type=int, default=None)
    p.add_argument("--y", type=int, default=None)
    p.add_argument("--text", default=None)
    p.add_argument("--text-contains", dest="text_contains", default=None)
    p.add_argument("--description", default=None)
    p.add_argument("--resource-id", dest="resource_id", default=None)
    p.add_argument("--class-name", dest="class_name", default=None)
    p.add_argument("--instance", type=int, default=None)
    p.add_argument("--duration", type=float, default=0.5)
    p.set_defaults(run=cmd_longpress)

    p = sub.add_parser("wait", help="等待元素出现")
    p.add_argument("--text", default=None)
    p.add_argument("--text-contains", dest="text_contains", default=None)
    p.add_argument("--description", default=None)
    p.add_argument("--resource-id", dest="resource_id", default=None)
    p.add_argument("--class-name", dest="class_name", default=None)
    p.add_argument("--timeout", type=float, default=10.0)
    p.set_defaults(run=cmd_wait)

    p = sub.add_parser("set-text", help="在匹配的输入框设置文本")
    p.add_argument("--value", "--text", dest="value", required=True)
    p.add_argument("--resource-id", dest="resource_id", default=None)
    p.add_argument("--description", default=None)
    p.add_argument("--class-name", dest="class_name", default=None)
    p.set_defaults(run=cmd_set_text)

    p = sub.add_parser("send-keys", help="向当前焦点输入文本")
    p.add_argument("--value", "--text", dest="value", required=True)
    p.add_argument("--clear", action="store_true")
    p.set_defaults(run=cmd_send_keys)

    p = sub.add_parser("swipe", help="滑动 (fx fy tx ty)")
    p.add_argument("fx", type=int)
    p.add_argument("fy", type=int)
    p.add_argument("tx", type=int)
    p.add_argument("ty", type=int)
    p.add_argument("--duration", type=float, default=0.1)
    p.add_argument("--steps", type=int, default=None)
    p.set_defaults(run=cmd_swipe)

    p = sub.add_parser("drag", help="拖拽 (sx sy ex ey)")
    p.add_argument("sx", type=int)
    p.add_argument("sy", type=int)
    p.add_argument("ex", type=int)
    p.add_argument("ey", type=int)
    p.add_argument("--duration", type=float, default=0.5)
    p.set_defaults(run=cmd_drag)

    p = sub.add_parser("press", help="按键 back/home/menu/enter 等")
    p.add_argument("key", nargs="?", default="back")
    p.set_defaults(run=cmd_press)

    p = sub.add_parser("app-start", help="启动应用")
    p.add_argument("package", help="包名")
    p.add_argument("--stop", action="store_true")
    p.add_argument("--activity", default=None)
    p.add_argument("--uri", default=None)
    p.set_defaults(run=cmd_app_start)

    p = sub.add_parser("app-stop", help="停止应用")
    p.add_argument("package")
    p.set_defaults(run=cmd_app_stop)

    sub.add_parser("app-current", help="当前前台应用").set_defaults(run=cmd_app_current)

    p = sub.add_parser("app-wait", help="等待应用启动")
    p.add_argument("package")
    p.add_argument("--timeout", type=float, default=20.0)
    p.add_argument("--front", type=lambda x: x.lower() == "true", default=True)
    p.set_defaults(run=cmd_app_wait)

    p = sub.add_parser("screenshot", help="截图")
    p.add_argument("--output", "--path", dest="output", default=None)
    p.set_defaults(run=cmd_screenshot)

    p = sub.add_parser("shell", help="执行 shell 命令")
    p.add_argument("cmd", nargs="+", help="命令与参数")
    p.set_defaults(run=cmd_shell)

    sub.add_parser("window-size", help="屏幕宽高").set_defaults(run=cmd_window_size)

    p = sub.add_parser("dump", help="dump 层级；--mode current|all|several；可选 --output 保存 XML")
    p.add_argument("--output", "--path", dest="output", default=None)
    p.add_argument("--format", default=None)
    p.add_argument("--mode", default="current", choices=("current", "all", "several"),
                   help="current=仅当前页；all=滑到底全部；several=滑几次")
    p.add_argument("--scroll-count", type=int, default=3, dest="scroll_count",
                   help="mode=several 时下滑次数")
    p.add_argument("--no-new-limit", type=int, default=5, dest="no_new_limit",
                   help="mode=all 时连续几次无新内容则停")
    p.add_argument("--end-marker", dest="end_marker", default=None,
                   help="mode=all 时遇到该文案即停止")
    p.set_defaults(run=cmd_dump)

    p = sub.add_parser("element-exists", help="元素是否存在")
    p.add_argument("--text", default=None)
    p.add_argument("--text-contains", dest="text_contains", default=None)
    p.add_argument("--description", default=None)
    p.add_argument("--resource-id", dest="resource_id", default=None)
    p.add_argument("--class-name", dest="class_name", default=None)
    p.add_argument("--timeout", type=float, default=0)
    p.set_defaults(run=cmd_element_exists)

    p = sub.add_parser("get-text", help="获取匹配元素文本")
    p.add_argument("--text", default=None)
    p.add_argument("--text-contains", dest="text_contains", default=None)
    p.add_argument("--description", default=None)
    p.add_argument("--resource-id", dest="resource_id", default=None)
    p.add_argument("--class-name", dest="class_name", default=None)
    p.set_defaults(run=cmd_get_text)

    sub.add_parser("get-window-name", help="当前窗口/页面名").set_defaults(run=cmd_get_window_name)

    args = parser.parse_args()
    use_json = args.json or not sys.stdout.isatty()

    init_out = _init_device(args.device)
    if not init_out.get("ok"):
        if use_json:
            print(json.dumps(init_out, ensure_ascii=False, indent=2))
        else:
            print("init error:", init_out.get("error"), init_out.get("detail", ""), file=sys.stderr)
        return 1

    try:
        from mobile_agent.uiautomator import UIAutomator
        u = UIAutomator.get_instance()
        if getattr(args, "cmd", None) is not None and not isinstance(args.cmd, str) and args.command == "shell":
            args.cmd = " ".join(args.cmd)
        out = args.run(u, args)
    except Exception as e:
        out = _err(type(e).__name__, str(e))

    if use_json:
        print(json.dumps(out, ensure_ascii=False, indent=2))
    else:
        if out.get("ok"):
            r = out.get("result")
            if r is not None:
                # dump 命令且未指定 --output 时只输出干净 XML，不输出 result 包装
                if args.command == "dump" and isinstance(r, dict) and "xml" in r and not getattr(args, "output", None):
                    print(r["xml"])
                else:
                    print(json.dumps(r, ensure_ascii=False, indent=2))
            else:
                print("ok")
        else:
            print("error:", out.get("error"), out.get("detail", ""), file=sys.stderr)
            return 1
    return 0


if __name__ == "__main__":
    sys.exit(main())
