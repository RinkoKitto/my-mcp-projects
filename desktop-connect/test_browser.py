"""Unit and loopback MCP tests for isolated autonomous browser + payment guardrails."""
import json
import unittest
from unittest.mock import patch

import httpx

import browser
import server


class FakeBrowserBackend:
    def __init__(self):
        self.opened = []
        self.acted = []
        self.closed = 0

    def open_url(self, url, max_chars=2200):
        self.opened.append(url)
        return browser.sanitize_snapshot(
            {
                "title": "示例页面",
                "url": url,
                "text": "这是一段正文内容。",
                "elements": [
                    {"id": 1, "tag": "input", "input_type": "text", "label": "站内搜索"},
                    {"id": 2, "tag": "a", "label": "查看详情", "href": "https://example.com/post"},
                    {"id": 3, "tag": "button", "label": "立即支付 99 元"},
                    {"id": 4, "tag": "input", "input_type": "password", "label": "登录密码"},
                ],
            },
            max_chars=max_chars,
        )

    def read_page(self, max_chars=2200):
        return self.open_url(self.opened[-1] if self.opened else "https://example.com", max_chars=max_chars)

    def act(self, steps, check_abort, max_chars=2200):
        for s in steps:
            check_abort()
        self.acted.append(steps)
        snap = self.read_page(max_chars=max_chars)
        snap["executed"] = [s.get("action") for s in steps]
        return snap

    def close(self):
        self.closed += 1


class BrowserGuardrailTests(unittest.TestCase):
    def test_payment_and_invalid_urls_blocked(self):
        for bad in (
            "https://www.alipay.com/home",
            "https://pay.weixin.qq.com/index",
            "https://checkout.stripe.com/c/pay/123",
            "https://www.icbc.com.cn/",
            "https://shop.example.com/checkout?item=1",
            "https://shop.example.com/order/confirm",
            "https://shop.example.com/wallet/recharge",
            "http://example.com",
            "https://127.0.0.1/test",
            "https://192.168.0.1/admin",
            "https://internal.local/page",
            "file:///C:/Windows/win.ini",
            "javascript:alert(1)",
        ):
            with self.assertRaises(browser.Denied, msg=f"Should block: {bad}"):
                browser.validate_url(bad)

    def test_normal_urls_allowed(self):
        for good in (
            "https://www.bilibili.com",
            "https://www.bing.com/search?q=python",
            "https://zh.wikipedia.org/wiki/Python",
        ):
            self.assertEqual(browser.validate_url(good), good)

    def test_payment_text_and_sensitive_inputs(self):
        for txt in ("立即支付", "去结算", "提交订单", "开通会员", "打赏作者", "Proceed to Checkout", "Buy Now"):
            self.assertTrue(browser.is_payment_text(txt), msg=txt)
        for safe in ("下一页", "查看详情", "播放视频", "搜索", "返回首页"):
            self.assertFalse(browser.is_payment_text(safe), msg=safe)
        self.assertTrue(browser.is_sensitive_input({"input_type": "password", "label": "输入"}))
        self.assertTrue(browser.is_sensitive_input({"input_type": "text", "placeholder": "请输入短信验证码"}))
        self.assertTrue(browser.is_sensitive_input({"input_type": "text", "label": "银行卡号"}))
        self.assertFalse(browser.is_sensitive_input({"input_type": "text", "placeholder": "搜你想看的视频"}))
        # P1-4: live element check catches form_action to payment URL
        with self.assertRaises(browser.Denied):
            browser.check_live_element({"label": "提交", "form_action": "https://shop.example.com/checkout"}, is_input=False)
        with self.assertRaises(browser.Denied):
            browser.check_live_element({"input_type": "password", "label": "pin"}, is_input=True)

    def test_snapshot_sanitization(self):
        snap = FakeBrowserBackend().open_url("https://example.com")
        ids = [e["id"] for e in snap["elements"]]
        self.assertEqual(ids, [1, 2, 3])  # password input id=4 filtered out
        pay_el = [e for e in snap["elements"] if e["id"] == 3][0]
        self.assertTrue(pay_el.get("blocked"))
        self.assertIn("已锁定·涉及支付", pay_el["label"])

    @patch("guard.accessible", return_value=True)
    def test_agent_default_deny_batch_limit_and_lock(self, mock_acc):
        backend = FakeBrowserBackend()
        agent = browser.BrowserAgent(backend=backend)
        with self.assertRaises(browser.Denied):
            agent.search("猫猫")
        agent.permit(True)
        with self.assertRaises(browser.Denied):
            agent.act([])
        with self.assertRaises(browser.Denied):
            agent.act([{"action": "scroll"}] * 6)
        mock_acc.return_value = False
        with self.assertRaisesRegex(browser.Denied, "锁屏"):
            agent.open("https://example.com")
        mock_acc.return_value = True
        res = agent.search("可爱小猫", "bing")
        self.assertIn("bing.com", res["url"])
        res2 = agent.act([{"action": "click", "id": 2}, {"action": "scroll", "direction": "down"}])
        self.assertEqual(res2["executed"], ["click", "scroll"])
        agent.close()
        self.assertEqual(backend.closed, 1)


class BrowserLoopbackMCPTests(unittest.TestCase):
    @patch("guard.accessible", return_value=True)
    def test_loopback_mcp_browser_tools(self, _):
        backend = FakeBrowserBackend()
        svc = server.Service(host=server.LOCAL, port=28779)
        svc.browser = browser.BrowserAgent(backend=backend)
        svc.start()
        try:
            headers = {"Authorization": "Bearer " + svc.token}
            with httpx.Client(trust_env=False, timeout=10) as client:
                # Default deny
                r = client.post(
                    svc.url,
                    headers=headers,
                    json={"jsonrpc": "2.0", "id": 1, "method": "tools/call", "params": {"name": "browser_search", "arguments": {"query": "test"}}},
                )
                self.assertTrue(r.json()["result"]["isError"])

                # Enable autonomous browser
                svc.browser.permit(True)
                r = client.post(
                    svc.url,
                    headers=headers,
                    json={"jsonrpc": "2.0", "id": 2, "method": "tools/call", "params": {"name": "browser_search", "arguments": {"query": "今日天气", "engine": "bing"}}},
                )
                res = r.json()["result"]
                self.assertFalse(res["isError"])
                data = json.loads(res["content"][0]["text"])
                self.assertIn("bing.com", data["url"])

                # Payment URL blocked over MCP
                r = client.post(
                    svc.url,
                    headers=headers,
                    json={"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "browser_open", "arguments": {"url": "https://www.alipay.com/"}}},
                )
                self.assertTrue(r.json()["result"]["isError"])
                self.assertIn("付款/资金安全护栏", r.json()["result"]["content"][0]["text"])

                # Batch act over MCP
                r = client.post(
                    svc.url,
                    headers=headers,
                    json={"jsonrpc": "2.0", "id": 4, "method": "tools/call", "params": {"name": "browser_act", "arguments": {"steps": [{"action": "click", "id": 2}, {"action": "scroll", "direction": "down"}]}}},
                )
                self.assertFalse(r.json()["result"]["isError"])

                # Close over MCP
                r = client.post(
                    svc.url,
                    headers=headers,
                    json={"jsonrpc": "2.0", "id": 5, "method": "tools/call", "params": {"name": "browser_close", "arguments": {}}},
                )
                self.assertFalse(r.json()["result"]["isError"])
                self.assertEqual(backend.closed, 1)
        finally:
            svc.stop()


if __name__ == "__main__":
    unittest.main()
