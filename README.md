# Auto Task 自动化任务系统

基于 **ADB + OCR + 模板匹配 + AI 评论** 的手机自动化任务系统，自动完成「大江新闻」App 的每日积分任务。

## 功能

- 📰 **自动看新闻**：浏览 7 篇新闻，用 DeepSeek 根据文章内容生成评论并自动发布
- 🎬 **自动看视频**：切换热点视频，分享并复制链接，通过打开分享链接累积时长
- 🎧 **自动听新闻**：OCR 识别收听进度，等待满 60 分钟
- 📺 **自动看直播**：模板匹配定位直播入口，观看约 30 分钟
- 👥 **多账号支持**：自动登出 / 登录，逐个账号执行
- ⏰ **每日定时**：每天 02:00 自动执行一轮全部任务
- 🔤 **OCR 容错**：百度 OCR 多账号轮询，额度用尽自动切换

## 环境要求

- Windows（在 MuMu 模拟器上开发调试）
- Python 3.8+
- ADB（Android Debug Bridge），连接设备地址 `127.0.0.1:5555`
- 已安装「大江新闻」App（包名 `com.jxnews.jxttn`）的模拟器 / 真机

## 安装

```bash
pip install -r requirements.txt
```

## 配置

敏感配置（API key、账号密码）通过 `config/.env` 文件管理，**该文件不入库**，使用 `config/.env.example` 作为模板。

```bash
# 复制模板并填写真实值
cp config/.env.example config/.env
```

需要配置的项：

| 变量 | 说明 |
|------|------|
| `OCR_ACCOUNTS` | 百度 OCR 账号，JSON 数组（`{"api_key":..., "secret_key":...}`），支持多个，额度用完自动切换 |
| `DEEPSEEK_API_KEY` | DeepSeek API Key，用于生成评论 |
| `ACCOUNTS` | 待执行任务的账号列表，JSON 数组（`{"username":..., "password":...}`） |
| `DEEPSEEK_API` | DeepSeek API 地址（默认 `https://api.deepseek.com`，一般不用改） |

> 非敏感配置（按钮模板路径、App 包名、设备地址等）在 `config/settings.py` 中，正常纳入版本管理。

## 运行

```bash
python main.py
```

启动后：

1. 立即执行一轮全部账号的每日任务
2. 之后每天 02:00 定时自动执行

## 日志

日志使用 Python 标准库 `logging`（配置见 `utils/logger.py`）：

- **控制台**：INFO 及以上级别
- **文件**：`logs/task.log`（DEBUG 及以上，单文件最大 1MB，自动轮转保留 3 份）

## 项目结构

```
config/            # 配置：settings.py（非敏感）、accounts.py（账号）、.env（敏感值，不入库）
core/              # 底层能力：adb.py、ocr.py、template_match.py、comment.py
tasks/             # 任务流程：看新闻 / 看视频 / 听新闻 / 看直播 + run_tasks() 主流程
utils/             # 辅助：scheduler.py（定时）、account_switcher.py（切换账号）、logger.py 等
templates/         # 素材：buttons/（按钮模板图）、screenshots/（调试截图）
logs/              # 运行日志输出
```

## 免责声明

本项目仅用于个人学习与技术研究。自动化操作可能违反目标 App 的使用条款，请自行评估使用风险。
