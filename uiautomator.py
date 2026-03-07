"""
UIAutomator：单例 wrapper，对 android/ios/harmony 各平台实现的统一入口。
init() 自动检测连接；仅基础操作支持链式（click().wait_to_xxx().click()）。
"""

from typing import Any, Optional

def _try_android() -> Optional[Any]:
    """尝试连接 Android，成功返回设备实例，失败返回 None。"""
    try:
        from uiautomator_android import UIAutomatorAndroid
        dev = UIAutomatorAndroid()
        out = dev.connect()
        if out.get("ok"):
            return dev
    except Exception:
        pass
    return None


def _try_ios() -> Optional[Any]:
    """占位：后续实现 iOS。"""
    return None


def _try_harmony() -> Optional[Any]:
    """占位：后续实现 Harmony。"""
    return None


class UIAutomator:
    """
    单例 Class：通过 init() 获取实例；内部持有一个平台设备实例，仅基础操作支持链式。
    """

    _instance: Optional["UIAutomator"] = None

    def __init__(self) -> None:
        """内部自动检测设备。"""
        dev = _try_android() or _try_ios() or _try_harmony()
        if dev is None:
            raise RuntimeError("UIAutomator: 未检测到可用设备（Android/iOS/Harmony 均未连接成功）")
        self._dev = dev

    @classmethod
    def init(cls, device: Optional[Any] = None) -> "UIAutomator":
        """
        获取单例实例。无参调用则自动检测设备；支持 init(device=...) 注入（如测试或已有连接）。
        """
        if device is not None:
            inst = cls.__new__(cls)
            inst._dev = device
            cls._instance = inst
            return cls._instance
        if cls._instance is not None:
            return cls._instance
        cls._instance = cls()
        return cls._instance

    @classmethod
    def get_instance(cls) -> "UIAutomator":
        """返回当前单例；未 init 时抛出 RuntimeError。供模块级 API（如 ua.play()）内部使用。"""
        if cls._instance is None:
            raise RuntimeError("请先调用 ua.init() 连接设备")
        return cls._instance

    # ---------- 链式基础操作（返回 self）----------

    def click(
        self,
        *,
        x: Optional[int] = None,
        y: Optional[int] = None,
        text: Optional[str] = None,
        text_contains: Optional[str] = None,
        resource_id: Optional[str] = None,
        description: Optional[str] = None,
        class_name: Optional[str] = None,
        instance: Optional[int] = None,
    ) -> "UIAutomator":
        self._dev.click(
            x=x, y=y, text=text, text_contains=text_contains,
            resource_id=resource_id, description=description, class_name=class_name,
            instance=instance,
        )
        return self

    def longpress(
        self,
        *,
        x: Optional[int] = None,
        y: Optional[int] = None,
        text: Optional[str] = None,
        text_contains: Optional[str] = None,
        resource_id: Optional[str] = None,
        description: Optional[str] = None,
        class_name: Optional[str] = None,
        instance: Optional[int] = None,
        duration: float = 0.5,
    ) -> "UIAutomator":
        """长按（坐标或选择器），支持链式。"""
        self._dev.longpress(
            x=x, y=y, text=text, text_contains=text_contains,
            resource_id=resource_id, description=description, class_name=class_name,
            instance=instance, duration=duration,
        )
        return self

    def wait(
        self,
        *,
        text: Optional[str] = None,
        text_contains: Optional[str] = None,
        resource_id: Optional[str] = None,
        description: Optional[str] = None,
        class_name: Optional[str] = None,
        timeout: float = 10.0,
    ) -> "UIAutomator":
        self._dev.wait(
            text=text, text_contains=text_contains,
            resource_id=resource_id, description=description, class_name=class_name,
            timeout=timeout,
        )
        return self

    def wait_to_text(self, text: str, timeout: float = 10.0) -> "UIAutomator":
        """等待包含指定 text 的元素出现。"""
        self._dev.wait(text=text, timeout=timeout)
        return self

    def wait_to_resource_id(self, resource_id: str, timeout: float = 10.0) -> "UIAutomator":
        """等待 resource_id 对应的元素出现。"""
        self._dev.wait(resource_id=resource_id, timeout=timeout)
        return self

    def wait_to_description(self, description: str, timeout: float = 10.0) -> "UIAutomator":
        """等待 content-desc 匹配的元素出现。"""
        self._dev.wait(description=description, timeout=timeout)
        return self

    def wait_for_ready(
        self,
        *,
        text: Optional[str] = None,
        resource_id: Optional[str] = None,
        description: Optional[str] = None,
        timeout: float = 5.0,
    ) -> "UIAutomator":
        """等待播放/页面就绪（如播放按钮或播放区出现）。可链在 click 后：click().wait_for_ready().click()。"""
        if text or resource_id or description:
            self._dev.wait(
                text=text,
                resource_id=resource_id,
                description=description,
                timeout=timeout,
            )
        return self

    def set_text(
        self,
        value: str,
        *,
        resource_id: Optional[str] = None,
        description: Optional[str] = None,
        class_name: Optional[str] = None,
    ) -> "UIAutomator":
        self._dev.set_text(value, resource_id=resource_id, description=description, class_name=class_name)
        return self

    def send_keys(self, value: str, *, clear: bool = False) -> "UIAutomator":
        self._dev.send_keys(value, clear=clear)
        return self

    def swipe(
        self,
        fx: int,
        fy: int,
        tx: int,
        ty: int,
        *,
        duration: float = 0.1,
        steps: Optional[int] = None,
    ) -> "UIAutomator":
        self._dev.swipe(fx, fy, tx, ty, duration=duration, steps=steps)
        return self

    def drag(
        self,
        sx: int,
        sy: int,
        ex: int,
        ey: int,
        *,
        duration: float = 0.5,
    ) -> "UIAutomator":
        self._dev.drag(sx, sy, ex, ey, duration=duration)
        return self

    def press(self, key: str = "back") -> "UIAutomator":
        self._dev.press(key=key)
        return self

    # ---------- 非链式（返回 dict 结果）----------

    def app_start(
        self,
        package: str,
        *,
        stop: bool = False,
        activity: Optional[str] = None,
        uri: Optional[str] = None,
    ) -> dict:
        return self._dev.app_start(package, stop=stop, activity=activity, uri=uri)

    def app_stop(self, package: str) -> dict:
        return self._dev.app_stop(package)

    def app_current(self) -> dict:
        return self._dev.app_current()

    def app_wait(
        self,
        package: str,
        *,
        timeout: float = 20.0,
        front: bool = True,
    ) -> dict:
        return self._dev.app_wait(package, timeout=timeout, front=front)

    def screenshot(self, *, path: Optional[str] = None) -> dict:
        return self._dev.screenshot(path=path)

    def window_size(self) -> dict:
        """返回 {"ok": True, "result": {"width": w, "height": h}} 或错误 dict。底层链式返回 self，需取 last_result。"""
        self._dev.window_size()
        return self._dev.last_result

    def shell(self, cmd: str) -> dict:
        return self._dev.shell(cmd)

    def dump(
        self,
        *,
        format: Optional[str] = None,
        mode: str = "current",
        scroll_count: int = 3,
        no_new_limit: int = 5,
        end_marker: Optional[str] = None,
    ) -> dict:
        """
        mode: current 仅当前页 | all 滑到底全部 | several 滑 scroll_count 次。
        结果在 last_result；all/several 时含 xml_list。
        """
        return self._dev.dump(
            format=format,
            mode=mode,
            scroll_count=scroll_count,
            no_new_limit=no_new_limit,
            end_marker=end_marker,
        )

    def element_exists(
        self,
        *,
        text: Optional[str] = None,
        text_contains: Optional[str] = None,
        resource_id: Optional[str] = None,
        description: Optional[str] = None,
        class_name: Optional[str] = None,
        timeout: float = 0,
    ) -> dict:
        return self._dev.element_exists(
            text=text,
            text_contains=text_contains,
            resource_id=resource_id,
            description=description,
            class_name=class_name,
            timeout=timeout,
        )

    def get_text(
        self,
        *,
        text: Optional[str] = None,
        text_contains: Optional[str] = None,
        resource_id: Optional[str] = None,
        description: Optional[str] = None,
        class_name: Optional[str] = None,
    ) -> dict:
        return self._dev.get_text(
            text=text,
            text_contains=text_contains,
            resource_id=resource_id,
            description=description,
            class_name=class_name,
        )

    def get_window_name(self) -> dict:
        return self._dev.get_window_name()

    @property
    def last_result(self) -> dict:
        """上次底层调用的结果。"""
        return self._dev.last_result
