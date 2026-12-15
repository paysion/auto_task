# Auto Task 自动化任务系统

基于 **ADB + UI Automator + OCR + AI 评论** 的手机自动化任务系统，自动完成「大江新闻」App 的每日积分任务，并通过飞书群汇报按账号统计的执行情况。

## 功能

- 🎬 **自动看视频/去分享**：在视频页「热点」每个视频固定观看 30 秒，观看 10 个并分享 12 个稿件（看直播、看新闻代码保留但当前停用）
- 🎧 **自动听新闻**：进入新闻页「听新闻」，等待听满 60 分钟并获得 20 积分
- 👥 **多账号支持**：从 `.env` 的 `ACCOUNTS` 读取账号，逐个退出、登录并执行
- 📊 **账号级统计**：记录每个账号的登录状态、任务状态、视频观看数、分享数和听新闻分钟数
- 🧾 **积分核对**：任务结束后进入“我的 → 积分任务”，读取听新闻、看视频、去分享的进度与完成状态，并保留完整的账号级结果
- 🚨 **关键任务告警**：只有登录失败或听新闻未成功时才发送飞书消息，可按账号 @ 对应成员
- 📅 **每周账号周报**：每周一汇总过去 7 天每个账号的成功轮次和任务指标
- ⏰ **每日定时**：支持常驻定时，也支持由 Windows 任务计划触发一次性执行
- 🖥️ **模拟器托管**：命令行启动或复用 MuMu 实例，执行结束后自动关闭

## 环境要求

- Windows（在 MuMu 模拟器上开发调试）
- Python 3.8+
- ADB（Android Debug Bridge），默认探测 `127.0.0.1:16384` 和 `127.0.0.1:5555`
- 已安装「大江新闻」App（包名 `com.jxnews.jxttn`）的模拟器 / 真机
- 可访问飞书机器人 Webhook 的网络环境

## 安装

```bash
python -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
Copy-Item config\.env.example config\.env
adb devices
```

确认 `adb devices` 能列出可用的 MuMu ADB 地址，并在 `config/.env` 中填写账号、API Key 和飞书配置。

## 配置

敏感配置只保存在 `config/.env`，该文件不会提交到仓库。

| 变量 | 说明 |
|------|------|
| `ACCOUNTS` | 账号 JSON 数组，包含 `name`、`username`、`password`；可选 `feishu_open_id` 用于失败时 @ 成员 |
| `OCR_ACCOUNTS` | 百度 OCR 账号 JSON 数组，支持多个账号轮换 |
| `DEEPSEEK_API_KEY` | DeepSeek API Key |
| `FEISHU_WEBHOOK` | 飞书群自定义机器人 Webhook |
| `FEISHU_SECRET` | 飞书机器人签名密钥；未启用签名校验时留空 |
| `FEISHU_NOTIFY_ENABLED` | 是否启用飞书通知，默认 `true` |
| `FEISHU_TIMEOUT` | 飞书请求超时秒数，默认 `8` |
| `FEISHU_MAX_ATTEMPTS` | 飞书发送最大尝试次数，默认 `3` |
| `WEEKLY_REPORT_ENABLED` | 是否启用周报，默认 `true` |
| `WEEKLY_REPORT_TIME` | 周报发送时间，默认 `09:00`，每周一发送 |
| `DAILY_RUN_TIME` | 常驻模式每日任务执行时间，默认 `01:00`；任务计划模式以任务时间为准 |
| `MUMU_MANAGER_PATH` | `MuMuManager.exe` 绝对路径 |
| `MUMU_INSTANCE_INDEX` | MuMu 实例编号，默认 `0` |
| `ADB_EXECUTABLE` | ADB 可执行文件，默认使用 PATH 中的 `adb` |
| `ADB_DEVICES` | 逗号分隔的 ADB 候选地址，按顺序探测 |
| `MUMU_BOOT_TIMEOUT` | 冷启动后等待 Android 就绪的秒数，默认 `180` |
| `MUMU_SHUTDOWN_TIMEOUT` | 关闭实例的等待秒数，默认 `60` |

账号配置示例：

```env
ACCOUNTS=[{"name":"账号A","username":"手机号1","password":"密码1","feishu_open_id":""},{"name":"账号B","username":"手机号2","password":"密码2","feishu_open_id":""}]
```

通知中会优先显示 `name`，并附带脱敏手机号，例如 `账号A（138****0000）`。密码不会写入日志、历史记录或通知。

如果需要失败时 @ 对应成员，把该成员的飞书 `open_id` 填入账号的 `feishu_open_id`，例如 `ou_xxxxxxxxxxxxxxxx`。该成员需要能接收机器人所在群的消息；暂时没有 `open_id` 时保留空字符串，消息仍会发送，只是不会 @ 人。多个账号可以填写同一个 `open_id`。这个字段只用于发送通知，不会写入执行历史。

## 通知规则

### 每日失败通知

任意账号存在以下情况时，整轮结束后立即发送一条飞书消息：

- 登录失败
- 听新闻失败、只完成一部分、未执行，或没有返回结果

看视频和去分享属于额外任务，执行结果仍会写入本地历史并进入周报，但不会单独触发每日飞书消息。消息只列出本次需要处理的账号，并按配置 @ 对应成员。

每日关键任务失败后，下一天即使听新闻恢复成功也不会再发送“恢复通知”，以减少群消息；恢复情况可在周报中查看。

### 周报

默认每周一 09:00 发送过去 7 天的账号级周报，包括：

- 每个账号的执行轮次
- 完全成功、部分完成和失败轮次
- 视频观看总数
- 听新闻总分钟数
- 每个账号最近一次异常

周报作为周期统计和脚本存活信号，即使这一周出现过失败也会发送；失败当轮仍会单独即时通知。

### 本地历史

```text
logs/run_history.jsonl          # 每轮执行的账号级结果，追加写入
logs/notification_state.json    # 周报发送周期、上一轮状态等
```

这些文件位于 `logs/`，属于运行产物，不应提交到仓库。

## 运行

常驻模式会立即执行一轮，之后按 `DAILY_RUN_TIME` 和 `WEEKLY_REPORT_TIME` 定时：

```bash
python main.py
```

一次性托管模式适合 Windows 任务计划：执行前先复用或启动 MuMu，等待 ADB 与 Android 就绪，任务结束后关闭实例：

```bash
python main.py --once --manage-emulator
```

参数说明：

- `--once`：只执行一轮全部账号任务，执行完立即退出，不进入常驻定时循环。
- `--manage-emulator`：执行前检查 MuMu；已启动则直接复用，未启动则通过 `MuMuManager` 启动。任务结束后关闭安卓实例和 MuMu 主程序。

因此，上面的组合命令表示：启动或复用 MuMu，等待 ADB 和 Android 就绪，执行一轮账号任务，然后关闭模拟器并退出脚本。具体每天几点运行由 Windows 任务计划的时间决定。

也可以直接运行批处理：

```bat
run_daily.bat
```

脚本会按顺序探测 `ADB_DEVICES` 中的本机地址。只有 ADB 状态为 `device` 且 `sys.boot_completed=1` 时才视为就绪。MuMu 未就绪时，脚本会调用 `MuMuManager control -v <实例编号> launch`，并在启动阶段持续使用 `MuMuManager adb -v <实例编号>` 重试连接。模拟器就绪后会先打开“大江新闻”，确认启动命令成功后再执行账号任务。

任务结束或启动等待过程中发生异常时，脚本都会尝试关闭安卓实例，再结束 MuMu 主程序，确保模拟器窗口和安卓实例不会继续占用内存。周报可以单独发送：

```bash
python main.py --weekly-report
```

使用 Windows 任务计划时，可以在仓库根目录执行：

```bat
schtasks /Create /TN "auto_task_daily" /SC DAILY /ST 01:00 /TR "D:\Project\OtherProjects\auto_task\run_daily.bat" /F
schtasks /Create /TN "auto_task_weekly" /SC WEEKLY /D MON /ST 09:00 /TR "D:\Project\OtherProjects\auto_task\run_weekly_report.bat" /F
```

任务计划应使用当前登录用户运行，不要使用 `SYSTEM`，否则 MuMu 桌面实例可能无法启动。

任务执行采用严格账号隔离：每个账号都会先退出当前账号，再登录目标账号；如果退出失败，不会继续执行该账号任务，避免把结果统计到错误账号名下。

如果 App 明确提示“账号或密码错误”或登录次数受限，脚本会立即停止该账号并发送带具体原因的飞书提醒，不会反复重试触发进一步风控；其余账号仍会继续执行。

打开 App 后如果出现“您当前未登录”引导弹窗，脚本会自动点击“稍后再说”，再进入“我的”并执行配置账号的密码登录，避免弹窗遮挡底部导航。

## 测试

```bash
python -m unittest discover -s tests
python -m compileall -q config core tasks reporting utils main.py step.py dump_ui.py nav_dump.py
```

通知、历史记录和账号编排使用 mock 进行单元测试。实际 UI 流程仍需在已配置的 MuMu 设备上手动验证。

## 日志

日志使用 Python 标准库 `logging`：

- **控制台**：INFO 及以上级别
- **文件**：`logs/task.log`（DEBUG 及以上，单文件最大 1MB，自动轮转保留 3 份）

## 项目结构

```text
config/            # settings / selectors / requirements
core/              # ADB、UI、OCR、评论生成等底层能力
tasks/             # navigation、listen_news、video、live、news、points、runner
reporting/         # 历史记录、消息格式化、通知策略
utils/             # 调度、账号切换、结果模型、飞书通知、日志
templates/         # 图片素材
dump_ui/           # UI 快照
logs/              # 运行日志、执行历史、通知状态
tests/             # unittest 单元测试
```

## 免责声明

本项目仅用于个人学习与技术研究。自动化操作可能违反目标 App 的使用条款，请自行评估使用风险。
