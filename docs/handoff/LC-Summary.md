# LoverConnect（LC）Android 整合版交接说明

## 当前交付基线

项目目标是让糯叽机角色在同一台安卓手机上按授权调用手机状态、定位、截屏与原有 LC 功能。用户此前说明已获原作者修改许可。最近核对的交付物为 **1.3.3-timeline**，versionCode 16，包名 com.lover.connect.position。实际手机安装版本需另行确认。

- [可安装 APK](C:/Users/ASUS/Documents/Codex/2026-12-06/referenced-chatgpt-conversation-this-is-an-3/outputs/LoverConnect-1.3.3-timeline.apk)
- [Android 工程](C:/Users/ASUS/Documents/Codex/2026-12-06/referenced-chatgpt-conversation-this-is-an-3/work/screen133/loverconnect-tabs)
- [业务代码目录](C:/Users/ASUS/Documents/Codex/2026-12-06/referenced-chatgpt-conversation-this-is-an-3/work/screen133/loverconnect-tabs/app/src/main/java/com/lover/connect)
- [原页面合并脚本](C:/Users/ASUS/Documents/Codex/2026-12-06/referenced-chatgpt-conversation-this-is-an-3/work/screen133/package-restored-tabs.py)
- [原交付目录](C:/Users/ASUS/Documents/Codex/2026-12-06/referenced-chatgpt-conversation-this-is-an-3/outputs)

**LC 和 DC 有独立的用途及密钥。** LC 访问手机本机 http://127.0.0.1:18765/mcp。DC 访问 http://电脑局域网地址:18766/mcp。在手机填 127.0.0.1 只能到达手机自己。不要把两者的 Bearer 混用，无需 Worker 转发。

## 功能与迭代

| 版本 | 关键变化 |
|---|---|
| 1.2.6 | 锁屏及设备管理员授权入口。用户需要在系统界面手动授予，锁屏和截图是两套权限。 |
| 1.2.7 | 曾尝试独立无障碍截屏。用户需要让 NJJ 继续使用无障碍，后续改为系统屏幕共享。 |
| 1.2.8 | 通过 MediaProjection 获取实时单帧。系统授权共享，用户可随时停止。锁屏或会话结束后可能需要重新授权。 |
| 1.2.9 | 输入 /v1 或 /v1/ 时补全 /chat/completions，已填完整地址不重复拼接。 |
| 1.3.0 | 主动截图使用单独的读屏提示词，返回详细文字，独立于小L日记和弹窗。 |
| 1.3.1 | MCP、定位、屏幕共享使用同一常驻通知，可分别停止共享或定位。 |
| 1.3.2 | 使用时间按北京时间 UTC+8 零点重算，应用时间线与新增日志明确标注时区。旧重置工具仅刷新报告。 |
| 1.3.3 | 时间线合并连续相同包名，保留同一分钟内真实切换，默认给最近记录，支持 cursor 向前翻页，每页控制在 2400 字内。 |

保留首页、宠物、功能、小L、设置及新增定位栏。用户重视原图标、分栏和功能兼容，不希望改成一条长页面。平时主要使用角色主动截图，较少使用小L自动观察。

## 工具与源码索引

- UnifiedEndpoint.java 负责手机回环地址、Host 与 Bearer 校验。McpService.kt 注册原有 17 个工具和 2 个定位工具，实际调用受当前开关和 Android 授权限制。
- 状态与时间工具包括 get_battery、get_screen_time、get_app_timeline、get_steps、get_anniversary、get_weather、reset_screen_time。按天统计和事件合并见 DailyUsage.kt 与 AppTimeline.kt。需要使用情况访问权限，系统事件残缺时可能与系统自带统计有差异。
- 记忆与操作工具包括 send_notification、save_memory、read_memory、set_alarm、cancel_alarm、lock_screen、play_music、get_now_playing。
- take_screenshot 和 read_eyes_log 分属主动读屏与日记。ShareService.kt、ScreenshotCheck.kt、ManualScreen.kt、VisionEndpoint.kt 负责共享会话、单帧测试、主动提示词和接口。勾选允许视觉分析后再开始共享，读取其他应用需要选择整个屏幕。主动模式最长边约 1600，JPEG 质量 90，输出上限 2048 tokens。LC 将帧发送到用户配置的视觉 API，再向糯叽返回文字；其成功不代表手机工具在传原图。受保护区域可能显示为黑屏。
- get_current_address 主动定位，get_latest_address 返回最近采样及时间。PositionService.java、LocationUpload.java 处理按需定位、约每五分钟更新和可选 H618 上传。关闭上传可独立使用其他功能。RunningNotice.kt 负责三项常驻状态。
- GT3 手表直连已搁置。本项目没有因此授权解除配对、安装其他软件、采集手表数据或使用华为云接口。

## 后续维护注意事项

1. 以 screen133 为基线复制新版本，避免覆盖已验证的工程。保留应用包名、原签名身份，递增 versionCode。不要把签名文件、口令、API Key、定位或用户截图放进交接文件。
2. **不能直接交付 Gradle 的 app-debug.apk。** 先编译并运行单元测试，再用对应目录的 package-restored-tabs.py 合并原版 DEX 页面。脚本依赖项目 work 目录中的 checkpages.py、extra-*.dex 和旧交付物，复制工程时保留这些依赖并核对路径。
3. 合并后先 zipalign，再签名，比较旧版证书、包名和版本。回归检查图标、页面、截图授权、北京时间跨天、时间线翻页、定位与通知独立停止。1.3.3 当时记录为 43 项单测通过；此次只读核对工程，未重新安装或测试手机。
4. 故障判断优先看原始工具返回。连接失败查端口、回环地址、冒号空格和令牌；截图工具返回视觉接口错误则查模型与接口；时间线缺失先查 cursor。不要因 DC 出现空回复就直接改动 LC。

[返回下一阶段电脑操作工单](DC-Next.md)
