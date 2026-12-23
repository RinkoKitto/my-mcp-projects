import json, tempfile, unittest
from pathlib import Path
from unittest.mock import patch, MagicMock
import settings, desktop, vision, server
from PIL import Image
from io import BytesIO
import base64

class Release(unittest.TestCase):
    def test_settings(self):
        with tempfile.TemporaryDirectory() as folder:
            f=Path(folder)/"prefs"
            cfg=settings.load(f)
            self.assertFalse(cfg["vision"])
            self.assertNotIn(cfg["token"].encode(),f.read_bytes())
            self.assertEqual(cfg,settings.load(f))

    def test_regions(self):
        m=dict(left=-3440,top=0,width=3440,height=1440)
        self.assertEqual(desktop.region_box(m,"center"),dict(left=-2580,top=0,width=1720,height=1440))
        self.assertEqual(desktop.region_box(m,"bottom_right"),dict(left=-1720,top=720,width=1720,height=720))

    def test_url(self):
        for url in ("https://example.org","https://example.org/v1/","https://example.org/v1/chat/completions"):
            self.assertEqual(vision.endpoint(url),"https://example.org/v1/chat/completions")
        with self.assertRaises(vision.VisionError):
            vision.endpoint("http://example.org/v1")

    @patch("desktop.accessible",return_value=True)
    @patch("desktop.mss.MSS")
    @patch("vision.httpx.Client")
    def test_modes(self,http,mss,_):
        cap=mss.return_value.__enter__.return_value
        cap.monitors=[{},dict(left=0,top=0,width=1800,height=40)]
        raw=cap.grab.return_value
        raw.size=(1800,40)
        raw.bgra=b"\x15\x31\x87\xff"*72000
        s=server.Service()
        s.desktop.permit("screen",True)
        call=lambda:s.invoke("get_desktop_screenshot","screen")
        for q,mime,w in [(82,"image/jpeg",1600),(95,"image/jpeg",1800),(100,"image/png",1800)]:
            s.desktop.quality=q
            result=call()
            self.assertFalse(result.isError)
            pic=result.content[0]
            self.assertEqual(pic.mimeType,mime)
            self.assertEqual(Image.open(BytesIO(base64.b64decode(pic.data))).width,w)
        http.assert_not_called()
        s.vision=("https://example.org/v1","fake-secret","vision-test")
        post=http.return_value.__enter__.return_value.post
        r=post.return_value
        r.is_success=True
        r.json.return_value={"choices":[{"message":{"content":"测试描述"}}]}
        result=call()
        self.assertIn("测试描述",result.content[0].text)
        self.assertTrue(all(c.type=="text" for c in result.content))
        self.assertEqual(post.call_args.args[0],"https://example.org/v1/chat/completions")
        self.assertIn("data:image/png;base64,",str(post.call_args.kwargs["json"]))
        r.is_success=False
        r.status_code=404
        failed=call()
        self.assertTrue(failed.isError)
        self.assertTrue(all(c.type=="text" for c in failed.content))
        self.assertNotIn("fake-secret",str(s.records))
        self.assertNotIn("测试描述",str(s.records))
