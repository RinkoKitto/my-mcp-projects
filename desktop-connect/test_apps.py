"""Mock and loopback MCP tests for restricted Windows software assistance."""
from concurrent.futures import ThreadPoolExecutor
from queue import Queue
import json
import unittest
from unittest.mock import patch

import httpx

import apps
import server


class FakeBackend:
    def __init__(self):
        self.launched = []
        self.focused = []
        self.invoked = []
        self.windows = {"calculator": 1001, "notepad": 2002}
        self.valid_windows = {("calculator", 1001), ("notepad", 2002)}
        self.raw_controls = [
            {"control_id": "num5Button", "name": "五", "role": "Button", "enabled": True, "visible": True, "value": "secret-val"},
            {"control_id": "hiddenBtn", "name": "隐藏按钮", "role": "Button", "enabled": True, "visible": False},
            {"control_id": "pwdBox", "name": "密码输入", "role": "Edit", "enabled": True, "visible": True, "is_password": True, "value": "p@ss"},
            {"control_id": "secretField", "name": "Password", "role": "Edit", "enabled": True, "visible": True, "value": "topsecret"},
            {"control_id": "docArea", "name": "文本编辑器", "role": "Edit", "enabled": True, "visible": True, "value": "私密草稿内容"},
        ]

    def launch(self, spec):
        self.launched.append(spec.alias)

    def find_window(self, spec):
        return self.windows.get(spec.alias)

    def verify_window(self, spec, hwnd):
        return (spec.alias, hwnd) in self.valid_windows

    def window_action(self, hwnd, action):
        self.focused.append((hwnd, action))

    def inspect_controls(self, hwnd):
        return list(self.raw_controls)

    def invoke_digit(self, hwnd, digit):
        self.invoked.append((hwnd, digit))
        return digit


class AppAssistUnitTests(unittest.TestCase):
    def test_default_deny_and_independence(self):
        svc = server.Service()
        svc.desktop.permit("screen", True)
        svc.desktop.permit("window", True)
        svc.edge.permit(True)
        for name, kind, app, param in [
            ("list_allowed_apps", "list", None, None),
            ("open_allowed_app", "open", "calculator", None),
            ("focus_allowed_window", "focus", "notepad", "focus"),
            ("inspect_allowed_window", "inspect", "notepad", None),
            ("invoke_allowed_control", "invoke", "calculator", "5"),
        ]:
            res = svc.app_call(name, kind, app, param)
            self.assertTrue(res.isError, msg=f"{name} should be denied by default")

    def test_sanitize_controls_filters_sensitive_and_values(self):
        backend = FakeBackend()
        cleaned = apps.sanitize_controls(backend.raw_controls)
        self.assertEqual(len(cleaned), 2)
        self.assertEqual(cleaned[0], {"control_id": "num5Button", "name": "五", "role": "Button", "enabled": True})
        self.assertEqual(cleaned[1], {"control_id": "docArea", "name": "文本编辑器", "role": "Edit", "enabled": True})
        serialized = json.dumps(cleaned, ensure_ascii=False)
        for leaked in ("secret-val", "p@ss", "topsecret", "私密草稿内容", "隐藏按钮", "pwdBox"):
            self.assertNotIn(leaked, serialized)

    def test_invalid_inputs_rejected(self):
        ctrl = apps.AppAssist(backend=FakeBackend())
        ctrl.ask = lambda req: None
        ctrl.permit(True)
        ctrl.set_app("calculator", True)
        ctrl.set_app("notepad", True)
        with self.assertRaises(apps.Denied):
            ctrl.perform("open", "cmd")
        with self.assertRaises(apps.Denied):
            ctrl.perform("open", r"C:\Windows\notepad.exe")
        with self.assertRaises(apps.Denied):
            ctrl.perform("focus", "notepad", "close")
        with self.assertRaises(apps.Denied):
            ctrl.perform("invoke", "notepad", "5")
        with self.assertRaises(apps.Denied):
            ctrl.perform("invoke", "calculator", "+")
        with self.assertRaises(apps.Denied):
            ctrl.perform("invoke", "calculator", "12")

    @patch("apps.accessible", return_value=True)
    def test_confirmation_lifecycle_and_revalidation(self, mock_accessible):
        backend = FakeBackend()
        ctrl = apps.AppAssist(backend=backend)
        q = Queue()
        ctrl.ask = q.put
        ctrl.permit(True)
        ctrl.set_app("calculator", True)
        ctrl.set_app("notepad", True)

        with ThreadPoolExecutor(2) as pool:
            # 1. Approved open + single pending request enforcement
            f1 = pool.submit(ctrl.perform, "open", "calculator")
            req = q.get(timeout=2)
            self.assertEqual(backend.launched, [])
            self.assertIn("计算器", req.target)
            with self.assertRaisesRegex(apps.Denied, "已有待确认"):
                ctrl.perform("open", "notepad")
            ctrl.resolve(req, True)
            out = f1.result(timeout=2)
            self.assertEqual(out["status"], "submitted")
            self.assertEqual(backend.launched, ["calculator"])

            # 2. Denied, expired, master-revoked, app-revoked
            for case in ("deny", "expire", "revoke_master", "revoke_app"):
                f = pool.submit(ctrl.perform, "open", "notepad")
                req = q.get(timeout=2)
                if case == "expire":
                    req.until = 0
                    ctrl.resolve(req, True)
                elif case == "revoke_master":
                    ctrl.permit(False)
                    ctrl.resolve(req, True)
                elif case == "revoke_app":
                    ctrl.set_app("notepad", False)
                    ctrl.resolve(req, True)
                else:
                    ctrl.resolve(req, False)
                with self.assertRaises(apps.Denied):
                    f.result(timeout=2)
                ctrl.permit(True)
                ctrl.set_app("notepad", True)
            self.assertEqual(backend.launched, ["calculator"])

            # 3. Lock screen right before execution cancels action
            f = pool.submit(ctrl.perform, "focus", "calculator", "focus")
            req = q.get(timeout=2)
            mock_accessible.return_value = False
            ctrl.resolve(req, True)
            with self.assertRaisesRegex(apps.Denied, "锁屏"):
                f.result(timeout=2)
            self.assertEqual(backend.focused, [])
            mock_accessible.return_value = True

            # 4. Target window changed/closed before approval cancels action
            f = pool.submit(ctrl.perform, "invoke", "calculator", "5")
            req = q.get(timeout=2)
            backend.valid_windows.discard(("calculator", 1001))
            ctrl.resolve(req, True)
            with self.assertRaisesRegex(apps.Denied, "目标窗口已变化"):
                f.result(timeout=2)
            self.assertEqual(backend.invoked, [])
            backend.valid_windows.add(("calculator", 1001))

            # 5. Service stop cancels pending request
            f = pool.submit(ctrl.perform, "inspect", "notepad")
            req = q.get(timeout=2)
            ctrl.mark_stopped()
            with self.assertRaisesRegex(apps.Denied, "服务已停止"):
                f.result(timeout=2)


class AppAssistLoopbackMCPTests(unittest.TestCase):
    @patch("apps.accessible", return_value=True)
    def test_loopback_mcp_tools_list_and_calls(self, mock_accessible):
        backend = FakeBackend()
        svc = server.Service(host=server.LOCAL, port=28771)
        svc.apps = apps.AppAssist(backend=backend)
        q = Queue()
        svc.apps.ask = q.put
        svc.start()
        try:
            headers = {"Authorization": "Bearer " + svc.token}
            with httpx.Client(trust_env=False, timeout=10) as client:
                # tools/list should expose 15 tools (5 base + 5 app assist + 5 browser)
                r = client.post(svc.url, headers=headers, json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
                self.assertEqual(r.status_code, 200)
                names = {t["name"] for t in r.json()["result"]["tools"]}
                self.assertEqual(len(names), 15)
                for expected in (
                    "get_desktop_status",
                    "get_active_window",
                    "get_desktop_screenshot",
                    "search_edge",
                    "open_edge_page",
                    "list_allowed_apps",
                    "open_allowed_app",
                    "focus_allowed_window",
                    "inspect_allowed_window",
                    "invoke_allowed_control",
                ):
                    self.assertIn(expected, names)

                # Default deny over MCP
                r = client.post(
                    svc.url,
                    headers=headers,
                    json={"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "list_allowed_apps", "arguments": {}}},
                )
                self.assertTrue(r.json()["result"]["isError"])

                # Enable master & calculator + notepad
                svc.apps.permit(True)
                svc.apps.set_app("calculator", True)
                svc.apps.set_app("notepad", True)

                r = client.post(
                    svc.url,
                    headers=headers,
                    json={"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "list_allowed_apps", "arguments": {}}},
                )
                res = r.json()["result"]
                self.assertFalse(res["isError"])
                listed = json.loads(res["content"][0]["text"])
                self.assertEqual([x["alias"] for x in listed["approved_apps"]], ["calculator", "notepad"])

                with ThreadPoolExecutor(1) as pool:
                    # open_allowed_app
                    fut = pool.submit(
                        client.post,
                        svc.url,
                        headers=headers,
                        json={"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "open_allowed_app", "arguments": {"app": "notepad"}}},
                    )
                    req = q.get(timeout=2)
                    svc.apps.resolve(req, True)
                    res = fut.result(timeout=5).json()["result"]
                    self.assertFalse(res["isError"])
                    self.assertEqual(backend.launched, ["notepad"])

                    # focus_allowed_window
                    fut = pool.submit(
                        client.post,
                        svc.url,
                        headers=headers,
                        json={"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "focus_allowed_window", "arguments": {"app": "notepad", "action": "restore"}}},
                    )
                    req = q.get(timeout=2)
                    svc.apps.resolve(req, True)
                    res = fut.result(timeout=5).json()["result"]
                    self.assertFalse(res["isError"])
                    self.assertEqual(backend.focused, [(2002, "restore")])

                    # inspect_allowed_window (sanitized)
                    fut = pool.submit(
                        client.post,
                        svc.url,
                        headers=headers,
                        json={"jsonrpc": "2.0", "id": 6, "method": "tools/call", "params": {"name": "inspect_allowed_window", "arguments": {"app": "calculator"}}},
                    )
                    req = q.get(timeout=2)
                    svc.apps.resolve(req, True)
                    res = fut.result(timeout=5).json()["result"]
                    self.assertFalse(res["isError"])
                    body = res["content"][0]["text"]
                    self.assertIn("num5Button", body)
                    self.assertNotIn("私密草稿内容", body)
                    self.assertNotIn("topsecret", body)

                    # invoke_allowed_control (digit 7)
                    fut = pool.submit(
                        client.post,
                        svc.url,
                        headers=headers,
                        json={"jsonrpc": "2.0", "id": 7, "method": "tools/call", "params": {"name": "invoke_allowed_control", "arguments": {"app": "calculator", "control": "7"}}},
                    )
                    req = q.get(timeout=2)
                    svc.apps.resolve(req, True)
                    res = fut.result(timeout=5).json()["result"]
                    self.assertFalse(res["isError"])
                    self.assertEqual(backend.invoked, [(1001, "7")])

                    # Lock screen denial over MCP
                    mock_accessible.return_value = False
                    r = client.post(
                        svc.url,
                        headers=headers,
                        json={"jsonrpc": "2.0", "id": 8, "method": "tools/call", "params": {"name": "open_allowed_app", "arguments": {"app": "calculator"}}},
                    )
                    self.assertTrue(r.json()["result"]["isError"])
                    self.assertIn("锁屏", r.json()["result"]["content"][0]["text"])
                    mock_accessible.return_value = True

                    # Timeout expiration over MCP (simulate with short deadline)
                    with patch.object(apps, "TIMEOUT_SECONDS", 0.2):
                        r = client.post(
                            svc.url,
                            headers=headers,
                            json={"jsonrpc": "2.0", "id": 9, "method": "tools/call", "params": {"name": "open_allowed_app", "arguments": {"app": "calculator"}}},
                        )
                        self.assertTrue(r.json()["result"]["isError"])
                        self.assertIn("过期", r.json()["result"]["content"][0]["text"])

                # Records must never leak sensitive strings
                self.assertNotIn("私密草稿内容", str(svc.records))
                self.assertNotIn("topsecret", str(svc.records))
        finally:
            svc.stop()


if __name__ == "__main__":
    unittest.main()
