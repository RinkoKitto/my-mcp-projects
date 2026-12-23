import unittest
from unittest.mock import patch
from concurrent.futures import ThreadPoolExecutor
from queue import Queue
import httpx
import actions,vision,server

class Replies(unittest.TestCase):
    def test_list(self):
        self.assertEqual(vision.extract({"choices":[{"message":{"content":[{"type":"text","text":"行一"},{"type":"text","text":"行二"}]}}]}),"行一\n行二")

    def test_alternate(self):
        self.assertEqual(vision.extract({"output":[{"type":"message","content":[{"type":"output_text","text":"答案"}]}]}),"答案")
        self.assertEqual(vision.extract({"candidates":[{"content":{"parts":[{"thought":True,"text":"思考"},{"text":"画面"}]}}]}),"画面")

    def test_stream(self):
        r=httpx.Response(200,text='data: {"choices":[{"delta":{"content":"a"}}]}\n\ndata: {"choices":[{"delta":{"content":" b"}}]}\n\ndata: [DONE]\n')
        self.assertEqual(vision.parse_response(r),"a b")

    def test_thinking(self):
        with self.assertRaisesRegex(vision.VisionError,"推理字段"):
            vision.extract({"choices":[{"message":{"content":None,"reasoning_content":"private"}}]})

    def test_limit(self):
        with self.assertRaisesRegex(vision.VisionError,"额度"):
            vision.extract({"choices":[{"message":{"content":""},"finish_reason":"length"}]})

    def test_refusal(self):
        with self.assertRaisesRegex(vision.VisionError,"拒绝"):
            vision.extract({"choices":[{"message":{"refusal":"refused"}}]})

    def test_empty(self):
        with self.assertRaisesRegex(vision.VisionError,"无可见正文"):
            vision.extract({"choices":[{"message":{"content":""}}]})

    @patch("vision.httpx.Client")
    def test_proxy_and_timeouts(self, client_cls):
        post = client_cls.return_value.__enter__.return_value.post
        post.return_value.is_success = True
        post.return_value.json.return_value = {"choices": [{"message": {"content": "ok"}}]}
        self.assertEqual(vision.describe(("https://example.com/v1", "k", "m"), "AA==", "image/png"), "ok")
        self.assertTrue(client_cls.call_args.kwargs["trust_env"])
        self.assertEqual(vision.describe(("http://127.0.0.1:8000/v1", "k", "m"), "AA==", "image/png"), "ok")
        self.assertFalse(client_cls.call_args.kwargs["trust_env"])
        post.side_effect = httpx.ConnectTimeout("connect")
        with self.assertRaisesRegex(vision.VisionError, "系统代理"):
            vision.describe(("https://example.com/v1", "k", "m"), "AA==", "image/png")
        post.side_effect = httpx.ReadTimeout("read")
        with self.assertRaisesRegex(vision.VisionError, "60 秒"):
            vision.describe(("https://example.com/v1", "k", "m"), "AA==", "image/png")

class Browser(unittest.TestCase):
    def test_path(self):
        self.assertEqual(actions.edge_path().name,"msedge.exe")

    def test_invalid(self):
        for value in ["file:///x","https://127.0.0.1","http://example.com","https://bad.local","https://a.com:90","https://x@y.com","https://a.com\\abc","https://a.com/\n"]:
            with self.assertRaises(actions.Denied):
                actions.destination("open",value)

    def test_default(self):
        s=server.Service()
        self.assertTrue(s.edge_call("search_edge","search","hello").isError)

    @patch("actions.accessible",return_value=True)
    @patch("actions.subprocess.Popen")
    def test_grants(self,launch,_):
        control=actions.Edge()
        q=Queue()
        control.ask=q.put
        control.permit(True)
        with ThreadPoolExecutor(1) as pool:
            f=pool.submit(control.perform,"search","a & b")
            req=q.get(timeout=2)
            launch.assert_not_called()
            control.resolve(req,True)
            self.assertIn("Edge",f.result())
            self.assertEqual(launch.call_args.args[0][1],"https://www.bing.com/search?q=a+%26+b")
            for decline in ("cancel","revoke","expire"):
                f=pool.submit(control.perform,"open","https://example.com")
                req=q.get(timeout=2)
                if decline=="revoke": control.permit(False)
                if decline=="expire": req.until=0
                control.resolve(req,decline!="cancel")
                with self.assertRaises(actions.Denied):f.result()
                control.permit(True)
            launch.assert_called_once()

