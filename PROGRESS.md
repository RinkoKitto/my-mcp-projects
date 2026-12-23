# 开发进度记录（Progress Log）

## 当前状态总览

- **DesktopConnect (DC)**：原型 `1.4.0-proto`（共 16 个工具：截图含可选坐标网格 / 前台窗口 / Edge / 记事本与桌面创作 / 独立自主浏览 / 受控鼠标 / 自定义常用软件打开与优雅关闭；39 项自动测试与 8 页 GUI 自检通过）
- **LoverConnect (LC)**：基线 `1.3.3-timeline`（versionCode 16，43 项单测通过，冻结维护）

---

## 里程碑记录

### 2026-12-23 · DC 1.4.0-proto 受控鼠标 + 自定义常用软件（打开/优雅关闭）
- 新增 `desktop-connect/mouse.py` 与 MCP 工具 `mouse_act`（0~1000 归一化坐标、平滑可见移动、单次 1-5 步点击/双击/右键/滚轮、用户动鼠标或移到左上角急停、自动避开支付/银行/微信/QQ/终端/系统设置窗口）。
- `get_desktop_screenshot` 新增可选 `grid=True` 参数，支持叠加 0~1000 淡色坐标网格辅助超宽屏定位。
- 扩展 `apps.py` 新增自定义常用软件控制器及 `list_custom_apps` / `control_custom_app`（支持「选程序添加」和「从当前窗口添加」如画画软件、游戏；关闭采用优雅 `WM_CLOSE`，不强杀丢档；拦截系统/终端程序）。
- `browser_act` 新增 `press_key`（`Escape`/`Enter`/`PageDown`/`PageUp`/`Tab`），便于关掉网页遮罩弹窗。
- 新增第 8 页 **「鼠标与软件」**，总工具数 16 个；39 项自动测试与 8 页 GUI `--self-test` 全部通过（工作集 136.4 MiB / 私有提交 101.4 MiB）。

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

## 下一步计划（DC 下一阶段）

1. **P0**：在 `desktop-connect/` 中实现白名单应用列表与固定映射启动（计算器、空白记事本）：`list_allowed_apps`、`open_allowed_app`。
2. **P1**：实现白名单窗口管理与安全控件查询：`focus_allowed_window`、`inspect_allowed_window`。
3. **P2**：实现受限控件单次触发验证（先以计算器数字键为准）：`invoke_allowed_control`。
4. **真机复核**：后续在手机糯叽端复核 1.1.0 的 Edge 操作、高清局部截图与独立视觉真实接口。
