"""Live, loopback-only acceptance. Never prints pixels, titles, or secrets."""
import asyncio, base64, json, os, time, sys, subprocess, secrets
from io import BytesIO
import httpx
import psutil
from PIL import Image
from mcp import ClientSession
from mcp.client.streamable_http import streamable_http_client

if "--server" in sys.argv:
    from server import Service, reserve
    s = Service(token=sys.stdin.readline().strip())
    s.start()
    try:
        try:
            reserve(s.host, s.port)
            raise AssertionError("Port not protected")
        except OSError:
            pass
        print(os.getpid(), flush=True)
        for line in sys.stdin:
            if line.strip()=="quit": break
            for key in s.desktop.allowed:
                s.desktop.permit(key, line.strip()=="allow")
            print("ok", flush=True)
    finally:
        s.stop()
    sys.exit(0)


async def check():
    key = secrets.token_urlsafe(32)
    p = subprocess.Popen([sys.executable, __file__, "--server"], stdin=subprocess.PIPE,
                         stdout=subprocess.PIPE, text=True)
    def send(command):
        p.stdin.write(command+"\n")
        p.stdin.flush()
        return p.stdout.readline().strip()
    def mem(tag):
        m = psutil.Process(int(server_pid)).memory_info()
        print(tag, "working MiB", round(m.rss/1048576,1), "private MiB",round(m.private/1048576,1),
              "peak working MiB", round(m.peak_wset/1048576,1))
    try:
        server_pid=send(key)
        assert server_pid.isdigit()
        mem("idle")
        url="http://127.0.0.1:18766"
        async with httpx.AsyncClient(trust_env=False,timeout=10) as h:
            assert (await h.get(url+"/health")).status_code==200
            assert (await h.post(url+"/mcp")).status_code==401
            assert (await h.post(url+"/mcp",headers={"Authorization":"Bearer wrong"})).status_code==401
            h.headers["Authorization"]="Bearer "+key
            for header in ({"Host":"bad.invalid"},{"Origin":"https://bad.invalid"},{"X-Forwarded-For":"1.2.3.4"}):
                assert (await h.post(url+"/mcp",headers=header)).status_code==403
            print("PASS health/auth/host/origin/proxy/port")
            async with streamable_http_client(url+"/mcp",http_client=h) as (r,w,_):
                async with ClientSession(r,w) as c:
                    await c.initialize()
                    screen, status, window="get_desktop_screenshot","get_desktop_status","get_active_window"
                    tools = {t.name for t in (await c.list_tools()).tools}
                    assert {screen, status, window, "search_edge", "open_edge_page", "mouse_act", "custom_app", "browser_search", "write_desktop_file"}.issubset(tools)
                    assert len(tools) == 15
                    async def stat(): return json.loads((await c.call_tool(status)).content[0].text)
                    assert (await stat())["last_successful_screenshot"] is None
                    for name in (screen,window): assert (await c.call_tool(name)).isError
                    assert send("allow")=="ok"
                    assert (await c.call_tool(screen,{"monitor":9999})).isError
                    result=await c.call_tool(window)
                    assert not result.isError, "Window unavailable"
                    assert set(json.loads(result.content[0].text))=={"software","process","title","captured_at"}
                    print("PASS tools/list, status, window, invalid monitor, default deny")
                    last=None
                    for args in ({},{"monitor":1},{"region":"center"},{"region":"bottom_right"}):
                        answer=await c.call_tool(screen,args)
                        assert not answer.isError,"Capture failed"
                        pic,meta=answer.content
                        assert pic.type=="image" and pic.mimeType=="image/jpeg"
                        binary=base64.b64decode(pic.data,validate=True)
                        image=Image.open(BytesIO(binary))
                        image.load()
                        info=json.loads(meta.text)
                        assert list(image.size)==info["resolution"] 
                        if not args.get("region"): assert list(image.size)==info["original_resolution"]
                        assert info["captured_at"]!=last
                        last=info["captured_at"]
                        print("PASS jpeg",len(binary),info["original_resolution"],image.size)
                    assert send("deny")=="ok"
                    for name in (screen,window): assert (await c.call_tool(name)).isError
                    await asyncio.sleep(2)
                    assert (await stat())["last_successful_screenshot"]==last
                    mem("after")
                    print("PASS revoke, no stale response, idle timestamp")
    finally:
        if p.poll() is None:
            p.stdin.write("quit\n")
            p.stdin.flush()
            p.wait(timeout=10)

asyncio.run(check())

