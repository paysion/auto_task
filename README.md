# Auto Task 自动化任务系统

基于 **ADB + UI Automator + OCR + AI 评论** 的手机自动化任务系统，自动完成「大江新闻」App 的每日积分任务，并通过飞书群汇报按账号统计的执行情况。

## 功能

- 🎬 **自动看视频/去分享**：在视频页「热点」每个视频固定观看 30 秒，观看 10 个并分享 12 个稿件（看直播、看新闻代码保留但当前停用）
- 🎧 **自动听新闻**：进入新闻页「听新闻」，等待听满 60 分钟并获得 20 积分
- 👥 **多账号支持**：从 `.env` 的 `ACCOUNTS` 读取账号，逐个退出、登录并执行
- 📊 **账号级统计**：记录每个账号的登录状态、任务状态、视频观看数、分享数和听新闻分钟数
- 🧾 **积分核对**：任务结束后进入“我的 → 积分任务”，读取听新闻、看视频、去分享的进度与完成状态，并以此作为最终判定；飞书通知只展示该页面结果，避免重复进度文本
- 🚨 **失败即时通知**：任一账号出现失败或部分完成时，整轮结束后发送一条飞书汇总
- 📅 **每周账号周报**：每周一汇总过去 7 天每个账号的成功轮次和任务指标
- 🔁 **恢复通知**：上一轮失败、本轮全部成功后发送恢复通知
- ⏰ **每日定时**：默认每天 02:00 执行一轮，启动时也会立即执行一次

## 环境要求

- Windows（在 MuMu 模拟器上开发调试）
- Python 3.8+
- ADB（Android Debug Bridge），连接设备地址 `127.0.0.1:5555`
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

确认 `adb devices` 能列出 `127.0.0.1:5555`，并在 `config/.env` 中填写账号、API Key 和飞书配置。

## 配置

敏感配置只保存在 `config/.env`，该文件不会提交到仓库。

| 变量 | 说明 |
|------|------|
| `ACCOUNTS` | 账号 JSON 数组，建议包含 `name`、`username`、`password`；`name` 用于通知中区分账号 |
| `OCR_ACCOUNTS` | 百度 OCR 账号 JSON 数组，支持多个账号轮换 |
| `DEEPSEEK_API_KEY` | DeepSeek API Key |
| `FEISHU_WEBHOOK` | 飞书群自定义机器人 Webhook |
| `FEISHU_SECRET` | 飞书机器人签名密钥；未启用签名校验时留空 |
| `FEISHU_NOTIFY_ENABLED` | 是否启用飞书通知，默认 `true` |
| `FEISHU_TIMEOUT` | 飞书请求超时秒数，默认 `8` |
| `FEISHU_MAX_ATTEMPTS` | 飞书发送最大尝试次数，默认 `3` |
| `WEEKLY_REPORT_ENABLED` | 是否启用周报，默认 `true` |
| `WEEKLY_REPORT_TIME` | 周报发送时间，默认 `09:00`，每周一发送 |
| `DAILY_RUN_TIME` | 每日任务执行时间，默认 `02:00` |

账号配置示例：

```env
ACCOUNTS=[{"name":"账号A","username":"手机号1","password":"密码1"},{"name":"账号B","username":"手机号2","password":"密码2"}]
```

通知中会优先显示 `name`，并附带脱敏手机号，例如 `账号A（138****0000）`。密码不会写入日志、历史记录或通知。

## 通知规则

### 失败通知

任意账号存在以下情况时，整轮结束后立即发送一条飞书消息：

- 登录失败
- 看视频失败
- 听新闻失败
- 某个任务只完成一部分，例如只看了 10/12 个视频

消息会按账号列出登录状态、两个任务的执行明细和积分核对结果，不会按每个失败任务重复发送。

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

```bash
python main.py
```

启动后：

1. 立即执行一轮全部账号的“看视频 + 听新闻”任务
2. 之后每天按 `DAILY_RUN_TIME` 定时执行
3. 每周一按 `WEEKLY_REPORT_TIME` 发送周报

任务执行采用严格账号隔离：每个账号都会先退出当前账号，再登录目标账号；如果退出失败，不会继续执行该账号任务，避免把结果统计到错误账号名下。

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
