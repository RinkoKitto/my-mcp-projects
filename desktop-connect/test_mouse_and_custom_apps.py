"""Unit and loopback MCP tests for controlled mouse and user custom apps."""
import json
import os
import unittest
from unittest.mock import patch

import httpx
from PIL import Image

import apps
import desktop
import mouse
import server


class FakeMouseBackend:
    def __init__(self):
        self.pos = (500, 500)
        self.clicked = []
        self.scrolled = []
        self.typed = []
        self.under = (7777, 8888, "paint.exe", "画画软件 - 未命名")
        self.stop_key = None
        self.on_window_at = None

    def stop_key_pressed(self):
        return self.stop_key

    def get_monitor_box(self, monitor):
        return {"left": 0, "top": 0, "width": 3440, "height": 1440}

    def get_pos(self):
        return self.pos

    def set_pos(self, x, y):
        self.pos = (x, y)

    def window_at(self, x, y):
        if self.on_window_at:
            self.on_window_at()
        return self.under

    def smooth_move(self, tx, ty, check_abort):
        check_abort()
        if self.stop_key:
            raise mouse.UserStopped(self.stop_key)
        self.pos = (tx, ty)

    def click(self, x, y, button="left", clicks=1):
        self.clicked.append((x, y, button, clicks))

    def scroll(self, x, y, direction="down", amount=3):
        self.scrolled.append((x, y, direction, amount))

    def foreground_window(self):
        return self.under

    def type_text(self, text, enter=False):
        self.typed.append((text, enter))


class FakeCustomAppBackend:
    def __init__(self):
        self.launched = []
        self.closed = []
        self.running = {"C:\\Games\\DemoGame.exe": [9001]}

    def launch(self, exe_path):
        self.launched.append(exe_path)

    def find_windows(self, exe_path):
        return list(self.running.get(exe_path, []))

    def close_windows(self, hwnds):
        self.closed.extend(hwnds)
        return len(hwnds)


class MouseAndCustomAppsTests(unittest.TestCase):
    def test_norm_to_screen_and_grid(self):
        box = {"left": 0, "top": 0, "width": 3440, "height": 1440}
        self.assertEqual(mouse.norm_to_screen(box, 0, 0), (0, 0))
        self.assertEqual(mouse.norm_to_screen(box, 500, 500), (1720, 720))
        self.assertEqual(mouse.norm_to_screen(box, 1000, 1000), (3439, 1439))
        im = Image.new("RGB", (600, 300), "white")
        gridded = desktop.draw_grid(im)
        self.assertEqual(gridded.size, (600, 300))

    def test_sensitive_window_blocklist(self):
        # P1-1: own PID & DesktopConnect title blocked
        self.assertIsNotNone(mouse.is_sensitive_window("python.exe", "任何标题", pid=os.getpid(), hwnd=123))
        self.assertIsNotNone(mouse.is_sensitive_window("python.exe", "DesktopConnect", pid=99999, hwnd=123))
        # P1-3: unknown / unidentified windows fail-closed
        self.assertIsNotNone(mouse.is_sensitive_window("", "", pid=0, hwnd=0))
        self.assertIsNotNone(mouse.is_sensitive_window("", "Elevated App", pid=99999, hwnd=123))
        for proc, title in (
            ("cmd.exe", "命令提示符"),
            ("powershell.exe", "Windows PowerShell"),
            ("WeChat.exe", "微信"),
            ("QQ.exe", "QQ"),
            ("Taskmgr.exe", "任务管理器"),
            ("msedge.exe", "支付宝 - 收银台"),
            ("chrome.exe", "Checkout - PayPal"),
        ):
            self.assertIsNotNone(mouse.is_sensitive_window(proc, title, pid=99999, hwnd=123), msg=f"{proc}/{title}")
        self.assertIsNone(mouse.is_sensitive_window("CLIPStudioPaint.exe", "画布 1", pid=99999, hwnd=123))

    @patch("guard.accessible", return_value=True)
    def test_mouse_agent_flow_and_guardrails(self, _):
        backend = FakeMouseBackend()
        agent = mouse.MouseAgent(backend=backend)
        with self.assertRaises(mouse.Denied):
            agent.act([{"action": "move", "x": 500, "y": 500}])
        agent.permit(True)
        res = agent.act([
            {"action": "click", "x": 500, "y": 500, "button": "left", "clicks": 1},
            {"action": "type", "text": "你好 Simon", "enter": True},
            {"action": "scroll", "x": 500, "y": 500, "direction": "down", "amount": 3},
        ])
        self.assertEqual(res["status"], "completed")
        self.assertEqual(backend.clicked, [(1720, 720, "left", 1)])
        self.assertEqual(backend.typed, [("你好 Simon", True)])
        self.assertEqual(backend.scrolled, [(1720, 720, "down", 3)])

        # Sensitive window under cursor blocks click & foreground type
        backend.under = (7777, 8888, "WeChat.exe", "微信")
        with self.assertRaisesRegex(mouse.Denied, "受保护窗口"):
            agent.act([{"action": "click", "x": 500, "y": 500}])
        with self.assertRaisesRegex(mouse.Denied, "受保护窗口"):
            agent.act([{"action": "type", "text": "hello"}])

        # P1-1: DesktopConnect own PID blocked
        backend.under = (7777, os.getpid(), "python.exe", "DesktopConnect · 电脑端确认")
        with self.assertRaisesRegex(mouse.Denied, "DesktopConnect"):
            agent.act([{"action": "click", "x": 500, "y": 500}])

        # P1-3: Unknown window fails closed
        backend.under = (0, 0, "", "")
        with self.assertRaisesRegex(mouse.Denied, "无法识别"):
            agent.act([{"action": "click", "x": 500, "y": 500}])

        # P1-2: Revoking authorization during target identification cancels click
        backend.under = (7777, 8888, "paint.exe", "画画软件")
        backend.clicked.clear()
        backend.on_window_at = lambda: agent.permit(False)
        with self.assertRaisesRegex(mouse.Denied, "暂停或撤销"):
            agent.act([{"action": "click", "x": 500, "y": 500}])
        self.assertEqual(backend.clicked, [])
        backend.on_window_at = None
        agent.permit(True)

        # P1-2: User pressing Space latches authorization OFF even after releasing key
        backend.stop_key = "Space"
        stopped = agent.act([{"action": "move", "x": 200, "y": 200}, {"action": "click", "x": 200, "y": 200}])
        self.assertEqual(stopped["status"], "interrupted_by_user")
        self.assertTrue(stopped["interrupted_by_user"])
        self.assertTrue(stopped["authorization_revoked"])
        self.assertFalse(agent.enabled)
        self.assertEqual(stopped["stop_key"], "Space")
        self.assertEqual(stopped["remaining_steps"], 2)
        self.assertIn("空格键", stopped["message"])
        # Releasing Space still denies next call until user re-enables
        backend.stop_key = None
        with self.assertRaisesRegex(mouse.Denied, "开启本次鼠标控制授权"):
            agent.act([{"action": "click", "x": 200, "y": 200}])

    @patch("guard.accessible", return_value=True)
    def test_custom_apps_open_and_graceful_close(self, _):
        backend = FakeCustomAppBackend()
        ctrl = apps.CustomApps(backend=backend)
        ctrl.configure([
            {"alias": "画画软件", "path": r"C:\Apps\Paint.exe", "allow_open": True, "allow_close": True},
            {"alias": "我的游戏", "path": r"C:\Games\DemoGame.exe", "allow_open": False, "allow_close": True},
            {"alias": "非法终端", "path": r"C:\Windows\System32\cmd.exe", "allow_open": True, "allow_close": True},
        ])
        with self.assertRaises(apps.Denied):
            ctrl.list_allowed()
        ctrl.permit(True)
        listed = ctrl.list_allowed()
        # cmd.exe filtered out; disk paths never exposed
        self.assertEqual([a["alias"] for a in listed["apps"]], ["画画软件", "我的游戏"])
        self.assertNotIn("C:\\", json.dumps(listed, ensure_ascii=False))

        # Open drawing software
        r_open = ctrl.control("画画软件", "open")
        self.assertEqual(r_open["status"], "submitted")
        self.assertEqual(backend.launched, [r"C:\Apps\Paint.exe"])

        # Game has allow_open=False, allow_close=True
        with self.assertRaises(apps.Denied):
            ctrl.control("我的游戏", "open")
        r_close = ctrl.control("我的游戏", "close")
        self.assertEqual(r_close["windows_notified"], 1)
        self.assertEqual(backend.closed, [9001])

    def test_custom_app_full_path_matching(self):
        # P2-5: Two same-name EXEs in different directories must not be confused
        fake_windows = {
            101: (1001, r"C:\Games\A\app.exe"),
            202: (2002, r"C:\Work\B\app.exe"),
        }

        def fake_enum(cb, _):
            for h in fake_windows:
                cb(h, None)

        class FakeProc:
            def __init__(self, pid):
                self._exe = next(v[1] for v in fake_windows.values() if v[0] == pid)
            def exe(self):
                return self._exe

        with patch("apps.win32gui.EnumWindows", side_effect=fake_enum), \
             patch("apps.win32gui.IsWindow", return_value=True), \
             patch("apps.win32gui.IsWindowVisible", return_value=True), \
             patch("apps.win32process.GetWindowThreadProcessId", side_effect=lambda h: (1, fake_windows[h][0])), \
             patch("apps.psutil.Process", side_effect=FakeProc):
            real_backend = apps.CustomAppBackend()
            self.assertEqual(real_backend.find_windows(r"C:\Games\A\app.exe"), [101])
            self.assertEqual(real_backend.find_windows(r"C:\Work\B\app.exe"), [202])

    @patch("guard.accessible", return_value=True)
    def test_loopback_mcp_mouse_and_custom_apps(self, _):
        svc = server.Service(host=server.LOCAL, port=28783)
        svc.mouse = mouse.MouseAgent(backend=FakeMouseBackend())
        svc.custom_apps = apps.CustomApps(backend=FakeCustomAppBackend())
        svc.custom_apps.configure([
            {"alias": "画画软件", "path": r"C:\Apps\Paint.exe", "allow_open": True, "allow_close": True},
        ])
        svc.start()
        try:
            headers = {"Authorization": "Bearer " + svc.token}
            with httpx.Client(trust_env=False, timeout=10) as client:
                svc.mouse.permit(True)
                svc.custom_apps.permit(True)
                r = client.post(
                    svc.url,
                    headers=headers,
                    json={"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "mouse_act", "arguments": {"steps": [{"action": "move", "x": 400, "y": 300}]}}},
                )
                self.assertFalse(r.json()["result"]["isError"])
                r = client.post(
                    svc.url,
                    headers=headers,
                    json={"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "custom_app", "arguments": {"action": "list"}}},
                )
                self.assertFalse(r.json()["result"]["isError"])
                self.assertIn("画画软件", r.json()["result"]["content"][0]["text"])
                # Fuzzy 1-call open without listing first
                r = client.post(
                    svc.url,
                    headers=headers,
                    json={"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "custom_app", "arguments": {"action": "open", "alias": "画画"}}},
                )
                self.assertFalse(r.json()["result"]["isError"])
        finally:
            svc.stop()


if __name__ == "__main__":
    unittest.main()
