import unittest
from unittest.mock import patch, Mock
from desktop import Desktop, Denied, displays
from server import Service, reserve


class Checks(unittest.TestCase):
    def test_default_deny(self):
        with patch("desktop.grab") as grab, patch("desktop.active_window") as window:
            dc = Desktop()
            for mode in ("screen","window"):
                with self.assertRaises(Denied):
                    dc.read(mode)
            grab.assert_not_called()
            window.assert_not_called()

    def test_status_does_not_capture(self):
        with patch("desktop.grab") as grab:
            Desktop().status()
            grab.assert_not_called()

    def test_locked(self):
        dc=Desktop()
        with patch("desktop.accessible",return_value=False),patch("desktop.grab") as grab:
            for mode in ("screen","window"):
                dc.permit(mode,True)
                with self.assertRaisesRegex(Denied,"锁屏"):
                    dc.read(mode)
            grab.assert_not_called()

    def test_lock_during_capture(self):
        dc=Desktop()
        dc.permit("screen",True)
        with patch("desktop.accessible",side_effect=[True,False]),patch("desktop.grab",return_value=({},b"discard")):
            with self.assertRaises(Denied):
                dc.read("screen")
        self.assertIsNone(dc.last)

    def test_pause_while_capturing(self):
        dc=Desktop()
        dc.permit("screen",True)
        def revoke(*_):
            dc.permit("screen",False)
            dc.permit("screen",True)
            return {},b"discard"
        with patch("desktop.accessible",return_value=True),patch("desktop.grab",side_effect=revoke):
            with self.assertRaises(Denied):
                dc.read("screen")
        self.assertIsNone(dc.last)

    def test_no_replay(self):
        s=Service()
        s.desktop.permit("screen",True)
        with patch("desktop.accessible",return_value=True),patch("desktop.grab",side_effect=[
                  ({"captured_at":"now"},b"test"), RuntimeError("secret")]):
            self.assertFalse(s.invoke("get_desktop_screenshot","screen").isError)
            bad=s.invoke("get_desktop_screenshot","screen")
            self.assertTrue(bad.isError)
            self.assertNotIn("secret",str(bad))
            self.assertNotIn("secret",str(s.records))
            self.assertEqual(bad.content[0].type,"text")

    def test_order(self):
        a={"left":-1920,"top":0,"is_primary":False}
        b={"left":0,"top":0,"is_primary":True}
        self.assertEqual(displays(Mock(monitors=[{},a,b])),[b,a])

    def test_network(self):
        for host in ("0.0.0.0","8.8.8.8","198.18.0.1"):
            with self.assertRaises(ValueError):
                reserve(host,18766)

    def test_log(self):
        s=Service()
        with patch.object(s.desktop,"read",return_value={"title":"sensitive"}):
            s.invoke("get_active_window","window")
            self.assertNotIn("sensitive",str(s.records))
            self.assertEqual(len(s.records[0]),3)

if __name__=="__main__":
    unittest.main()
