# 开发进度记录（Progress Log）

## 当前状态总览

- **DesktopConnect (DC)**：基线 `1.1.0`（24 项自动测试 & EXE 自检通过）
- **LoverConnect (LC)**：基线 `1.3.3-timeline`（versionCode 16，43 项单测通过，冻结维护）

---

## 里程碑记录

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
