"""Controlled desktop mouse assistance with smooth glide, human takeover abort,
and sensitive-window avoidance.

Coordinates are normalized 0..1000 on the selected monitor so the model never has
to guess raw 3440x1440 pixels.
"""
import ctypes as ct
from threading import Lock
import time

import mss
import psutil
import win32api
import win32con
import win32gui
import win32process

from desktop import Denied, UNAVAILABLE, accessible, displays, now

MAX_MOUSE_STEPS = 5
MAX_WAIT_MS = 1500


class UserStopped(Exception):
    def __init__(self, key: str):
        self.key = key
        super().__init__(key)

BLOCKED_PROCESSES = {
    "cmd.exe",
    "powershell.exe",
    "pwsh.exe",
    "windowsterminal.exe",
    "conhost.exe",
    "taskmgr.exe",
    "regedit.exe",
    "mmc.exe",
    "control.exe",
    "systemsettings.exe",
    "consent.exe",
    "logonui.exe",
    "lockapp.exe",
    "msiexec.exe",
    "wechat.exe",
    "weixin.exe",
    "qq.exe",
    "tim.exe",
    "alipay.exe",
}

BLOCKED_TITLE_KEYWORDS = (
    "支付宝",
    "微信支付",
    "收银台",
    "付款",
    "确认支付",
    "立即支付",
    "去结算",
    "网银",
    "银行",
    "alipay",
    "paypal",
    "stripe",
    "checkout",
    "payment",
    "user account control",
    "用户账户控制",
)


def norm_to_screen(monitor_box: dict, x: float, y: float) -> tuple[int, int]:
    nx = max(0.0, min(1000.0, float(x)))
    ny = max(0.0, min(1000.0, float(y)))
    sx = monitor_box["left"] + round((monitor_box["width"] - 1) * (nx / 1000.0))
    sy = monitor_box["top"] + round((monitor_box["height"] - 1) * (ny / 1000.0))
    return int(sx), int(sy)


def is_sensitive_window(proc_name: str, title: str) -> str | None:
    low_proc = (proc_name or "").strip().lower()
    if low_proc in BLOCKED_PROCESSES:
        return f"目标位于受保护窗口（{proc_name}），已自动拦截鼠标点击。"
    low_title = (title or "").strip().lower()
    if any(k in low_title for k in BLOCKED_TITLE_KEYWORDS):
        return "目标窗口标题涉及支付、银行或系统安全操作，已自动拦截鼠标点击。"
    return None


class WindowsMouseBackend:
    """Native Win32 mouse backend using smooth visible cursor movement."""

    def get_monitor_box(self, monitor: int) -> dict:
        with mss.MSS() as sct:
            screens = displays(sct)
            if not 1 <= monitor <= len(screens):
                raise Denied("显示器编号不可用，请先查询桌面状态。")
            return dict(screens[monitor - 1])

    def get_pos(self) -> tuple[int, int]:
        return win32api.GetCursorPos()

    def set_pos(self, x: int, y: int) -> None:
        win32api.SetCursorPos((int(x), int(y)))

    def window_at(self, x: int, y: int) -> tuple[str, str]:
        hwnd = win32gui.WindowFromPoint((int(x), int(y)))
        if not hwnd:
            return "", ""
        root = win32gui.GetAncestor(hwnd, win32con.GA_ROOT) or hwnd
        title = win32gui.GetWindowText(root) or ""
        try:
            _, pid = win32process.GetWindowThreadProcessId(root)
            proc = psutil.Process(pid).name() if pid else ""
        except Exception:
            proc = ""
        return proc, title

    def stop_key_pressed(self) -> str | None:
        if win32api.GetAsyncKeyState(win32con.VK_SPACE) & 0x8000:
            return "Space"
        if win32api.GetAsyncKeyState(win32con.VK_ESCAPE) & 0x8000:
            return "Esc"
        return None

    def smooth_move(self, tx: int, ty: int, check_abort) -> None:
        sx, sy = self.get_pos()
        steps = 18
        for i in range(1, steps + 1):
            check_abort()
            key = self.stop_key_pressed()
            if key:
                raise UserStopped(key)
            nx = round(sx + (tx - sx) * (i / steps))
            ny = round(sy + (ty - sy) * (i / steps))
            self.set_pos(nx, ny)
            time.sleep(0.018)

    def click(self, x: int, y: int, button: str = "left", clicks: int = 1) -> None:
        self.set_pos(x, y)
        if button == "right":
            down, up = win32con.MOUSEEVENTF_RIGHTDOWN, win32con.MOUSEEVENTF_RIGHTUP
        else:
            down, up = win32con.MOUSEEVENTF_LEFTDOWN, win32con.MOUSEEVENTF_LEFTUP
        for _ in range(clicks):
            win32api.mouse_event(down, 0, 0, 0, 0)
            time.sleep(0.03)
            win32api.mouse_event(up, 0, 0, 0, 0)
            if clicks > 1:
                time.sleep(0.07)

    def scroll(self, x: int, y: int, direction: str = "down", amount: int = 3) -> None:
        self.set_pos(x, y)
        delta = -120 * amount if direction == "down" else 120 * amount
        win32api.mouse_event(win32con.MOUSEEVENTF_WHEEL, 0, 0, int(delta), 0)

    def foreground_window(self) -> tuple[str, str]:
        hwnd = win32gui.GetForegroundWindow()
        if not hwnd:
            return "", ""
        title = win32gui.GetWindowText(hwnd) or ""
        try:
            _, pid = win32process.GetWindowThreadProcessId(hwnd)
            proc = psutil.Process(pid).name() if pid else ""
        except Exception:
            proc = ""
        return proc, title

    def type_text(self, text: str, enter: bool = False) -> None:
        # Use native Win32 SendInput KEYEVENTF_UNICODE (supports Chinese & English, no clipboard)
        INPUT_KEYBOARD = 1
        KEYEVENTF_UNICODE = 0x0004
        KEYEVENTF_KEYUP = 0x0002

        class KEYBDINPUT(ct.Structure):
            _fields_ = [
                ("wVk", ct.c_ushort),
                ("wScan", ct.c_ushort),
                ("dwFlags", ct.c_ulong),
                ("time", ct.c_ulong),
                ("dwExtraInfo", ct.POINTER(ct.c_ulong)),
            ]

        class _INPUTunion(ct.Union):
            _fields_ = [("ki", KEYBDINPUT), ("pad", ct.c_ubyte * 32)]

        class INPUT(ct.Structure):
            _fields_ = [("type", ct.c_ulong), ("union", _INPUTunion)]

        events = []
        for ch in text:
            code = ord(ch)
            for flags in (KEYEVENTF_UNICODE, KEYEVENTF_UNICODE | KEYEVENTF_KEYUP):
                inp = INPUT(type=INPUT_KEYBOARD)
                inp.union.ki = KEYBDINPUT(0, code, flags, 0, None)
                events.append(inp)
        if enter:
            for flags in (0, KEYEVENTF_KEYUP):
                inp = INPUT(type=INPUT_KEYBOARD)
                inp.union.ki = KEYBDINPUT(win32con.VK_RETURN, 0, flags, 0, None)
                events.append(inp)
        if events:
            arr = (INPUT * len(events))(*events)
            ct.windll.user32.SendInput(len(events), arr, ct.sizeof(INPUT))


class MouseAgent:
    """Session-authorized controlled mouse agent with safety guardrails."""

    def __init__(self, backend=None):
        self.backend = backend or WindowsMouseBackend()
        self.enabled = False
        self.lock = Lock()
        self.busy = Lock()
        self.generation = 0
        self._stopped = False

    def permit(self, enabled: bool) -> None:
        with self.lock:
            self.enabled = bool(enabled)
            self.generation += 1

    def cancel_all(self) -> None:
        with self.lock:
            self.enabled = False
            self.generation += 1

    def mark_stopped(self) -> None:
        with self.lock:
            self._stopped = True
            self.enabled = False
            self.generation += 1

    def _guard(self) -> int:
        with self.lock:
            if self._stopped or not self.enabled:
                raise Denied("请先在 DC 的「鼠标与常用软件」页开启本次鼠标控制授权。")
            gen = self.generation
        if not accessible():
            raise Denied(UNAVAILABLE)
        return gen

    def _check_valid(self, gen: int) -> None:
        with self.lock:
            if self._stopped or not self.enabled or self.generation != gen:
                raise Denied("鼠标控制授权已暂停或撤销，操作已中止。")
        if not accessible():
            raise Denied(UNAVAILABLE)

    def act(self, steps: list[dict], monitor: int = 1) -> dict:
        if not isinstance(steps, list) or not (1 <= len(steps) <= MAX_MOUSE_STEPS):
            raise Denied(f"steps 必须为 1 到 {MAX_MOUSE_STEPS} 步的鼠标动作列表。")
        gen = self._guard()
        if not self.busy.acquire(False):
            raise Denied("上一组鼠标动作仍在执行，请稍后再试。")
        try:
            box = self.backend.get_monitor_box(monitor)
            executed = []
            check = lambda: self._check_valid(gen)
            current_idx = 0
            try:
                for idx, step in enumerate(steps, 1):
                    current_idx = idx
                    check()
                    key = self.backend.stop_key_pressed()
                    if key:
                        raise UserStopped(key)
                    kind = str(step.get("action") or "").strip().lower()
                    if kind == "wait":
                        ms = max(100, min(MAX_WAIT_MS, int(step.get("ms", 400))))
                        end = time.monotonic() + ms / 1000.0
                        while time.monotonic() < end:
                            check()
                            key = self.backend.stop_key_pressed()
                            if key:
                                raise UserStopped(key)
                            time.sleep(0.03)
                        executed.append(f"等待 {ms}ms")
                        continue
                    if kind == "type":
                        text = str(step.get("text") or "")
                        if not text or len(text) > 200:
                            raise Denied("桌面单次输入文本须为 1~200 字。")
                        proc, title = self.backend.foreground_window()
                        reason = is_sensitive_window(proc, title)
                        if reason:
                            raise Denied(reason)
                        enter = bool(step.get("enter", False))
                        self.backend.type_text(text, enter=enter)
                        executed.append(f"输入文本({len(text)}字)" + (" 并回车" if enter else ""))
                        continue
                    if kind not in ("move", "click", "scroll"):
                        raise Denied(f"第 {idx} 步不支持动作 {kind}，仅支持 move/click/scroll/type/wait。")
                    if "x" not in step or "y" not in step:
                        raise Denied(f"第 {idx} 步缺少归一化坐标 x、y（范围 0~1000）。")
                    sx, sy = norm_to_screen(box, step["x"], step["y"])
                    self.backend.smooth_move(sx, sy, check)
                    key = self.backend.stop_key_pressed()
                    if key:
                        raise UserStopped(key)
                    if kind == "move":
                        executed.append(f"移动到 ({int(step['x'])}, {int(step['y'])})")
                    elif kind == "click":
                        proc, title = self.backend.window_at(sx, sy)
                        reason = is_sensitive_window(proc, title)
                        if reason:
                            raise Denied(reason)
                        button = str(step.get("button") or "left").lower()
                        if button not in ("left", "right"):
                            raise Denied("button 仅支持 left 或 right。")
                        clicks = 2 if int(step.get("clicks", 1)) == 2 else 1
                        self.backend.click(sx, sy, button=button, clicks=clicks)
                        label = "右键" if button == "right" else ("双击" if clicks == 2 else "单击")
                        executed.append(f"{label} ({int(step['x'])}, {int(step['y'])})")
                    elif kind == "scroll":
                        proc, title = self.backend.window_at(sx, sy)
                        reason = is_sensitive_window(proc, title)
                        if reason:
                            raise Denied(reason)
                        direction = str(step.get("direction") or "down").lower()
                        if direction not in ("up", "down"):
                            raise Denied("direction 仅支持 up 或 down。")
                        amount = max(1, min(10, int(step.get("amount", 3))))
                        self.backend.scroll(sx, sy, direction=direction, amount=amount)
                        executed.append(f"向{'下' if direction == 'down' else '上'}滚轮 {amount} 格")
            except UserStopped as exc:
                key_cn = "空格键 (Space)" if exc.key == "Space" else "Esc 键"
                cx, cy = self.backend.get_pos()
                proc, title = self.backend.window_at(cx, cy)
                return {
                    "status": "interrupted_by_user",
                    "interrupted_by_user": True,
                    "stop_key": exc.key,
                    "monitor": monitor,
                    "executed": executed,
                    "remaining_steps": max(0, len(steps) - current_idx + 1),
                    "under_cursor": {"process": proc, "title": title[:80]},
                    "message": f"用户在电脑上按下了 {key_cn}，主动叫停了你的鼠标操作。",
                    "at": now(),
                }
            cx, cy = self.backend.get_pos()
            proc, title = self.backend.window_at(cx, cy)
            return {
                "status": "completed",
                "interrupted_by_user": False,
                "monitor": monitor,
                "executed": executed,
                "under_cursor": {"process": proc, "title": title[:80]},
                "at": now(),
            }
        finally:
            self.busy.release()
