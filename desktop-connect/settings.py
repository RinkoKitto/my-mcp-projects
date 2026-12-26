import json, os, sys, secrets, winreg, subprocess
from pathlib import Path
import win32crypt

PATH = Path(os.environ["LOCALAPPDATA"])/"DesktopConnect"/"settings.bin"
RUN = r"Software\Microsoft\Windows\CurrentVersion\Run"

def save(cfg, path=PATH):
    path.parent.mkdir(exist_ok=True,parents=True)
    blob=win32crypt.CryptProtectData(json.dumps(cfg).encode(),"DesktopConnect",None,None,None,1)
    tmp=path.with_suffix(".new")
    tmp.write_bytes(blob)
    tmp.replace(path)

def load(path=PATH):
    if path.exists():
        return json.loads(win32crypt.CryptUnprotectData(path.read_bytes(),None,None,None,1)[1])
    cfg=dict(token=secrets.token_urlsafe(32),host="127.0.0.1",monitor=1,quality=95,
             notify=True,auto=False,vision=False,url="",key="",model="")
    save(cfg,path)
    return cfg

def startup(enabled=None):
    with winreg.CreateKeyEx(winreg.HKEY_CURRENT_USER,RUN,0,winreg.KEY_READ|winreg.KEY_WRITE) as key:
        if enabled is None:
            try: return bool(winreg.QueryValueEx(key,"DesktopConnect")[0])
            except FileNotFoundError: return False
        if enabled:
            exe = Path(sys.executable)
            if not getattr(sys, "frozen", False):
                pyw = exe.with_name("pythonw.exe")
                args = [str(pyw if pyw.is_file() else exe), str(Path(__file__).with_name("app.pyw"))]
            else:
                args = [str(exe)]
            winreg.SetValueEx(key,"DesktopConnect",0,winreg.REG_SZ,subprocess.list2cmdline(args+["--tray"]))
        else:
            try: winreg.DeleteValue(key,"DesktopConnect")
            except FileNotFoundError: pass
