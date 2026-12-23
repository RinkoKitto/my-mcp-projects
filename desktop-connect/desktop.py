"""Windows desktop probes. No frame cache, files or background capture."""
import ctypes as ct
from datetime import datetime
from io import BytesIO
import os
import threading
import time

import mss
from PIL import Image, ImageDraw
import psutil
import win32api
import win32gui
import win32process
import win32ts

VERSION = "1.4.0-proto"
UNAVAILABLE = "桌面不可访问。请检查锁屏、安全桌面或会话断开状态。"


class Denied(Exception):
    pass


def now():
    return datetime.now().astimezone().isoformat(timespec="milliseconds")


def accessible():
    try:
        sid = win32ts.ProcessIdToSessionId(os.getpid())
        if win32ts.WTSQuerySessionInformation(None, sid, win32ts.WTSConnectState) != 0:
            return False
        user = ct.windll.user32
        user.OpenInputDesktop.restype = ct.c_void_p
        desk = ct.c_void_p(user.OpenInputDesktop(0, False, 1))
        if not desk:
            return False  # DESKTOP_READOBJECTS
        try:
            name = ct.create_unicode_buffer(256)
            ok = ct.windll.user32.GetUserObjectInformationW(
                desk, 2, name, ct.sizeof(name), ct.byref(ct.c_ulong()))
            return bool(ok and name.value.lower() == "default")
        finally:
            user.CloseDesktop(desk)
    except Exception:
        return False


def displays(sct):
    # MSS index 0 is the entire virtual desktop. Never offer it.
    return sorted(sct.monitors[1:], key=lambda m: not m.get("is_primary", m["left"] == m["top"] == 0))


def monitor_count():
    try:
        with mss.MSS() as sct:
            return len(displays(sct))
    except Exception:
        return 0


REGIONS = {"full":(0,0,1,1), "left":(0,0,.5,1), "center":(.25,0,.75,1),
           "right":(.5,0,1,1), "top_left":(0,0,.5,.5), "top_right":(.5,0,1,.5),
           "bottom_left":(0,.5,.5,1), "bottom_right":(.5,.5,1,1)}

def region_box(screen,region):
    if region not in REGIONS:
        raise Denied("未知画面区域")
    x,y,r,b=REGIONS[region]
    w,h=screen["width"],screen["height"]
    return dict(left=screen["left"]+round(w*x),top=screen["top"]+round(h*y),
                width=round(w*r)-round(w*x),height=round(h*b)-round(h*y))

def draw_grid(image: Image.Image) -> Image.Image:
    """Overlay a light 0..1000 coordinate grid to help accurate mouse targeting."""
    base = image.convert("RGBA")
    overlay = Image.new("RGBA", base.size, (0, 0, 0, 0))
    draw = ImageDraw.Draw(overlay)
    w, h = base.size
    for step in range(100, 1000, 100):
        x = round(w * step / 1000.0)
        y = round(h * step / 1000.0)
        draw.line([(x, 0), (x, h)], fill=(0, 180, 140, 110), width=1)
        draw.line([(0, y), (w, y)], fill=(0, 180, 140, 110), width=1)
        draw.rectangle([x + 2, 2, x + 30, 16], fill=(15, 45, 55, 170))
        draw.text((x + 4, 3), str(step), fill=(255, 255, 255, 230))
        draw.rectangle([2, y + 2, 30, y + 16], fill=(15, 45, 55, 170))
        draw.text((4, y + 3), str(step), fill=(255, 255, 255, 230))
    return Image.alpha_composite(base, overlay).convert("RGB")


def grab(number, quality, region="full", grid=False):
    started = time.monotonic()
    with mss.MSS() as sct:
        screens = displays(sct)
        if not 1 <= number <= len(screens):
            raise Denied("显示器编号不可用，请先查询桌面状态。")
        screen=screens[number-1]
        raw = sct.grab(region_box(screen,region))
        stamp = now()
    image = Image.frombytes("RGB", raw.size, raw.bgra, "raw", "BGRX")
    original = (screen["width"],screen["height"])
    del raw
    if image.getbbox() is None:
        raise Denied("画面全黑，可能受系统保护，未返回图片。")
    if grid and region == "full":
        image = draw_grid(image)
    if quality == 82:
        image.thumbnail((1600, 1600), Image.Resampling.LANCZOS)
    buf = BytesIO()
    if quality == 100:
        image.save(buf, format="PNG", compress_level=3)
    else:
        image.save(buf, format="JPEG", quality=quality, subsampling=0 if quality>=90 else 2)
    if time.monotonic() - started > 5:
        raise Denied("截图耗时过长，已丢弃，请重试。")
    return dict(captured_at=stamp, monitor=number, original_resolution=list(original),
                resolution=list(image.size),region=region,grid=bool(grid and region=="full")), buf.getvalue()


def active_window():
    handle = win32gui.GetForegroundWindow()
    if not handle:
        raise Denied("没有可读取的前台窗口。")
    pid = win32process.GetWindowThreadProcessId(handle)[1]
    process = psutil.Process(pid)
    exe = process.name()
    if exe.lower() in ("logonui.exe", "lockapp.exe", "consent.exe"):
        raise Denied(UNAVAILABLE)
    app = os.path.splitext(exe)[0]
    try:
        # Only the executable's product label, never the document open in it.
        path = process.exe()
        lang, cp = win32api.GetFileVersionInfo(path, r"\VarFileInfo\Translation")[0]
        app = win32api.GetFileVersionInfo(path, fr"\StringFileInfo\{lang:04x}{cp:04x}\ProductName") or app
    except Exception:
        pass
    title = win32gui.GetWindowText(handle)
    if handle != win32gui.GetForegroundWindow():
        raise Denied("窗口切换中，请重试。")
    return dict(software=app, title=title, process=exe, captured_at=now())


class Desktop:
    def __init__(self):
        self.guard = threading.Lock()
        self.capture_lock = threading.Lock()
        self.allowed = {"screen": False, "window": False}
        self.generation = dict.fromkeys(self.allowed, 0)
        self.last = None
        self.monitor = 1
        self.quality = 95

    def permit(self, kind, enabled):
        with self.guard:
            self.allowed[kind] = enabled
            self.generation[kind] += 1

    def status(self):
        available = accessible()
        count = monitor_count() if available else 0
        with self.guard:
            return dict(connection="online", screenshot_allowed=self.allowed["screen"],
                        window_allowed=self.allowed["window"], desktop_accessible=available,
                        monitor_count=count if available and count else None, default_monitor=self.monitor,
                        version=VERSION, last_successful_screenshot=self.last)

    def read(self, kind, monitor=None, region="full", grid=False):
        with self.guard:
            if not self.allowed[kind]:
                raise Denied("截图权限已关闭。" if kind == "screen" else "窗口读取权限已关闭。")
            generation = self.generation[kind]
        if not accessible():
            raise Denied(UNAVAILABLE)
        if kind == "screen":
            if not self.capture_lock.acquire(False):
                raise Denied("当前有截图请求正在进行，请稍后再试。")
            try:
                result = grab(self.monitor if monitor is None else monitor, self.quality, region, grid)
            finally:
                self.capture_lock.release()
        else:
            result = active_window()
        if not accessible():
            raise Denied(UNAVAILABLE)
        with self.guard:
            if self.generation[kind] != generation:
                raise Denied("权限已变更，结果已丢弃。")
            if kind == "screen":
                self.last = result[0]["captured_at"]
        return result
