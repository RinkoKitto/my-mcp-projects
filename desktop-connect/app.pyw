import ctypes, os, sys, secrets, tkinter as tk
from tkinter import ttk, messagebox, filedialog, simpledialog
from pathlib import Path
from io import BytesIO
from queue import SimpleQueue
from threading import Thread
import pystray
import win32event, win32api
from PIL import Image, ImageTk
import settings
from apps import studio_dir, validate_custom_app, running_visible_apps
from server import Service, networks, LOCAL
from desktop import VERSION, Desktop, monitor_count, Denied
from vision import endpoint, VisionError

ICON=Path(__file__).with_name("dc.ico")
BG="#f0f4f6"
INK="#142f38"
SUB="#526c76"
GREEN="#087761"
NAV="#11363f"
QUAL={"原分辨率 · 高清 JPEG":95,"原分辨率 · 无损 PNG":100,"省流 · 1600 px JPEG":82}
smoke="--self-test" in sys.argv
root=tk.Tk()
root.withdraw()
root.title("DesktopConnect")
root.iconbitmap(str(ICON))
if not smoke:
    mutex=win32event.CreateMutex(None,False,"Local\\DesktopConnectMainV1")
    if win32api.GetLastError()==183:
        messagebox.showinfo("DesktopConnect","应用已运行，请双击系统托盘中的绿色屏幕图标。")
        sys.exit()
try:
    cfg=settings.load() if not smoke else dict(token=secrets.token_urlsafe(32),host=LOCAL,monitor=1,quality=95,
        notify=False,auto=False,auto_grant=False,vision=False,url="",key="",model="",custom_apps=[])
    cfg.setdefault("custom_apps",[])
    cfg.setdefault("auto_grant",False)
except Exception:
    messagebox.showerror("DesktopConnect","无法解密当前账户的设置，未启动服务。")
    sys.exit(1)
svc=None
queue=SimpleQueue()
tray=None
events=[]
seen=None
root.configure(bg=BG)
root.resizable(False,False)
root.option_add("*Font",("Microsoft YaHei UI",10))
style=ttk.Style()
style.theme_use("clam")
style.configure("TCombobox",padding=6,fieldbackground="#f1f6f7",bordercolor="#dce6eb",arrowsize=13)
style.map("TCombobox", fieldbackground=[("readonly","#f1f6f7")],foreground=[("readonly",INK)])
def label(parent,txt,size=10,color=INK,bold=False,**kw):
    args={"text":txt} if isinstance(txt,str) else {"textvariable":txt}
    obj=tk.Label(parent,**args,font=("Microsoft YaHei UI",size,"bold" if bold else "normal"),
                 bg=parent.cget("bg"),fg=color,anchor="w",**kw)
    obj.pack(anchor="w",pady=2)
    return obj
def row(parent):
    obj=tk.Frame(parent,bg=parent.cget("bg"))
    obj.pack(fill="x",pady=4)
    return obj
def button(parent,title,command,accent=False):
    b=tk.Button(parent,text=title,bg=GREEN if accent else "#e4f0ee",fg="white" if accent else GREEN,
                activebackground="#b8e6dc",activeforeground=INK,relief="flat",bd=0,command=command,
                cursor="hand2",padx=12,pady=6,font=("Microsoft YaHei UI",10,"bold"))
    b.pack(side="left",padx=(0,7))
    return b
def toggle(parent,title,var,cmd):
    b=tk.Checkbutton(parent,text=title,variable=var,command=cmd,fg=INK,selectcolor="#daf5ee",
                     activebackground="white",bg="white",anchor="w",cursor="hand2",pady=3)
    b.pack(anchor="w")
    return b
def card(page):
    b=tk.Frame(page,bg="white",padx=18,pady=10)
    b.pack(fill="x",pady=(0,10))
    return b

side=tk.Frame(root,bg=NAV,padx=14,pady=20)
side.pack(side="left",fill="y")
logo=ImageTk.PhotoImage(Image.open(ICON).resize((46,46)))
tk.Label(side,image=logo,bg=NAV).pack(anchor="w")
label(side,"DesktopConnect",13,"white",True)
label(side,"WINDOWS   /   "+VERSION,8,"#a4c5c7")
tk.Frame(side,bg=NAV,height=20).pack()
main=tk.Frame(root,bg=BG,padx=22,pady=16)
main.pack(side="left",fill="both",expand=True)
pages=[]
nav=[]
def show(i):
    for j,p in enumerate(pages):
        nav[j].configure(bg="#205762" if i==j else NAV,fg="#7df4d2" if i==j else "#dae9ed")
        if j==i: p.tkraise()
for i,title in enumerate(["连接与授权","画面与识图","启动与托盘","调用记录","Edge 浏览器","记事本与创作","自主浏览","鼠标与软件"]):
    p=tk.Frame(main,bg=BG)
    p.grid(row=0,column=0,sticky="nsew")
    pages.append(p)
    label(p,title,17,INK,True)
    tk.Frame(p,bg=BG,height=9).pack()
    b=tk.Button(side,text=title,command=lambda i=i:show(i),anchor="w",relief="flat",bd=0,
        font=("Microsoft YaHei UI",11,"bold"),pady=10,padx=12,cursor="hand2",
        activebackground="#205762",activeforeground="white")
    b.pack(fill="x",pady=2)
    nav.append(b)
msg=tk.StringVar(value="仅在可信局域网使用，HTTP 传输未加密。")
tk.Label(main,textvariable=msg,bg=BG,fg=SUB,anchor="w",justify="left",wraplength=500).grid(row=1,column=0,sticky="ew")
state=tk.StringVar(value="●  服务已停止")
tk.Label(side,textvariable=state,fg="#8be5ce",bg=NAV).pack(side="bottom",anchor="w")
def persist():
    if not smoke: settings.save(cfg)
def copy(text):
    root.clipboard_clear()
    root.clipboard_append(text)
    msg.set("已复制。令牌请只填入糯叽的 Bearer Token 栏。")
def rotate():
    if messagebox.askyesno("重置令牌","当前令牌会失效，需要在糯叽重新填写。继续？"):
        if svc: pause()
        cfg["token"]=secrets.token_urlsafe(32)
        persist()
        if svc: svc.token=cfg["token"]
        msg.set("已更换令牌，请更新糯叽配置。")

host=tk.StringVar(value=cfg["host"])
address=tk.StringVar()
hint=tk.StringVar()
def update_hint():
    if host.get()==LOCAL:
        hint.set("仅本机可用。手机请点「手机连接」，使用电脑的局域网地址。")
    elif svc and svc.host==host.get():
        hint.set("局域网已监听。请将上方完整地址复制到同一网络的手机。")
    else:
        hint.set("已选择局域网地址，启动服务后手机才能连接。")
def switch_host(target, phone=False):
    old=svc.host if svc else host.get()
    host.set(old)
    if target not in networks():
        msg.set("网卡地址已变化，请点「手机连接」重新获取。")
        return
    if svc and target==old:
        update_hint()
        msg.set("已在该地址运行，请复制地址到糯叽。")
        return
    if not svc and not phone:
        host.set(target)
        return
    question=("仅此电脑可访问。" if target==LOCAL else "同一局域网内持有令牌的设备可访问，请仅在可信网络使用。")
    if not messagebox.askyesno("切换服务地址",f"使用 {target}:18766 启动服务？\n{question}\n截图和窗口读取将关闭，令牌保持不变。",parent=root):
        return
    if svc: stop()
    host.set(target)
    start()
def phone_connect():
    ips=[v for v in networks() if v!=LOCAL]
    if not ips:
        msg.set("没有可用的局域网地址，请检查电脑网络后重试。")
        return
    if len(ips)==1:
        switch_host(ips[0],True)
        return
    box=tk.Toplevel(root)
    box.title("选择手机所在网络")
    box.transient(root)
    box.configure(bg=BG,padx=20,pady=18)
    label(box,"请选择与手机在同一网络的电脑地址")
    def select(ip):
        box.destroy()
        switch_host(ip,True)
    for ip in ips:
        button(row(box),ip,lambda ip=ip:select(ip))
    box.grab_set()
def update_url(*_):
    address.set(f"http://{host.get()}:18766/mcp")
    update_hint()
host.trace_add("write",update_url)
update_url()
a=card(pages[0])
label(a,"MCP 服务",11,INK,True)
r=row(a)
picker=ttk.Combobox(r,values=list(networks()),textvariable=host,state="readonly",width=18,
                    postcommand=lambda:picker.configure(values=list(networks())))
picker.pack(side="left",padx=(0,10))
start_btn=button(r,"启动服务",lambda:stop() if svc else start(),True)
button(r,"手机连接",phone_connect,True)
picker.bind("<<ComboboxSelected>>",lambda e:switch_host(host.get()))
label(a,address,11)
r=row(a)
button(r,"复制地址",lambda:copy(address.get()))
button(r,"复制令牌",lambda:copy(cfg["token"]))
button(r,"重置令牌",rotate)
label(a,hint,9,SUB)
b=card(pages[0])
label(b,"本次运行授权",11,INK,True)
flags={k:tk.BooleanVar() for k in ("screen","window")}
def grant(k):
    if svc: svc.desktop.permit(k,flags[k].get())
    msg.set("权限已更新。已发送的内容无法撤回。")
checks=[toggle(b,name,flags[k],lambda k=k:grant(k)) for k,name in
        [("screen","允许按需截图"),("window","允许读取前台软件和窗口标题")]]
mode=tk.StringVar()
label(b,mode,9,GREEN)
label(b,"所有持有令牌的客户端共享授权。停止服务后自动关闭。",9,SUB)
button(row(b),"暂停全部授权",lambda:pause())
def pause():
    for k in flags:
        flags[k].set(False)
        if svc: svc.desktop.permit(k,False)
    edge_enabled.set(False)
    if svc: svc.edge.permit(False)
    studio_enabled.set(False)
    if svc: svc.studio.cancel_all()
    browser_enabled.set(False)
    if svc: svc.browser.cancel_all()
    mouse_enabled.set(False)
    if svc: svc.mouse.cancel_all()
    custom_apps_enabled.set(False)
    if svc: svc.custom_apps.cancel_all()
    msg.set("截图、窗口读取、Edge、创作、自主浏览、鼠标与软件权限已全部暂停。")
def apply_capture():
    cfg["monitor"]=int(display.get().split()[0])
    cfg["quality"]=QUAL[quality.get()]
    if svc:
        svc.desktop.monitor=cfg["monitor"]
        svc.desktop.quality=cfg["quality"]
    persist()
def preview():
    try:
        d=Desktop()
        d.permit("screen",True)
        d.quality=cfg["quality"]
        meta,data=d.read("screen",cfg["monitor"])
        pic=Image.open(BytesIO(data))
        w=tk.Toplevel(root)
        w.title("本机预览 · 不外发 · "+" × ".join(map(str,pic.size)))
        w.geometry(f"{min(960,root.winfo_screenwidth()-120)}x{min(620,root.winfo_screenheight()-130)}")
        canvas=tk.Canvas(w,bg=INK,highlightthickness=0,cursor="fleur")
        canvas.pack(fill="both",expand=True)
        def draw(actual=False):
            im=pic.copy()
            if not actual: im.thumbnail((canvas.winfo_width(),canvas.winfo_height()))
            canvas.delete("all")
            canvas.photo=ImageTk.PhotoImage(im)
            canvas.create_image(0,0,anchor="nw",image=canvas.photo)
            canvas.configure(scrollregion=canvas.bbox("all"))
        canvas.bind("<Configure>",lambda e:draw())
        canvas.bind("<Button-1>",lambda e:canvas.scan_mark(e.x,e.y))
        canvas.bind("<B1-Motion>",lambda e:canvas.scan_dragto(e.x,e.y,gain=1))
        bar=tk.Frame(w,bg="white")
        bar.pack(side="bottom",fill="x",before=canvas)
        button(bar,"原尺寸 · 拖动查看",lambda:draw(True))
        button(bar,"适应窗口",draw)
        w.bind("<Escape>",lambda e:w.destroy())
    except Exception:
        msg.set("预览失败，请检查显示器、锁屏或系统权限。")
a=card(pages[1])
label(a,"截图范围与清晰度",11,INK,True)
r=row(a)
monitors=[str(n)+("  主屏" if n==1 else "  显示器") for n in range(1,max(1,monitor_count())+1)]
display=ttk.Combobox(r,state="readonly",values=monitors,width=13)
display.current(min(cfg["monitor"],len(monitors))-1)
cfg["monitor"]=display.current()+1
quality=ttk.Combobox(r,state="readonly",values=list(QUAL),width=25)
quality.current(list(QUAL.values()).index(cfg["quality"]))
for item in (display,quality):
    item.pack(side="left",padx=(0,8))
    item.bind("<<ComboboxSelected>>",lambda e:apply_capture())
button(row(a),"本机测试截图 · 不外发",preview)
label(a,"看小字时可让 Simon 单独截取左侧、中间、右侧或四角。",9,SUB)
b=card(pages[1])
label(b,"独立视觉 API",11,INK,True)
vision=tk.BooleanVar(value=cfg["vision"])
toggle(b,"启用后由 DC 发送截图给下方模型，糯叽仅收到文字",vision,lambda:None)
fields={}
for k,title in [("url","接口地址"),("model","模型名称"),("key","API Key")]:
    r=row(b)
    tk.Label(r,text=title,width=10,bg="white",fg=SUB,anchor="w").pack(side="left")
    e=ttk.Entry(r,width=40,show="*" if k=="key" else "")
    e.insert(0,cfg[k])
    e.pack(side="left",ipady=4,fill="x",expand=True)
    fields[k]=e
label(b,"兼容 Chat Completions，可填 /v1。截图可能含隐私，调用可能收费。",9,SUB)
def vision_config():
    return (cfg["url"],cfg["key"],cfg["model"]) if cfg["vision"] else None
def refresh_mode():
    mode.set("截图 → 独立视觉 API → 糯叽接收文字" if cfg["vision"] else "截图 → 糯叽直接接收图片")
def apply_vision():
    vals={k:v.get().strip() for k,v in fields.items()}
    if vision.get():
        try:
            if not all(vals.values()): raise VisionError("请填写地址、模型和 API Key。")
            endpoint(vals["url"])
        except (ValueError,VisionError) as exc:
            msg.set(str(exc))
            return
        if not messagebox.askyesno("允许外发截图","启用后每次授权截图会发往你填写的视觉服务，可能产生费用。确认保存？"):return
    cfg.update(vals,vision=vision.get())
    persist()
    if svc: svc.vision=vision_config()
    refresh_mode()
    msg.set("识图配置已保存。"+mode.get())
def test_vision():
    from card_test import probe
    vals=tuple(fields[k].get().strip() for k in ("url","key","model"))
    try:
        if not all(vals): raise VisionError("请先填写视觉配置。")
        endpoint(vals[0])
    except (ValueError,VisionError) as exc:
        msg.set(str(exc))
        return
    if not messagebox.askyesno("测试识图","仅向当前填写的接口发送一张生成的数字卡，不发送桌面内容。一次请求可能计费。继续？"):
        return
    test_btn.configure(state="disabled")
    msg.set("正在测试，请稍候…")
    def run():
        try: value=probe(vals)
        except Exception: value="数字卡测试失败，请检查网络和配置。"
        queue.put(("probe",value))
    Thread(target=run,daemon=True).start()
vr=row(b)
button(vr,"保存识图设置",apply_vision,True)
test_btn=button(vr,"测试识图 · 数字卡",test_vision)
refresh_mode()

a=card(pages[2])
label(a,"Windows",11,INK,True)
boot=tk.BooleanVar(value=False if smoke else settings.startup())
def autostart():
    try: settings.startup(boot.get())
    except OSError:
        boot.set(not boot.get())
        msg.set("Windows 未允许写入本账户的启动项。")
toggle(a,"登录 Windows 后启动到托盘",boot,autostart)
def flag(k,title):
    v=tk.BooleanVar(value=cfg[k])
    def save_flag():
        cfg[k]=v.get()
        persist()
    toggle(a,title,v,save_flag)
flag("auto","打开应用时启动上次使用的 MCP 服务")
flag("auto_grant","启动服务时自动开启全部本地权限（截图/窗口/Edge/创作/自主浏览/鼠标/软件）")
flag("notify","收到远程截图请求后显示托盘通知")
label(a,"自动开权仅在本机手动勾选后生效；离开电脑前建议点托盘「暂停全部授权」。",9,SUB)
b=card(pages[2])
label(b,"后台运行",11,INK,True)
label(b,"最小化或关闭窗口会留在托盘。双击托盘图标可以重新打开。",9,SUB)
label(b,"使用托盘右键菜单可暂停读取、停止服务或彻底退出。",9,SUB)
button(row(b),"退出 DesktopConnect",lambda:quit_app())
a=card(pages[3])
label(a,"最近 40 次 MCP 请求",11,INK,True)
label(a,"仅记录时间、工具和结果。退出应用后清空。",9,SUB)
log=tk.Listbox(a,width=55,height=14,font=("Consolas",10),fg=INK,bg="#f6fafb",bd=0,highlightthickness=0)
log.pack(fill="both",pady=8)
edge_enabled=tk.BooleanVar()
def grant_edge():
    if svc: svc.edge.permit(edge_enabled.get())
    msg.set("每次都需要在电脑上确认。" if edge_enabled.get() else "已关闭 Edge 授权。")
a=card(pages[4])
label(a,"Microsoft Edge",12,INK,True)
checks.append(toggle(a,"本次允许请求打开网页和搜索",edge_enabled,grant_edge))
label(a,"请先启动 MCP 服务。每次请求在电脑确认后才执行，25 秒后过期。",9,SUB)
b=card(pages[4])
label(b,"可以对 Simon 说",11,INK,True)
label(b,"用 Edge 搜索今天的电影排片")
label(b,"帮我打开 https://www.bilibili.com")
label(b,"网页由 Edge 打开，搜索词会发送到必应。不会自动点击、填表或登录。",9,SUB)
label(b,"此功能不会读取浏览历史或网页正文。查看画面需要另开截图权限。",9,SUB)
def ask_edge(owner,req):
    if owner is not svc or req.done.is_set():return
    box=tk.Toplevel(root)
    box.title("DesktopConnect · 电脑端确认")
    box.configure(bg="white",padx=22,pady=18)
    box.attributes("-topmost",True)
    label(box,"允许这次 Edge 操作？",14,INK,True)
    label(box,"必应搜索词" if req.kind=="search" else "即将访问的网址",10,GREEN,True)
    label(box,req.value,11,INK,wraplength=480,justify="left")
    label(box,"请核对上方内容。仅同意本人要求的操作，25 秒后自动拒绝。",9,SUB)
    def decide(answer):
        owner.edge.resolve(req,answer)
        box.destroy()
    bar=row(box)
    button(bar,"拒绝",lambda:decide(False))
    button(bar,"仅允许这一次",lambda:decide(True),True)
    box.protocol("WM_DELETE_WINDOW",lambda:decide(False))
    box.bind("<Escape>",lambda e:decide(False))
    def check_pending():
        if req.done.is_set(): box.destroy()
        else: box.after(250,check_pending)
    check_pending()

studio_enabled=tk.BooleanVar()
def grant_studio():
    if svc: svc.studio.permit(studio_enabled.get())
    msg.set("记事本与创作已开启：文件仅限保存在桌面 Simon-Files 目录。" if studio_enabled.get() else "已关闭记事本与创作授权。")
def open_studio_folder():
    try: os.startfile(str(studio_dir()))
    except Exception: msg.set("无法打开桌面 Simon-Files 文件夹。")
a=card(pages[5])
label(a,"桌面创作与记事本",12,INK,True)
checks.append(toggle(a,"本次允许 Simon 在桌面 Simon-Files 写笔记/网页，并用记事本或 Edge 展示",studio_enabled,grant_studio))
label(a,"文件严格限制在「桌面\\Simon-Files」目录内，不会覆盖你桌面上其他文件。",9,SUB)
label(a,"仅允许 .txt / .md / .html / .css / .js / .json / .svg（单文件 ≤ 200 KB），禁止生成可执行程序或系统脚本。",9,GREEN)
button(row(a),"打开桌面 Simon-Files 文件夹",open_studio_folder)
b=card(pages[5])
label(b,"可以对 Simon 说",11,INK,True)
label(b,"帮我在桌面写一个可爱的小网页并用浏览器打开给我看")
label(b,"用记事本帮我写一段今天的随手记并打开")
label(b,"看看你之前在桌面 Simon-Files 里写了哪些文件")

browser_enabled=tk.BooleanVar()
def grant_browser():
    if svc: svc.browser.permit(browser_enabled.get())
    msg.set("自主浏览已开启：独立隔离窗口运行，付款/资金/密码操作自动拦截。" if browser_enabled.get() else "已关闭自主浏览授权。")
def close_browser_now():
    if svc:
        try: svc.browser.backend.close()
        except Exception: pass
    msg.set("已关闭独立浏览器窗口。")
a=card(pages[6])
label(a,"独立隔离浏览器（连续浏览）",12,INK,True)
checks.append(toggle(a,"本次允许 Simon 使用独立浏览器连续搜索、点击与翻页（免逐次弹窗）",browser_enabled,grant_browser))
label(a,"使用独立隔离配置启动可见 Edge 窗口，不共享你日常浏览器的登录态、Cookie 和保存密码。",9,SUB)
label(a,"内置网络层支付拦截与按钮过滤，但请勿在独立浏览器中登录支付/银行账号；请保持在场监督。",9,GREEN)
button(row(a),"关闭当前独立浏览器",close_browser_now)
b=card(pages[6])
label(b,"为什么适合糯叽机（单轮 3 次工具上限）",11,INK,True)
label(b,"• 每次搜索/打开/操作都会直接返回页面正文和可点击元素编号，无需反复截图。",9,SUB)
label(b,"• browser_act 支持 1 次工具调用连续执行最多 5 个点击/输入/滚动动作。",9,SUB)
label(b,"• 随时可在托盘或首页点「暂停全部授权」立即中止，停止服务会自动关闭浏览器。",9,SUB)

mouse_enabled=tk.BooleanVar()
custom_apps_enabled=tk.BooleanVar()
def grant_mouse():
    if svc: svc.mouse.permit(mouse_enabled.get())
    msg.set("鼠标控制已开启：平滑可见移动，按空格键或 Esc 可随时叫停并通知 Simon。" if mouse_enabled.get() else "已关闭鼠标控制授权。")
def grant_custom_apps():
    if svc: svc.custom_apps.permit(custom_apps_enabled.get())
    msg.set("常用软件授权已开启：Simon 仅可操作下方你添加的软件。" if custom_apps_enabled.get() else "已关闭常用软件授权。")
a=card(pages[7])
label(a,"受控鼠标操作",12,INK,True)
checks.append(toggle(a,"本次允许 Simon 平滑移动、点击与滚动鼠标（按空格键或 Esc 急停）",mouse_enabled,grant_mouse))
label(a,"使用 0~1000 坐标并支持截图叠加坐标网格。按空格/Esc 叫停时会返回通知让 Simon 知道是你停的；自动避开支付/银行、微信/QQ、终端与系统设置窗口。",9,GREEN)
b=card(pages[7])
label(b,"自定义常用软件（如画画软件、游戏）",12,INK,True)
checks.append(toggle(b,"本次允许 Simon 打开或优雅关闭下方列表中的软件",custom_apps_enabled,grant_custom_apps))
app_list=tk.Listbox(b,width=55,height=5,font=("Microsoft YaHei UI",9),fg=INK,bg="#f6fafb",bd=0,highlightthickness=0)
app_list.pack(fill="x",pady=6)
def refresh_custom_apps():
    app_list.delete(0,"end")
    for item in cfg["custom_apps"]:
        flags_txt=("可打开" if item.get("allow_open",True) else "")+(" / " if item.get("allow_open",True) and item.get("allow_close",True) else "")+("可优雅关闭" if item.get("allow_close",True) else "")
        app_list.insert("end",f"{item['alias']}   [{flags_txt}]   ({Path(item['path']).name})")
    if svc: svc.custom_apps.configure(cfg["custom_apps"])
def save_custom_app(alias,path):
    try:
        clean_alias,clean_path=validate_custom_app(alias,path)
    except Denied as exc:
        msg.set(str(exc))
        return
    cfg["custom_apps"]=[x for x in cfg["custom_apps"] if x["alias"].lower()!=clean_alias.lower()]
    cfg["custom_apps"].append({"alias":clean_alias,"path":clean_path,"allow_open":True,"allow_close":True})
    persist()
    refresh_custom_apps()
    msg.set(f"已添加常用软件：{clean_alias}")
def add_custom_exe():
    path=filedialog.askopenfilename(parent=root,title="选择要允许的软件 (.exe)",filetypes=[("Windows 程序","*.exe")])
    if not path: return
    alias=simpledialog.askstring("设置软件别名","给 Simon 叫它的名字（例如：画画软件、CSP、原神）：",initialvalue=Path(path).stem,parent=root)
    if not alias: return
    save_custom_app(alias,path)
def add_running_app():
    items=running_visible_apps()
    if not items:
        msg.set("当前没有可添加的运行中软件窗口。")
        return
    box=tk.Toplevel(root)
    box.title("从正在运行的窗口添加")
    box.transient(root)
    box.configure(bg=BG,padx=18,pady=16)
    label(box,"点击一个当前打开的软件，添加到常用列表：",10,INK,True)
    lb=tk.Listbox(box,width=50,height=min(10,len(items)),font=("Microsoft YaHei UI",9))
    for lbl,_ in items: lb.insert("end",lbl)
    lb.pack(fill="both",pady=8)
    def pick():
        sel=lb.curselection()
        if not sel: return
        _,path=items[sel[0]]
        box.destroy()
        alias=simpledialog.askstring("设置软件别名","给 Simon 叫它的名字（例如：画画软件、游戏）：",initialvalue=Path(path).stem,parent=root)
        if alias: save_custom_app(alias,path)
    button(row(box),"添加选中软件",pick,True)
    box.grab_set()
def remove_custom_app():
    sel=app_list.curselection()
    if not sel: return
    removed=cfg["custom_apps"].pop(sel[0])
    persist()
    refresh_custom_apps()
    msg.set(f"已移除：{removed['alias']}")
r=row(b)
button(r,"+ 选程序添加",add_custom_exe,True)
button(r,"+ 从当前窗口添加",add_running_app)
button(r,"删除选中",remove_custom_app)
label(b,"关闭采用优雅关闭信号（有未保存作品会弹出保存提示，不会强杀丢档）。",9,SUB)
refresh_custom_apps()

def start():
    global svc,seen
    if host.get() not in networks():
        msg.set("上次的 IP 已失效，请点「手机连接」选择新地址。")
        show(0)
        restore()
        return
    try:
        s=Service(host.get(),port=28766 if smoke else 18766,token=cfg["token"])
        s.edge.ask=lambda req:queue.put(("edge",s,req))
        s.custom_apps.configure(cfg["custom_apps"])
        s.on_capture=lambda:queue.put("captured")
        s.vision=vision_config()
        s.desktop.quality=cfg["quality"]
        s.desktop.monitor=cfg["monitor"]
        s.start()
    except Exception:
        msg.set("启动失败。请先停止旧版联调服务，检查 IP 和端口 18766。")
        show(0)
        restore()
        return
    svc=s
    seen=None
    cfg["host"]=host.get()
    persist()
    state.set("●  仅本机运行" if svc.host==LOCAL else "●  局域网运行")
    update_hint()
    start_btn.configure(text="停止服务")
    for c in checks:c.configure(state="normal")
    if cfg.get("auto_grant") and not smoke:
        for k in flags:
            flags[k].set(True)
            svc.desktop.permit(k,True)
        edge_enabled.set(True); svc.edge.permit(True)
        studio_enabled.set(True); svc.studio.permit(True)
        browser_enabled.set(True); svc.browser.permit(True)
        mouse_enabled.set(True); svc.mouse.permit(True)
        custom_apps_enabled.set(True); svc.custom_apps.permit(True)
        msg.set("已启动并按你的设置自动开启全部本地权限（可随时在托盘暂停）。")
    else:
        msg.set("已启动，请按需勾选本次授权。")
def stop():
    global svc
    if svc:
        pause()
        svc.stop()
        svc=None
    state.set("●  服务已停止")
    update_hint()
    start_btn.configure(text="启动服务")
    for c in checks:c.configure(state="disabled")
    msg.set("服务已停止，令牌下次仍可使用。")
def restore():
    root.deiconify()
    root.state("normal")
    root.lift()
def quit_app():
    stop()
    if tray: tray.stop()
    root.destroy()
def hide():
    if tray and tray.visible: root.withdraw()
    else: restore()
def tick():
    global seen
    while not queue.empty():
        task=queue.get()
        if isinstance(task,tuple):
            if task[0]=="edge":ask_edge(task[1],task[2])
            elif task[0]=="probe":
                test_btn.configure(state="normal")
                msg.set(task[1])
            continue
        if task=="captured":
            if cfg["notify"] and tray:
                try: tray.notify("已按授权截取一张电脑画面","DesktopConnect")
                except Exception: pass
            continue
        if task=="quit":
            quit_app()
            return
        {"open":restore,"pause":pause,"stop":stop,"error":restore}[task]()
    if svc:
        if not svc.worker.is_alive():
            stop()
            msg.set("监听意外停止，请检查网络后重新启动。")
        else:
            # Keep UI toggles strictly in sync with service ExecutionGates (e.g. after Space/Esc mouse stop)
            if mouse_enabled.get() != svc.mouse.enabled:
                mouse_enabled.set(svc.mouse.enabled)
                if not svc.mouse.enabled:
                    msg.set("已通过急停键关闭本次鼠标授权，如需继续请重新勾选。")
            if browser_enabled.get() != svc.browser.enabled:
                browser_enabled.set(svc.browser.enabled)
            if studio_enabled.get() != svc.studio.enabled:
                studio_enabled.set(svc.studio.enabled)
            if custom_apps_enabled.get() != svc.custom_apps.enabled:
                custom_apps_enabled.set(svc.custom_apps.enabled)
            batch=list(svc.records.copy())
            if batch and batch[-1] != seen:
                fresh=batch[batch.index(seen)+1:] if seen in batch else batch
                seen=batch[-1]
                for t,tool,outcome in fresh:
                    log.insert(0,f"{t[:10]} {t[11:19]}  {tool:<23} {outcome}")
                    if log.size()>40: log.delete(40,"end")
    root.after(650,tick)
def menu(title,cmd,default=False):
    return pystray.MenuItem(title,lambda icon,item:queue.put(cmd),default=default)
def run_tray():
    try: tray.run()
    except Exception: queue.put("error")
show(0)
for c in checks: c.configure(state="disabled")
root.protocol("WM_DELETE_WINDOW",hide)
root.bind("<Unmap>",lambda e:root.after(80,hide) if e.widget==root and root.state()=="iconic" else None)
tray=pystray.Icon("DesktopConnect",Image.open(ICON),"DesktopConnect",pystray.Menu(
    menu("打开 DesktopConnect","open",True),menu("暂停全部授权","pause"),
    menu("停止服务","stop"),pystray.Menu.SEPARATOR,menu("退出","quit")))
Thread(target=run_tray,daemon=True).start()
if smoke:
    def validate():
        try:
            for i in range(8):
                show(i)
                root.update_idletasks()
            assert tray.visible
            start()
            assert svc and svc.host==LOCAL and str(picker.cget("state"))=="readonly"
            from unittest.mock import patch
            with patch.dict(globals(),{"networks":lambda:{LOCAL:None,"192.168.1.2":None}}), patch.object(messagebox,"askyesno",return_value=False):
                phone_connect()
                assert host.get()==LOCAL and svc.host==LOCAL
            s=svc
            import psutil
            mem=psutil.Process().memory_info()
            used=f"working {mem.rss/1048576:.1f} MiB private {mem.private/1048576:.1f} MiB"
            import httpx
            with httpx.Client(trust_env=False) as h:
                r=h.post(s.url,headers={"Authorization":"Bearer "+s.token},json={"jsonrpc":"2.0","id":1,"method":"tools/list"})
                assert len(r.json()["result"]["tools"])==15
                r=h.post(s.url,headers={"Authorization":"Bearer "+s.token},json={"jsonrpc":"2.0","id":2,"method":"tools/call","params":{"name":"get_desktop_screenshot","arguments":{}}})
                assert r.json()["result"]["isError"]
                r=h.post(s.url,headers={"Authorization":"Bearer "+s.token},json={"jsonrpc":"2.0","id":3,"method":"tools/call","params":{"name":"write_desktop_file","arguments":{"filename":"hi.txt","content":"hello"}}})
                assert r.json()["result"]["isError"]
                r=h.post(s.url,headers={"Authorization":"Bearer "+s.token},json={"jsonrpc":"2.0","id":4,"method":"tools/call","params":{"name":"browser_search","arguments":{"query":"test"}}})
                assert r.json()["result"]["isError"]
                r=h.post(s.url,headers={"Authorization":"Bearer "+s.token},json={"jsonrpc":"2.0","id":5,"method":"tools/call","params":{"name":"mouse_act","arguments":{"steps":[{"action":"move","x":500,"y":500}]}}})
                assert r.json()["result"]["isError"]
                r=h.post(s.url,headers={"Authorization":"Bearer "+s.token},json={"jsonrpc":"2.0","id":6,"method":"tools/call","params":{"name":"custom_app","arguments":{"action":"list"}}})
                assert r.json()["result"]["isError"]
            stop()
            Path("smoke.txt").write_text(f"PASS {root.winfo_reqwidth()}x{root.winfo_reqheight()} {used}",encoding="utf8")
        except Exception:
            import traceback
            Path("smoke.txt").write_text(traceback.format_exc(),encoding="utf8")
        quit_app()
    root.after(1200,validate)
else:
    if "--tray" not in sys.argv:restore()
    else:root.after(2500,lambda:None if tray.visible else restore())
    if cfg["auto"]:root.after(300,start)
tick()
root.mainloop()

