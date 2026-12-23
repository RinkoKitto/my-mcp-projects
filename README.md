# My MCP Projects

个人 MCP（Model Context Protocol）工具集合与开发进度仓库，用于在严格本地授权的前提下，连接手机端「糯叽机」角色（Simon）与个人设备。

## 项目清单

| 目录 / 项目 | 平台 | 端口 / 入口 | 当前版本 | 状态 |
|---|---|---|---|---|
| [`desktop-connect/`](desktop-connect/) | Windows x64 | `http://<局域网IP>:18766/mcp` | `1.4.0-proto` | 15 个工具：截图（含可选坐标网格）/ 窗口 / Edge / 记事本与桌面创作 / 独立自主浏览 / 受控鼠标与安全打字 / 一步开关自定义常用软件 |
| LoverConnect (LC)（见交接文档） | Android | `http://127.0.0.1:18765/mcp` | `1.3.3-timeline` | 已交付基线，暂不改动 |

## 文档导航

- 总体进度日志：[PROGRESS.md](PROGRESS.md)
- DesktopConnect 使用说明：[desktop-connect/README.md](desktop-connect/README.md)
- DesktopConnect 测试记录：[desktop-connect/TESTS.md](desktop-connect/TESTS.md)
- DesktopConnect 下一阶段工单：[docs/handoff/DC-Next.md](docs/handoff/DC-Next.md)
- LoverConnect Android 交接总结：[docs/handoff/LC-Summary.md](docs/handoff/LC-Summary.md)

## 安全约定

- **严禁提交**：任何 Bearer Token、API Key、`settings.bin`、签名证书（`.jks`/`.keystore`）、个人截图或敏感日志。
- **独立边界**：各 MCP 服务使用独立端口与独立密钥，互不混用；敏感操作必须经过本机人工确认。
