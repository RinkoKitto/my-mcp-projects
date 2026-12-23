# My MCP Projects

记录我做过的 MCP 工具。每个项目都从一份说明开始，写清楚它解决什么问题、在哪里运行、谁有权限调用，以及最后一次测到了哪一步。

## 项目目录

| 项目 | 用来做什么 | 运行位置 | 版本与进度 | 仓库内容 |
|---|---|---|---|---|
| [NJJ Health · Eyes on](njj-health/) | 查看手表记录、查询最近位置、向指定角色提交心率提醒 | Android + H618 | 服务 1.2.2 · 网关 0.2.1 · App 0.5.4，健康查询已跑通，提醒待实机验收 | [手表接入总结](njj-health/WATCH-MCP.md) · [运行说明](njj-health/README.md) · [验收与排障](njj-health/OPERATIONS.md) |
| [DesktopConnect · DC](desktop-connect/) | 让手机角色查看电脑屏幕、操作窗口与浏览器、使用受控鼠标和键盘 | Windows x64 | 1.5.0-proto，15 个工具，已完成 P1/P2 安全审计加固 | [源码](desktop-connect/) · [使用说明](desktop-connect/README.md) · [测试](desktop-connect/TESTS.md) · [下一步](docs/handoff/DC-Next.md) |
| [LoverConnect · LC](lover-connect/) | 在手机本机调用设备能力，按授权获取位置并可选上传 | Android | 1.3.3-timeline，19 个工具，交付基线 | [项目说明](lover-connect/README.md) · [交接记录](docs/handoff/LC-Summary.md) |
| [Home Assistant · HA](home-assistant/) | Simon 通过 NJJ 查询和控制家居设备 | H618 · HAOS | Core 2026.12.2（历史），远程连通待复核 | [接入与排障](home-assistant/README.md) |

[查看跨项目进度和历史版本](PROGRESS.md) · [新项目记录模板](docs/templates/PROJECT.md) · [多 MCP 架构与记录规范 (AGENTS.md)](AGENTS.md)

## 连接时选哪个入口

| 想做的事 | MCP 地址示例 | 前提 |
|---|---|---|
| 读手表健康记录 | `https://<健康服务域名>/mcp` | 健康读取权限 |
| 查已经上传的位置 | `https://<健康服务域名>/mcp/location` | 位置读取权限 |
| 让当前手机执行操作或尝试现场定位 | `http://127.0.0.1:18765/mcp` | 同一台手机上的 LC 服务已启动 |
| 让手机连接电脑 | `http://<电脑局域网地址>:18766/mcp` | 电脑端 DC 已启动且网络可达 |
| 让 Simon 查询已授权的智能家居 | `https://<HA远程主机>/<MCP路径>` | Link 已连接，端点与授权有效 |

尖括号内为占位符。健康数据和位置数据可以共用一个 HTTPS 域名，分别鉴权。手机本机与电脑端服务各自使用独立凭证。

## 以后怎样添加项目

1. 在仓库根目录新建英文小写目录，例如 `my-new-mcp/`，复制[模板](docs/templates/PROJECT.md)为该目录的 `README.md`。
2. 在上方项目目录加一行，注明收录了源码、使用说明还是交接记录。可以先收录文档，以后再补源码。
3. 每次交付在 [PROGRESS.md](PROGRESS.md) 追加日期、版本、改动和验证范围。具体故障和回滚步骤留在项目目录内。

仅提交脱敏文档、可公开的源码和模拟样例。真实令牌、私有地址、签名证书、设备配置、健康与位置记录、个人截图、日志及备份留在本机。敏感操作需要在设备端确认。
