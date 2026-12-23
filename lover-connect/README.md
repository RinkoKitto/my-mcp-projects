# LoverConnect · Android 本机 MCP

[返回项目目录](../README.md) · [完整交接记录](../docs/handoff/LC-Summary.md) · [健康与位置服务](../njj-health/README.md)

交付基线为 **1.3.3-timeline**，共 19 个工具。仓库收录使用索引与交接记录。实际手机安装版本以系统应用信息为准。

## 两种位置查询

- **想知道手机现在在哪里**。在同一台手机上启动 LC 的 MCP 服务，授权定位后，通过 `http://127.0.0.1:18765/mcp` 调用 `get_current_address`。只想看本机最近一次采样可调用 `get_latest_address`。
- **想查已经传到家里的记录**。在 LC 的定位页开启后台采集和 H618 上传，由 [NJJ Health](../njj-health/README.md) 的 `location_read` 返回已保存的位置。注意核对测量时间，离线时服务端的最后一条可能已经过时。

本机 MCP 和向 H618 上传位置可以独立运行。若手机本机端口连接失败，先查看 LC 是否正在提供 MCP 服务，不必停掉位置上传或更换健康密钥。

## 其他能力

手机状态、主动读屏、通知、闹钟、音乐和时间线等功能的权限与版本差异见[交接记录](../docs/handoff/LC-Summary.md)。本目录不包含安装包、签名材料或个人配置。
