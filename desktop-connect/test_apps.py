"""Unit and loopback MCP tests for sandboxed Desktop creation & Notepad studio."""
import json
from pathlib import Path
import tempfile
import unittest
from unittest.mock import patch

import httpx

import apps
import server


class FakeStudioBackend(apps.StudioBackend):
    def __init__(self, root_dir: Path):
        super().__init__(root_dir=root_dir)
        self.opened_notepad = []
        self.opened_edge = []
        self.window_ops = []
        self.notepad_hwnd = 2002

    def open_in_notepad(self, target=None):
        self.opened_notepad.append(target.name if target else None)

    def open_in_edge(self, target):
        self.opened_edge.append(target.name)

    def find_notepad_window(self):
        return self.notepad_hwnd

    def window_action(self, hwnd, action):
        self.window_ops.append((hwnd, action))


class StudioUnitTests(unittest.TestCase):
    def test_filename_and_extension_guardrails(self):
        for bad in (
            "",
            "../evil.txt",
            r"a\b.txt",
            "a/b.html",
            "C:test.txt",
            "run.exe",
            "script.bat",
            "payload.ps1",
            "auto.cmd",
            "helper.py",
            "CON.txt",
            ".hidden.txt",
            "a" * 81 + ".txt",
        ):
            with self.assertRaises(apps.Denied, msg=f"Should reject: {bad}"):
                apps.validate_filename(bad)
        for good in ("hello.txt", "note.md", "demo.html", "style.css", "app.js", "icon.svg", "data.json"):
            self.assertEqual(apps.validate_filename(good), good)

    @patch("guard.accessible", return_value=True)
    def test_write_read_open_and_size_limit(self, mock_acc):
        with tempfile.TemporaryDirectory() as tmp:
            backend = FakeStudioBackend(Path(tmp))
            studio = apps.DesktopStudio(backend=backend)

            # Default deny
            with self.assertRaises(apps.Denied):
                studio.write("hi.txt", "hello")
            with self.assertRaises(apps.Denied):
                studio.read()

            studio.permit(True)

            # Write .txt -> opens in Notepad
            r1 = studio.write("note.txt", "今日随手记")
            self.assertEqual(r1["opened_with"], "notepad")
            self.assertEqual(backend.opened_notepad, ["note.txt"])

            # P2-7: Duplicate filename rejected unless overwrite=True
            with self.assertRaisesRegex(apps.Denied, "已存在"):
                studio.write("note.txt", "覆盖内容")
            studio.write("note.txt", "更新后的随手记", open_after=False, overwrite=True)
            self.assertEqual(studio.read("note.txt")["content"], "更新后的随手记")

            # P2-6: Revoking authorization before preview prevents auto-opening Notepad
            orig_write = backend.write_file
            def write_then_revoke(fn, body, overwrite=False):
                res = orig_write(fn, body, overwrite=overwrite)
                studio.permit(False)
                return res
            backend.write_file = write_then_revoke
            with self.assertRaisesRegex(apps.Denied, "暂停或撤销"):
                studio.write("revoked.txt", "不会自动打开", open_after=True)
            self.assertNotIn("revoked.txt", backend.opened_notepad)
            backend.write_file = orig_write
            studio.permit(True)

            # Write .html -> opens in Edge
            r2 = studio.write("page.html", "<h1>Hi</h1>")
            self.assertEqual(r2["opened_with"], "edge")
            self.assertEqual(backend.opened_edge, ["page.html"])

            # List & read back
            listing = studio.read()
            self.assertEqual({f["filename"] for f in listing["files"]}, {"note.txt", "revoked.txt", "page.html"})
            content = studio.read("note.txt")
            self.assertEqual(content["content"], "更新后的随手记")

            # Size limit > 200 KB rejected
            with self.assertRaises(apps.Denied):
                studio.write("big.txt", "a" * (apps.MAX_FILE_BYTES + 1))

            # Notepad actions (no close allowed)
            studio.notepad("open")
            studio.notepad("focus")
            studio.notepad("minimize")
            self.assertEqual(backend.window_ops, [(2002, "focus"), (2002, "minimize")])
            with self.assertRaises(apps.Denied):
                studio.notepad("close")

            # Lock screen denies
            mock_acc.return_value = False
            with self.assertRaisesRegex(apps.Denied, "锁屏"):
                studio.write("blocked.txt", "x")


class StudioLoopbackMCPTests(unittest.TestCase):
    @patch("guard.accessible", return_value=True)
    def test_loopback_mcp_13_tools_and_studio(self, _):
        with tempfile.TemporaryDirectory() as tmp:
            backend = FakeStudioBackend(Path(tmp))
            svc = server.Service(host=server.LOCAL, port=28773)
            svc.studio = apps.DesktopStudio(backend=backend)
            svc.start()
            try:
                headers = {"Authorization": "Bearer " + svc.token}
                with httpx.Client(trust_env=False, timeout=10) as client:
                    # 15 tools total
                    r = client.post(svc.url, headers=headers, json={"jsonrpc": "2.0", "id": 1, "method": "tools/list"})
                    self.assertEqual(r.status_code, 200)
                    names = {t["name"] for t in r.json()["result"]["tools"]}
                    self.assertEqual(len(names), 15)
                    self.assertNotIn("invoke_allowed_control", names)
                    self.assertNotIn("open_allowed_app", names)
                    for expected in ("write_desktop_file", "read_desktop_files", "focus_notepad", "browser_search", "browser_act"):
                        self.assertIn(expected, names)

                    # Default deny
                    r = client.post(
                        svc.url,
                        headers=headers,
                        json={"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "write_desktop_file", "arguments": {"filename": "a.txt", "content": "hi"}}},
                    )
                    self.assertTrue(r.json()["result"]["isError"])

                    # Enable & write HTML + read back
                    svc.studio.permit(True)
                    r = client.post(
                        svc.url,
                        headers=headers,
                        json={"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "write_desktop_file", "arguments": {"filename": "gift.html", "content": "<h1>Hello</h1>", "open_after": True}}},
                    )
                    res = r.json()["result"]
                    self.assertFalse(res["isError"])
                    self.assertEqual(json.loads(res["content"][0]["text"])["opened_with"], "edge")

                    r = client.post(
                        svc.url,
                        headers=headers,
                        json={"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "read_desktop_files", "arguments": {"filename": "gift.html"}}},
                    )
                    res = r.json()["result"]
                    self.assertFalse(res["isError"])
                    self.assertIn("<h1>Hello</h1>", res["content"][0]["text"])

                    # Reject executable extension
                    r = client.post(
                        svc.url,
                        headers=headers,
                        json={"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "write_desktop_file", "arguments": {"filename": "bad.bat", "content": "echo hi"}}},
                    )
                    self.assertTrue(r.json()["result"]["isError"])
            finally:
                svc.stop()


if __name__ == "__main__":
    unittest.main()
