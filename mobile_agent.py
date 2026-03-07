"""
mobile_agent：业务操作指令集。
- MobileAgent.init() 连接设备并返回实例，可 ma.getUIAutomator().dump()、ma.search() 等。
- ensure_search_page / ensure_login_page / ensure_video_page / ensure_pay_page：通用「进入某页并返回关键元素位置」；特殊结构的 App 可在子类覆盖。
- 模块级 open_app、search 等仍可用，内部使用当前单例（需先 init）。
"""

from math import log
import re
import time
import xml.etree.ElementTree as ET
from typing import Any, Dict, List, Optional, Tuple

UIAutomatorResult = Dict[str, Any]


def ok_result(result: Any = None) -> UIAutomatorResult:
    return {"ok": True, "result": result}


def err_result(error: str, detail: Optional[str] = None) -> UIAutomatorResult:
    out: UIAutomatorResult = {"ok": False, "error": error}
    if detail is not None:
        out["detail"] = detail
    return out


def _u():
    """延迟获取当前设备单例，避免循环导入。"""
    from .uiautomator import UIAutomator
    return UIAutomator.get_instance()


def _open_app(u: Any, app: str, *, uri: Optional[str] = None, stop: bool = False, activity: Optional[str] = None) -> dict:
    u.app_start(app, stop=stop, activity=activity, uri=uri)
    return u.last_result


def _close_app(u: Any, package: str) -> dict:
    u.app_stop(package)
    return u.last_result


# ----- 通用 ensure_*_page：dump 解析 + 返回关键元素（bounds/center/resource_id） -----

def _parse_bounds(bounds: Optional[str]) -> Optional[Tuple[int, int, int, int]]:
    """解析 bounds 字符串 '[x1,y1][x2,y2]' -> (x1, y1, x2, y2)。"""
    if not bounds:
        return None
    m = re.match(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]", (bounds or "").strip())
    if not m:
        return None
    return (int(m.group(1)), int(m.group(2)), int(m.group(3)), int(m.group(4)))


def _node_to_element(node: ET.Element) -> Optional[Dict[str, Any]]:
    """从 hierarchy 节点提取 bounds/center/resource_id/text/description。"""
    b = _parse_bounds(node.get("bounds"))
    if not b or len(b) < 4:
        return None
    cx = (b[0] + b[2]) // 2
    cy = (b[1] + b[3]) // 2
    return {
        "bounds": b,
        "center": (cx, cy),
        "resource_id": (node.get("resource-id") or "").strip() or None,
        "text": (node.get("text") or "").strip() or None,
        "content_desc": (node.get("content-desc") or "").strip() or None,
        "class": (node.get("class") or "").strip() or None,
    }


# 拉起「文字搜索」中间页的入口：排除「拍照搜索」等，只认纯「搜索」；并取最小 bounds 避免命中整屏容器
_SEARCH_ENTRY_EXCLUDE_DESC = ("拍照搜索", "相机", "拍照", "camera", "photo")


def _find_search_elements(
    root: ET.Element,
    package: Optional[str] = None,
    search_button_texts: Tuple[str, ...] = ("搜索", "Search"),
    input_rid_keywords: Tuple[str, ...] = ("search", "input", "keyword", "edit"),
) -> Dict[str, Any]:
    """
    从 dump 根节点解析搜索页元素。返回 search_input, search_button, search_entry。
    拼多多首页：根节点为 content-desc="拍照搜索" 的整屏 FrameLayout，不能用作入口；真正入口为
    TextView content-desc="搜索" bounds=[408,136][734,197]。规则：排除含「拍照」的 desc，且优先取 bounds 面积最小的匹配节点。
    """
    out: Dict[str, Any] = {"search_input": None, "search_button": None, "search_entry": None}
    screen_h = 2000
    # 入口候选：含「搜索」即可（首页入口）；提交按钮候选：仅 text/desc 等于「搜索」或 "Search"，避免点到「清除最近搜索」等
    entry_candidates: List[Dict[str, Any]] = []
    button_candidates: List[Dict[str, Any]] = []
    for n in root.iter():
        pkg = (n.get("package") or "").strip()
        if package and pkg != package:
            continue
        el = _node_to_element(n)
        if not el:
            continue
        b = el["bounds"]
        if b[3] > screen_h:
            screen_h = b[3]
        rid = (el.get("resource_id") or "").lower()
        cls = (el.get("class") or "").lower()
        text = (el.get("text") or "").strip()
        desc = (el.get("content_desc") or "").strip()
        # 搜索输入框：EditText 或 resource-id 含 search/input/keyword/edit，且偏顶部
        if not out["search_input"] and (cls and "edittext" in cls or any(k in rid for k in input_rid_keywords)):
            if b[1] < screen_h * 0.45:
                out["search_input"] = el
        # 搜索入口/按钮：须为「文字搜索」入口，排除「拍照搜索」等；且不能是 EditText（输入框）
        if any(d in desc or d in text for d in _SEARCH_ENTRY_EXCLUDE_DESC):
            continue
        if cls and "edittext" in cls:
            continue
        is_search_label = any(kw in text or kw in desc or desc == kw or text == kw for kw in search_button_texts)
        if not is_search_label:
            continue
        # 仅考虑顶部区域（避免误取页面底部文案），且面积不宜过大（排除整屏根节点）
        area = (b[2] - b[0]) * (b[3] - b[1])
        if b[1] < screen_h * 0.2 and area < screen_h * screen_h * 0.5:
            entry_candidates.append(el)
            # 提交按钮必须为「搜索」/「Search」精确匹配，否则会点到「清除最近搜索」等（其 center 会变成 (1017,310) 而非 (996,167)）
            if any((text == kw or desc == kw) for kw in search_button_texts):
                button_candidates.append(el)
    # search_entry：入口候选中面积最小（首页 [408,136][734,197]）
    if entry_candidates:
        best_entry = min(entry_candidates, key=lambda e: (e["bounds"][2] - e["bounds"][0]) * (e["bounds"][3] - e["bounds"][1]))
        out["search_entry"] = best_entry
    # search_button：优先用精确「搜索」按钮候选，否则退化为入口候选（兼容首页）
    if button_candidates:
        out["search_button"] = min(button_candidates, key=lambda e: (e["bounds"][2] - e["bounds"][0]) * (e["bounds"][3] - e["bounds"][1]))
    elif entry_candidates:
        out["search_button"] = out["search_entry"]
    return out


def _find_login_elements(
    root: ET.Element,
    package: Optional[str] = None,
    login_button_texts: Tuple[str, ...] = ("登录", "登 录", "Login", "Sign in", "确定"),
) -> Dict[str, Any]:
    """从 dump 解析登录页元素：username_input, password_input, login_button。"""
    out: Dict[str, Any] = {"username_input": None, "password_input": None, "login_button": None}
    edit_texts: List[Dict[str, Any]] = []
    for n in root.iter():
        if package and (n.get("package") or "").strip() != package:
            continue
        el = _node_to_element(n)
        if not el:
            continue
        cls = (el.get("class") or "").lower()
        text = (el.get("text") or "") + (el.get("content_desc") or "")
        if cls and "edittext" in cls:
            edit_texts.append(el)
        for kw in login_button_texts:
            if kw in text:
                out["login_button"] = el
                break
    if len(edit_texts) >= 1:
        out["username_input"] = edit_texts[0]
    if len(edit_texts) >= 2:
        out["password_input"] = edit_texts[1]
    return out


def _find_video_elements(
    root: ET.Element,
    package: Optional[str] = None,
    play_texts: Tuple[str, ...] = ("播放", "Play", "暂停", "Pause"),
) -> Dict[str, Any]:
    """从 dump 解析视频/播放页元素：play_button 等。"""
    out: Dict[str, Any] = {"play_button": None}
    for n in root.iter():
        if package and (n.get("package") or "").strip() != package:
            continue
        el = _node_to_element(n)
        if not el:
            continue
        text = (el.get("text") or "") + (el.get("content_desc") or "")
        for kw in play_texts:
            if kw in text:
                out["play_button"] = el
                break
    return out


def _find_pay_elements(
    root: ET.Element,
    package: Optional[str] = None,
    pay_button_texts: Tuple[str, ...] = ("立即支付", "支付", "付款", "Pay", "确认支付", "提交订单"),
) -> Dict[str, Any]:
    """从 dump 解析支付页元素：pay_button, amount 等。"""
    out: Dict[str, Any] = {"pay_button": None, "amount": None}
    for n in root.iter():
        if package and (n.get("package") or "").strip() != package:
            continue
        el = _node_to_element(n)
        if not el:
            continue
        text = (el.get("text") or "") + (el.get("content_desc") or "")
        for kw in pay_button_texts:
            if kw in text:
                out["pay_button"] = el
                break
    return out


def _ensure_page(
    u: Any,
    app: Optional[str],
    get_xml: Any,
    find_elements: Any,
    entry_click_el_key: Optional[str],
    need_both_keys: Tuple[str, ...],
    page_name: str,
) -> dict:
    """通用：若 app 则先打开；dump；解析；若只有 entry 则点击后再次 dump 解析；返回 result 含解析出的元素。"""
    if app:
        _open_app(u, app)
        time.sleep(1.5)
    u.dump()
    out = u.last_result
    if not out.get("ok"):
        return out
    xml_str = (out.get("result") or {}).get("xml")
    if not xml_str:
        return {"ok": False, "error": "no_xml", "detail": "dump 无 xml"}
    try:
        root = ET.fromstring(xml_str)
    except ET.ParseError as e:
        return {"ok": False, "error": "parse_error", "detail": str(e)}
    elements = find_elements(root)
    """print(elements)"""
    if entry_click_el_key and need_both_keys:
        print(entry_click_el_key)
        print(need_both_keys)
        entry_el = elements.get(entry_click_el_key)
        has_need = all(elements.get(k) for k in need_both_keys)
        if not has_need and entry_el:
            u.click(x=entry_el["center"][0], y=entry_el["center"][1])
            time.sleep(1.0)
            u.dump()
            out = u.last_result
            if out.get("ok"):
                xml_str = (out.get("result") or {}).get("xml")
                if xml_str:
                    try:
                        root = ET.fromstring(xml_str)
                        elements = find_elements(root)
                    except ET.ParseError:
                        pass
    return {"ok": True, "result": elements}


def ensure_search_page(
    app: Optional[str] = None,
    *,
    package: Optional[str] = None,
    search_entry_text: str = "搜索",
    search_button_texts: Tuple[str, ...] = ("搜索", "Search"),
) -> dict:
    """
    确保进入搜索页并返回搜索框、搜索按钮位置（供 search() 使用）。
    若当前不在搜索中间页，会点击「搜索」入口后再次 dump 解析。
    检测成功时返回 {"ok": True, "result": {"search_input", "search_button", "search_entry"}}；
    若未解析到任何搜索相关元素则返回 {"ok": False, "error": "no_search_elements", ...}。
    """
    u = _u()

    def find_el(root: ET.Element) -> Dict[str, Any]:
        return _find_search_elements(root, package=package, search_button_texts=search_button_texts)

    out = _ensure_page(
        u,
        app,
        None,
        find_el,
        "search_entry",
        ("search_input", "search_button"),
        "search",
    )
    if not out.get("ok"):
        return out
    result = out.get("result") or {}
    if not result.get("search_input") and not result.get("search_button") and not result.get("search_entry"):
        return {
            "ok": False,
            "error": "no_search_elements",
            "detail": "未解析到搜索框或搜索按钮，请检查页面或 package",
            "parsed": result,
        }
    return out


def ensure_login_page(
    app: Optional[str] = None,
    *,
    package: Optional[str] = None,
    login_button_texts: Tuple[str, ...] = ("登录", "Login", "Sign in"),
) -> dict:
    """
    确保在登录页并返回用户名框、密码框、登录按钮位置。
    返回 {"ok": True, "result": {"username_input", "password_input", "login_button"}}。
    """
    u = _u()

    def find_el(root: ET.Element) -> Dict[str, Any]:
        return _find_login_elements(root, package=package, login_button_texts=login_button_texts)

    return _ensure_page(u, app, None, find_el, None, (), "login")


def ensure_video_page(
    app: Optional[str] = None,
    *,
    package: Optional[str] = None,
    play_texts: Tuple[str, ...] = ("播放", "Play", "暂停", "Pause"),
) -> dict:
    """
    确保在视频/播放页并返回播放按钮等位置。
    返回 {"ok": True, "result": {"play_button", ...}}。
    """
    u = _u()
    if app:
        _open_app(u, app)
        time.sleep(1.5)
    u.dump()
    out = u.last_result
    if not out.get("ok"):
        return out
    xml_str = (out.get("result") or {}).get("xml")
    if not xml_str:
        return {"ok": False, "error": "no_xml", "detail": "dump 无 xml"}
    try:
        root = ET.fromstring(xml_str)
        elements = _find_video_elements(root, package=package, play_texts=play_texts)
    except ET.ParseError as e:
        return {"ok": False, "error": "parse_error", "detail": str(e)}
    return {"ok": True, "result": elements}


def ensure_pay_page(
    app: Optional[str] = None,
    *,
    package: Optional[str] = None,
    pay_button_texts: Tuple[str, ...] = ("立即支付", "支付", "Pay", "确认支付"),
) -> dict:
    """
    确保在支付页并返回支付按钮等位置。
    返回 {"ok": True, "result": {"pay_button", "amount", ...}}。
    """
    u = _u()
    if app:
        _open_app(u, app)
        time.sleep(1.5)
    u.dump()
    out = u.last_result
    if not out.get("ok"):
        return out
    xml_str = (out.get("result") or {}).get("xml")
    if not xml_str:
        return {"ok": False, "error": "no_xml", "detail": "dump 无 xml"}
    try:
        root = ET.fromstring(xml_str)
        elements = _find_pay_elements(root, package=package, pay_button_texts=pay_button_texts)
    except ET.ParseError as e:
        return {"ok": False, "error": "parse_error", "detail": str(e)}
    return {"ok": True, "result": elements}


# 通用 App 搜索流程（约定）：
# 1. 入口：有「搜索框+按钮」时，点搜索框→进入#2，点按钮→进入#5（搜索框内可有默认词）；仅搜索框或仅按钮→进入#2
# 2. 搜索中间页：焦点在输入框内
# 3. 直接 send text，或点搜索框弹出输入法
# 4. 输入法输入后，如需可点击「完成」等收起键盘
# 5. 点击「搜索」按钮进入搜索结果页
#
# 本函数假定已处于步骤 2（搜索中间页，焦点在输入框）。步骤 1 由调用方先执行（如 pdd ensure_search_page 点一次「搜索」进中间页）。
# 本函数执行：步骤 3 输入 → 可选步骤 4 点击 keyboard_done_text → 步骤 5 点击 search_button_text 或回车提交。


def _focus_search_input_then_keys(u: Any, keyword: str, clear: bool = False) -> None:
    """无 search_input 时：dump 当前页，找第一个 EditText；优先 set_text(description)，否则点击+长等待+send_keys 并重试。输入前清空框内已有文字。"""
    u.dump()
    out = u.last_result
    do_clear = True  # 输入前先清空
    if not out.get("ok"):
        u.send_keys(keyword, clear=do_clear)
        return
    xml_str = (out.get("result") or {}).get("xml")
    if not xml_str:
        u.send_keys(keyword, clear=do_clear)
        return
    try:
        root = ET.fromstring(xml_str)
    except ET.ParseError:
        u.send_keys(keyword, clear=do_clear)
        return
    screen_h = 2000
    best: Optional[Dict[str, Any]] = None
    best_y = 1e9
    for n in root.iter():
        el = _node_to_element(n)
        if not el:
            continue
        b = el["bounds"]
        if b[3] > screen_h:
            screen_h = b[3]
        cls = (el.get("class") or "").lower()
        rid = (el.get("resource_id") or "").lower()
        if b[1] >= screen_h * 0.5:
            continue
        if "edittext" in cls or any(k in rid for k in ("search", "input", "keyword", "edit")):
            if b[1] < best_y:
                best_y = b[1]
                best = el
    # 若有 EditText 且带 description（如「搜索」），先尝试 set_text，不依赖 IME
    if best:
        desc = (best.get("content_desc") or "").strip()
        if desc:
            u.set_text(keyword, class_name="android.widget.EditText", description=desc)
            if u.last_result.get("ok"):
                return
    if best and best.get("center"):
        cx, cy = best["center"]
        u.click(x=cx, y=cy)
        time.sleep(1.2)
    u.send_keys(keyword, clear=True)
    if not u.last_result.get("ok"):
        time.sleep(0.5)
        u.send_keys(keyword, clear=True)


def _search(
    u: Any,
    keyword: Optional[str] = None,
    *,
    input_resource_id: Optional[str] = None,
    search_button_text: Optional[str] = None,
    clear: bool = False,
    keyboard_done_text: Optional[str] = None,
    search_input: Optional[Dict[str, Any]] = None,
    search_button: Optional[Dict[str, Any]] = None,
) -> dict:
    def _log(msg: str) -> None:
        print(f"[search] {msg}", flush=True)
    _log(f"开始 keyword={keyword!r} input_resource_id={input_resource_id!r} search_button_text={search_button_text!r} clear={clear} search_input={bool(search_input)} search_button={bool(search_button)}")
    # 若 ensure_search_page 返回了 search_input，优先用其定位输入框。用户反馈 send_keys 可行，故优先点击+send_keys。
    effective_input_rid = input_resource_id or (search_input and search_input.get("resource_id"))
    input_done = False
    if keyword:
        _log("输入关键词（步骤3）...")
        # 策略1：有 search_input 坐标时，点击输入框 + 等待 + send_keys（实测可行）
        if search_input and search_input.get("center"):
            cx, cy = search_input["center"]
            _log(f"点击输入框 ({cx},{cy})，等待 1.2s 后 send_keys")
            u.click(x=cx, y=cy)
            time.sleep(1.2)
            u.send_keys(keyword, clear=True)  # 先清空输入框再输入
            if u.last_result.get("ok"):
                input_done = True
            else:
                _log("send_keys 未成功，0.5s 后重试一次")
                time.sleep(0.5)
                u.send_keys(keyword, clear=True)
                if u.last_result.get("ok"):
                    input_done = True
        # 策略2：set_text(class_name=EditText, description=) 不依赖 IME
        if not input_done:
            desc = search_input and (search_input.get("content_desc") or "").strip()
            if search_input and desc:
                _log(f"尝试 set_text(class_name=EditText, description={desc!r})")
                u.set_text(keyword, class_name="android.widget.EditText", description=desc)
                if u.last_result.get("ok"):
                    input_done = True
        # 策略3：resource_id 定位 set_text
        if not input_done and effective_input_rid:
            _log("使用 resource_id 定位输入框 set_text")
            u.set_text(keyword, resource_id=effective_input_rid)
            if u.last_result.get("ok"):
                input_done = True
        if not input_done:
            _log("无 search_input 信息，尝试 dump 找输入框并点击聚焦后再输入")
            _focus_search_input_then_keys(u, keyword, clear=clear)
        out = u.last_result
        _log(f"输入完成 last_result.ok={out.get('ok')} error={out.get('error')} detail={out.get('detail')}")
        if keyboard_done_text and out.get("ok"):
            _log(f"步骤4 点击键盘完成 {keyboard_done_text!r}...")
            u.click(text=keyboard_done_text)
            if not u.last_result.get("ok"):
                u.click(text_contains=keyboard_done_text)
            out = u.last_result
            _log(f"键盘完成 last_result.ok={out.get('ok')}")
    submitted = False
    # 若 ensure_search_page 返回了 search_button，优先按坐标点击
    if search_button and search_button.get("center"):
        cx, cy = search_button["center"]
        _log(f"步骤5 按坐标点击搜索按钮 ({cx},{cy})...")
        u.click(x=cx, y=cy)
        if u.last_result.get("ok"):
            submitted = True
            _log("坐标点击成功")
    if not submitted and search_button_text:
        _log(f"步骤5 点击搜索按钮 text={search_button_text!r}...")
        u.click(text=search_button_text)
        out = u.last_result
        _log(f"点击完成 last_result.ok={out.get('ok')} error={out.get('error')} detail={out.get('detail')}")
        if out.get("ok"):
            submitted = True
        if not submitted:
            _log("未找到按钮，尝试 text_contains...")
            u.click(text_contains=search_button_text)
            out = u.last_result
            if out.get("ok"):
                submitted = True
                _log("text_contains 点击成功")
        if not submitted and keyword:
            _log("等待 1s 后重试（部分应用输入后按钮才出现）...")
            time.sleep(1.0)
            u.click(text=search_button_text)
            out = u.last_result
            if out.get("ok"):
                submitted = True
                _log("延迟后 text 点击成功")
            if not submitted:
                u.click(text_contains=search_button_text)
                if u.last_result.get("ok"):
                    submitted = True
                    _log("延迟后 text_contains 点击成功")
        if not submitted:
            _log("尝试 description(content-desc)=搜索（无障碍描述）...")
            u.click(description=search_button_text)
            out = u.last_result
            if out.get("ok"):
                submitted = True
                _log("description 点击成功")
    if keyword and not submitted:
        _log("步骤5 回退：键盘回车提交（部分应用无效）...")
        u.press(key="enter")
        out = u.last_result
        _log(f"回车完成 last_result.ok={out.get('ok')}")
    _log("search 结束")
    return {"ok": True, "result": None}


def _get_page_type(u: Any) -> dict:
    u.app_current()
    out = u.last_result
    if not out.get("ok"):
        return out
    return {"ok": True, "result": {"page_type": "unknown", "package": out.get("result") and out["result"].get("package")}}


def _dismiss_popup(u: Any, *, close_text: Optional[str] = None) -> dict:
    if close_text:
        u.click(text=close_text)
        return u.last_result
    for t in ("关闭", "取消", "跳过", "知道了", "OK", "确定"):
        u.click(text=t)
        out = u.last_result
        if out.get("ok"):
            return out
    return {"ok": False, "error": "no_popup", "detail": "未找到可点击的关闭文案"}


def _play(u: Any, *, text: Optional[str] = None, resource_id: Optional[str] = None) -> dict:
    if text:
        u.click(text=text)
        return u.last_result
    if resource_id:
        u.click(resource_id=resource_id)
        return u.last_result
    return {"ok": False, "error": "selector_required", "detail": "需要提供 text 或 resource_id"}


# ----- 模块级 API（使用全局单例，需先 init） -----

def open_app(
    app: str,
    *,
    uri: Optional[str] = None,
    stop: bool = False,
    activity: Optional[str] = None,
) -> dict:
    """启动应用。app 一般为包名；uri 为 deeplink/scheme（可选）。"""
    return _open_app(_u(), app, uri=uri, stop=stop, activity=activity)


def close_app(package: str) -> dict:
    """停止应用。"""
    return _close_app(_u(), package)


def search(
    keyword: Optional[str] = None,
    *,
    input_resource_id: Optional[str] = None,
    search_button_text: Optional[str] = None,
    clear: bool = False,
    keyboard_done_text: Optional[str] = None,
    search_input: Optional[Dict[str, Any]] = None,
    search_button: Optional[Dict[str, Any]] = None,
) -> dict:
    """
    在搜索中间页执行：输入 keyword → 可选点 keyboard_done_text → 点 search_button 或回车提交。
    可传入 ensure_search_page() 返回的 search_input/search_button，用于按坐标或 resource_id 操作。
    """
    return _search(
        _u(),
        keyword,
        input_resource_id=input_resource_id,
        search_button_text=search_button_text,
        clear=clear,
        keyboard_done_text=keyboard_done_text,
        search_input=search_input,
        search_button=search_button,
    )


def get_page_type() -> dict:
    """根据当前窗口/层级推断页面类型。"""
    return _get_page_type(_u())


def dismiss_popup(*, close_text: Optional[str] = None) -> dict:
    """尝试关闭弹窗。"""
    return _dismiss_popup(_u(), close_text=close_text)


def play(
    *,
    text: Optional[str] = None,
    resource_id: Optional[str] = None,
) -> dict:
    """点击播放（如播放按钮）。"""
    return _play(_u(), text=text, resource_id=resource_id)


# ----- MobileAgent 单例 -----

class MobileAgent:
    """
    单例：持有 UIAutomator 实例。ma = MobileAgent.init() 后：
    ui = ma.getUIAutomator()
    ma.open_app("com.xxx")  # 或 ma.open("com.xxx")
    ui.click(text="登录")
    ma.search("3CE")
    """

    _instance: Optional["MobileAgent"] = None

    def __init__(self, ua: Any) -> None:
        self._ua = ua

    def getUIAutomator(self) -> Any:
        """返回底层 UIAutomator 实例，可 .dump()、.click() 等。"""
        return self._ua

    @classmethod
    def init(cls, device: Optional[str] = None) -> "MobileAgent":
        """
        连接设备并返回 MobileAgent 单例。多次调用返回同一实例。
        device 为 None 时自动检测；为字符串时指定 Android 设备（序列号或 IP:port）。
        """
        if cls._instance is not None:
            return cls._instance
        from .uiautomator import UIAutomator
        if device is not None:
            from uiautomator_android import UIAutomatorAndroid
            dev = UIAutomatorAndroid(device)
            out = dev.connect()
            if not out.get("ok"):
                raise RuntimeError("连接设备失败: %s" % (out.get("detail") or out.get("error")))
            UIAutomator.init(device=dev)
        else:
            UIAutomator.init()
        cls._instance = cls(UIAutomator.get_instance())
        return cls._instance

    @classmethod
    def reset(cls) -> None:
        """清空单例（用于测试或切换设备）。"""
        cls._instance = None

    def open(self, app: str, *, uri: Optional[str] = None, stop: bool = False, activity: Optional[str] = None) -> dict:
        """打开应用，同 open_app。"""
        return self.open_app(app, uri=uri, stop=stop, activity=activity)

    def open_app(self, app: str, *, uri: Optional[str] = None, stop: bool = False, activity: Optional[str] = None) -> dict:
        return _open_app(self._ua, app, uri=uri, stop=stop, activity=activity)

    def close_app(self, package: str) -> dict:
        return _close_app(self._ua, package)

    def search(
        self,
        keyword: Optional[str] = None,
        *,
        input_resource_id: Optional[str] = None,
        search_button_text: Optional[str] = None,
        clear: bool = False,
        keyboard_done_text: Optional[str] = None,
        search_input: Optional[Dict[str, Any]] = None,
        search_button: Optional[Dict[str, Any]] = None,
    ) -> dict:
        return _search(
            self._ua,
            keyword,
            input_resource_id=input_resource_id,
            search_button_text=search_button_text,
            clear=clear,
            keyboard_done_text=keyboard_done_text,
            search_input=search_input,
            search_button=search_button,
        )

    def get_page_type(self) -> dict:
        return _get_page_type(self._ua)

    def dismiss_popup(self, *, close_text: Optional[str] = None) -> dict:
        return _dismiss_popup(self._ua, close_text=close_text)

    def play(self, *, text: Optional[str] = None, resource_id: Optional[str] = None) -> dict:
        return _play(self._ua, text=text, resource_id=resource_id)

    def ensure_search_page(
        self,
        app: Optional[str] = None,
        *,
        package: Optional[str] = None,
        search_entry_text: str = "搜索",
        search_button_texts: Tuple[str, ...] = ("搜索", "Search"),
    ) -> dict:
        """确保进入搜索页并返回 search_input / search_button 位置。子类可覆盖以适配特殊结构。"""
        return ensure_search_page(
            app=app,
            package=package,
            search_entry_text=search_entry_text,
            search_button_texts=search_button_texts,
        )

    def ensure_login_page(
        self,
        app: Optional[str] = None,
        *,
        package: Optional[str] = None,
        login_button_texts: Tuple[str, ...] = ("登录", "Login", "Sign in"),
    ) -> dict:
        """确保在登录页并返回 username_input / password_input / login_button。子类可覆盖。"""
        return ensure_login_page(app=app, package=package, login_button_texts=login_button_texts)

    def ensure_video_page(
        self,
        app: Optional[str] = None,
        *,
        package: Optional[str] = None,
        play_texts: Tuple[str, ...] = ("播放", "Play", "暂停", "Pause"),
    ) -> dict:
        """确保在视频/播放页并返回 play_button 等。子类可覆盖。"""
        return ensure_video_page(app=app, package=package, play_texts=play_texts)

    def ensure_pay_page(
        self,
        app: Optional[str] = None,
        *,
        package: Optional[str] = None,
        pay_button_texts: Tuple[str, ...] = ("立即支付", "支付", "Pay", "确认支付"),
    ) -> dict:
        """确保在支付页并返回 pay_button 等。子类可覆盖。"""
        return ensure_pay_page(app=app, package=package, pay_button_texts=pay_button_texts)


def invoke(api_name: str, payload: Optional[dict] = None) -> dict:
    """按 API 名称分发到具体业务动作；payload 为参数。"""
    payload = payload or {}
    if api_name == "open_app":
        return open_app(
            payload.get("app", ""),
            uri=payload.get("uri"),
            stop=payload.get("stop", False),
        )
    if api_name == "close_app":
        return close_app(payload.get("package", ""))
    if api_name == "search":
        return search(
            payload.get("keyword"),
            input_resource_id=payload.get("input_resource_id"),
            search_button_text=payload.get("search_button_text"),
        )
    if api_name == "get_page_type":
        return get_page_type()
    if api_name == "dismiss_popup":
        return dismiss_popup(close_text=payload.get("close_text"))
    if api_name == "play":
        return play(text=payload.get("text"), resource_id=payload.get("resource_id"))
    return {"ok": False, "error": "unknown_api", "detail": api_name}
