from .mobile_agent import (
    MobileAgent,
    err_result,
    ok_result,
    ensure_login_page,
    ensure_pay_page,
    ensure_search_page,
    ensure_video_page,
)
from .uiautomator import UIAutomator
from . import mobile_agent as _ma


def init(device=None):
    """连接设备并返回 MobileAgent 实例。device 为 None 时自动检测；为 str 时指定 Android 设备。"""
    return MobileAgent.init(device=device)


__all__ = [
    "UIAutomator",
    "MobileAgent",
    "init",
    "err_result",
    "ok_result",
    "ensure_search_page",
    "ensure_login_page",
    "ensure_video_page",
    "ensure_pay_page",
    "mobile_agent",
]
