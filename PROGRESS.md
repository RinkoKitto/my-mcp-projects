# 开发进度记录（Progress Log）

## 当前状态总览

- **[Home Assistant · HA](home-assistant/)** — Core 2026.12.2（历史），美的主灯与易微联小夜灯曾实测成功，远程调用仍在排查。

- **[NJJ Health · Eyes on](njj-health/)** — H618 服务 1.2.2、HTTPS 网关 0.2.1 已部署，Eyes on 0.5.4 已交付。GT 3 上传和角色查询曾实测成功，[睡眠分期与锁屏提醒](njj-health/WATCH-MCP.md)待验收。
- **DesktopConnect (DC)**：原型 `1.5.0-proto`（已完成 P1/P2 安全审计与架构加固；共 15 个工具、8 个界面页，40 项自动测试与 GUI 自检全部通过）
- **LoverConnect (LC)**：基线 `1.3.3-timeline`（versionCode 16，43 项单测通过，冻结维护）

---

## 里程碑记录

### 2026-12-25 · 固定本机局域网 IPv4（解决每日重启断连）
- 排查发现电脑有线网卡此前为 DHCP 自动分配，每日重启后局域网 IP 变化导致 DesktopConnect 仍绑定失效旧址、手机端报 `Failed to connect`。
- 已在 Windows 有线网卡（以太网）完成**手动静态 IPv4** 配置并实测 `/health` 返回 `{"ok":true}`，为 DesktopConnect 及后续所有本机局域网 MCP 服务提供固定局域网入口；同步补充进 [desktop-connect/README.md](desktop-connect/README.md) 排障说明（文档已脱敏，不含真实 MAC/私有凭证）。

### 2026-12-24 · HA Core 2026.12.2 归档智能家居接入历史

- 新增[设备台账和排障记录](home-assistant/README.md)，整理美的云端控制、易微联 MQTT 同步与 Link 远程故障。
- 验证范围为历史资料和文档检查，未改动服务或执行设备操作。NJJ 当前连通性待核实。

### 2026-12-24 · NJJ Health 1.2.2 归档 GT 3 到角色查询的接入过程
- 补充[手表接入总结](njj-health/WATCH-MCP.md)，记录局域网端口冲突、HTTPS 授权、换址修复、睡眠分期和分阶段验收计划。版本沿用既有部署。
- 验证状态：历史联调已观察到手机上传和角色读取成功。本次核对聊天、源码、构建结果与文档链接，未访问个人记录。分期修改尚无真机结论，后台提醒仅有模拟结果。

### 2026-12-24 · DC 1.5.0-proto 安全审计全面加固（修复全部 P1 / P2 与架构问题）
- **统一执行与授权生命周期**：新增 `guard.py`（`ExecutionGate`），由 `MouseAgent`、`BrowserAgent`、`DesktopStudio`、`CustomApps` 共享同一套线程安全状态机，并在 `app.pyw` 周期同步 UI 勾选状态。
- **P1 安全边界修复**：
  1. 鼠标/打字自动拦截 DesktopConnect 自身进程（`os.getpid()`）及自身窗口标题，防止 AI 操作自身授权界面。
  2. 空格/Esc 急停改为**持久锁权**（自动关闭本次鼠标授权并同步取消 UI 勾选，松键后也无法继续操作，须本人重新勾选）；每次点击/输入前二次校验权限代数与目标窗口句柄未切换。
  3. 未知/无法识别进程或句柄的窗口（如管理员/受保护窗口）改为**默认拒绝（fail-closed）**。
  4. 独立浏览器新增 Playwright 网络层 `context.route` 预拦截（跳转/重定向前即阻断支付/银行请求），并在点击/输入/回车前实时检查 DOM 元素与 `<form action>`。
- **P2 与架构修复**：
  5. 自定义软件关闭改为严格比对**完整规范化 `.exe` 路径**，避免误关同名程序。
  6. 修复浏览器 45s 超时后台取消与关闭工作线程竞态；修复桌面创作撤权后仍可能自动打开预览的竞态；`browser_act` 在页面变化后不再中途重排编号，改为安全提前结束并返回最新元素列表。
  7. 桌面创作改为临时文件原子写入（`os.replace`）且默认禁止覆盖同名文件（需显式 `overwrite=True`）。
  8. `server.py` 合并重复调用封装为统一 `run_tool`；清理 `requirements.txt` 中不再使用的 `pywinauto`/`comtypes`，更新 `verify.py`（15 工具）。
- 40 项自动测试（含全部审计复现回归用例）与 8 页 GUI `--self-test` 全部通过（工作集 139.7 MiB / 私有提交 101.3 MiB）。

### 2026-12-24 · 收录 NJJ Health，整理多项目目录

- 归档 [系统运行说明](njj-health/README.md) 和 [验收与排障](njj-health/OPERATIONS.md)，补记 12 月 18 日提醒修复和 19 日 HA 换址后的网关修复。
- 公网健康页返回 200，健康和位置 MCP 未携带凭证时均返回 401。此次仅复查入口。
- 新增 [LC 项目索引](lover-connect/) 和 [项目模板](docs/templates/PROJECT.md)，保留原有 DC 源码与交接文档路径。

### 2026-12-23 · DC 1.4.0-proto 受控鼠标与安全打字 + 一步开关自定义常用软件 + 浏览器兼容增强
- 新增 `desktop-connect/mouse.py` 与 MCP 工具 `mouse_act`：
  - 支持 0~1000 归一化坐标、平滑可见移动、单次 1-5 步 `move` / `click`（左/右/双击）/ `scroll` / `type`（原生 Unicode 中英文打字，不碰剪贴板）/ `wait`。
  - 改为按 **空格键（Space）或 Esc 键** 急停（避免碰鼠标误触），叫停后会返回结构化 `interrupted_by_user: true` 与按键信息让 Simon 知道是你主动叫停的。
  - 自动避开支付/银行标题、微信/QQ、终端（cmd/PowerShell）、任务管理器与系统设置窗口。
- `get_desktop_screenshot` 新增可选 `grid=True` 参数，支持叠加 0~1000 淡色坐标网格辅助 3440×1440 超宽屏定位。
- 扩展 `apps.py` 新增自定义常用软件控制器，并将列表与开关合并为单个工具 `custom_app(action="list"|"open"|"close", alias)`（支持模糊匹配，1 次调用直接开关画画软件/游戏，关闭采用优雅 `WM_CLOSE` 不强杀丢档；界面支持「选程序添加」与「从当前窗口添加」）。
- `browser.py` 增强 `browser_act`：`type` 在 `fill` 失败时自动回退到强制点击 + `keyboard.insert_text`（兼容淘宝等自定义搜索框），`click` 支持轻遮罩重试，并新增 `press_key`（`Escape`/`Enter`/`PageDown`/`PageUp`/`Tab`）。
- 新增第 8 页 **「鼠标与软件」**，总工具数精简为 **15 个**；39 项自动测试与 8 页 GUI `--self-test` 全部通过（工作集 136.1 MiB / 私有提交 100.9 MiB）。

### 2026-12-23 · DC 1.3.1-proto 移除计算器、修复 UI 重复、新增桌面创作与记事本写作
- 修复「自主浏览」页卡片重复显示的问题（窗口高度由 781 恢复为 573）。
- 移除计算器相关工具与界面。
- 将「软件协助」升级为 **「记事本与创作」**（`write_desktop_file`、`read_desktop_files`、`focus_notepad`，总计 13 个工具）：
  - 文件严格限定在电脑 `桌面\Simon-Files` 目录内，仅允许 `.txt`/`.md`/`.html`/`.htm`/`.css`/`.js`/`.json`/`.svg`（单文件 ≤ 200 KB），禁止路径穿越与可执行脚本。
  - 写完 `.txt`/`.md` 可自动用**记事本**打开，写完 `.html`/`.svg` 可自动用 **Edge** 打开展示；界面新增一键「打开桌面 Simon-Files 文件夹」按钮。
- 34 项自动测试与 7 页 GUI `--self-test` 全部通过（工作集 134.5 MiB / 私有提交 99.2 MiB）。

### 2026-12-23 · DC 1.3.0-proto 独立隔离自主浏览（适配单轮 3 次工具上限）
- 修复 `vision.py` 系统代理与 60s 超时问题，经用户实测视觉识图与 10 工具均正常运行。
- 针对糯叽机单轮最多 3 次工具调用的上限，新增 `desktop-connect/browser.py` 与第 7 页「自主浏览」（基于 `playwright 1.66.1` + 本机 Edge 独立隔离配置目录，不共享个人登录态/密码）：
  - 新增 5 个高效工具（总计 15 个）：`browser_search`、`browser_open`、`browser_act`（单次最多连续执行 5 个 click/type/scroll/back/forward/wait 动作）、`browser_read`、`browser_close`，每次调用均直接返回精简页面正文与可点击元素编号。
  - 开启会话授权后可连续自主浏览（免逐次弹窗），并内置防付款/资金硬护栏（自动拦截支付/银行域名与路径、付款/下单/充值/转账/开通会员按钮，以及密码/验证码/银行卡输入框）。
- 36 项自动测试与 7 页 GUI `--self-test` 全部通过（工作集 133.2 MiB / 私有提交 99.3 MiB）。

### 2026-12-23 · DC 1.2.0-proto 受限软件协助原型（模拟与回环验证通过）
- 新增 `desktop-connect/apps.py` 与第 6 个界面页「软件协助」，独立于截图、窗口读取与 Edge 授权，默认关闭且不跨重启。
- 新增 5 个 MCP 工具（总计 10 个）：
  - **P0**：`list_allowed_apps`、`open_allowed_app`（仅固定映射 `calculator` / `notepad`，不接受路径/参数/脚本）
  - **P1**：`focus_allowed_window`（仅 `focus`/`minimize`/`restore`，禁止关闭窗口）、`inspect_allowed_window`（仅返回可见非密码控件的名称/角色/启用状态，过滤输入值）
  - **P2**：`invoke_allowed_control`（仅限计算器 0-9 普通数字按钮单次点击）
- 完整实现电脑端逐次确认弹窗（展示目标、动作、影响；25 秒超时默认拒绝；单次仅一个待确认请求）与执行前二次校验（服务状态、授权代数、应用白名单、锁屏检测、窗口归属）。
- **验证状态**：
  - 29 项自动测试与 GUI `--self-test` 全部通过（工作集 90.0 MiB / 私有提交 64.4 MiB）。
  - 已在独立 `.venv` 中核验 `pywinauto 0.6.9`（BSD-3-Clause）与 `comtypes 1.5.0`（MIT），完成真实**计算器**（启动、前置、54 个脱敏控件读取、单次点击数字「5」）与**空白记事本**（启动、最小化/恢复、48 个脱敏控件读取、拒绝点击）单次真机验收；懒加载 `pywinauto` 后纯服务工作集由 71.0 MiB 增至 106.1 MiB（+35.1 MiB）。
  - **待办**：打包 `1.2.0` 独立 EXE 交付物、手机糯叽真机联调。

### 2026-12-23 · 建立统一 MCP 仓库
- 创建私有总仓库 `my-mcp-projects`，用于统一托管各 MCP 源码、文档与迭代进度。
- 导入 `DesktopConnect 1.1.0` 独立源码副本（`desktop-connect/`）与交接文档（`docs/handoff/`）。
- 配置 `.gitignore`，确保虚拟环境、打包产物、临时日志与本地密钥文件不会被提交。

### 历史基线（来自交接文档）
- **DC 1.0.0 / 1.0.1**：完成 Streamable HTTP MCP、多屏与局部高清截图、前台窗口查询、独立视觉模式、托盘常驻、DPAPI 加密配置与局域网「手机连接」。
- **DC 1.1.0**：新增电脑端确认后的 Edge 浏览器操作（`search_edge`、`open_edge_page`），改进独立视觉回复解析与错误提示，支持「测试识图 · 数字卡」。
- **LC 1.3.3-timeline**：完成手机端 19 个工具（状态、定位、主动读屏、通知、闹钟、音乐、记忆、时间线分页等）。

---

## 下一步计划

1. 在手机糯叽端继续实测 `1.4.0-proto` 的受控鼠标/打字、一步开关常用软件、淘宝等站点搜索与桌面创作功能，收集微调意见。
2. 功能稳定后，按需打包 `DesktopConnect 1.4.0` 独立 Windows EXE 交付物（保留旧版 1.0.1 / 1.1.0 可回滚）。
3. NJJ Health 按[验收清单](njj-health/OPERATIONS.md)复核后台取数、角色提示与锁屏场景，补齐逐样本时间字段。
4. 后续项目按[统一模板](docs/templates/PROJECT.md)分目录归档。
