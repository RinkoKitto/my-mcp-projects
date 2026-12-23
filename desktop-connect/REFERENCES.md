# 实现和复用判断

| 项目 | 许可证 | 检查结果及取舍 |
|---|---|---|
| [ibuildrun/screenshot-mcp](https://github.com/ibuildrun/screenshot-mcp) | MIT | Windows 窗口、整屏及区域截图，自动缩放和 JPEG 编码。参考返回方式，不引入窗口定位或区域抓取。 |
| [TheoEwzZer/WinSight-MCP](https://github.com/TheoEwzZer/WinSight-MCP) | MIT | MSS 屏幕截取、Win32 窗口处理及模拟系统调用测试。参考多屏与失败测试，不用其控制工具。 |
| [jaimenbell/desktop-mcp](https://github.com/jaimenbell/desktop-mcp) | MIT | 本机 stdio，截图落盘后返回路径，并有控制与录屏功能。与手机直连和不落盘需求不匹配，不采用其服务。 |
| [BoboTiG/python-mss](https://github.com/BoboTiG/python-mss) | MIT | 复用 MSS 10.2.0 的 Windows 显示器枚举、主屏标识与抓帧实现。Pillow 在内存等比缩放和压缩。 |
| [modelcontextprotocol/python-sdk](https://github.com/modelcontextprotocol/python-sdk) | MIT | 复用官方 mcp 1.30.0 的 FastMCP、Streamable HTTP、CallToolResult、ImageContent 和客户端。采用无状态 JSON 响应，方便手机直连。 |
| [pywinauto/pywinauto](https://github.com/pywinauto/pywinauto) | BSD-3-Clause | 1.2.0-proto 引入 `pywinauto 0.6.9`（及依赖 `comtypes 1.5.0`，MIT），采用按需懒加载 UIA 后端，仅用于白名单窗口的控件读取与计算器数字键单次点击。 |
| [microsoft/playwright-python](https://github.com/microsoft/playwright-python) | Apache-2.0 | 1.3.0-proto 引入 `playwright 1.66.1`（及 `greenlet 3.5.6`，MIT），复用本机已安装的 Microsoft Edge（`channel="msedge"`）配合独立隔离配置目录运行自主浏览，无需额外下载 Chromium 内核。 |

前三个项目仅参考公开实现说明，无复制代码。依赖按 requirements.txt 安装。源代码包不包含第三方运行环境。

## LC 兼容性

只读核对 LC 1.3.3 的 McpService.kt、ManualScreen.kt 与 UnifiedEndpoint.java。LC 在手机回环地址 127.0.0.1:18765/mcp 校验 Bearer。其 take_screenshot 调用视觉服务，再经 ManualScreen.report 生成文字，最终 MCP content 的类型为 text。不能由此认定糯叽支持 image。DC 使用独立端口和新令牌，不使用 LC 的密钥、视觉服务或后台任务。若糯叽拿到工具结果却只展示文字，应分别核实工具响应类型、客户端图片转发和当前模型输入能力，不能通过展示路径或 Base64 字符串替代图片。
