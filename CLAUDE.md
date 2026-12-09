# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 项目概述

基于 **ADB + uiautomator2 控件定位 + 百度 OCR + DeepSeek AI** 的安卓手机自动化任务系统，目标 App 为「大江新闻」（包名 `com.jxnews.jxttn`），自动完成每日积分任务（看视频、看新闻、听新闻、看直播）。在 Windows 上通过 `adb` 控制 MuMu 模拟器（设备 `127.0.0.1:5555`），无图形界面、纯脚本运行。

## 运行命令

```bash
pip install -r requirements.txt
cp config/.env.example config/.env   # 首次运行：复制模板并填入真实配置
python main.py
```

- **配置来源**：敏感值（`ACCOUNTS`、`OCR_ACCOUNTS`、`DEEPSEEK_API_KEY`）从 `config/.env` 读取——`config/__init__.py` 里的 `load_dotenv` 会在任何 `import config.*` 时自动加载该文件。非敏感项（控件 resource-id、包名/Activity、设备号）在 `config/settings.py` 硬编码。
- 前置条件：`adb devices` 能看到 `127.0.0.1:5555` 设备（MuMu 模拟器）；首次使用 u2 需 `python -m uiautomator2 init`（本环境 AdbKeyboard IME 安装会失败，但只影响 `send_keys`，控件定位/`set_text`/`dump_hierarchy` 均可用）。
- 无测试套件、无 linter、无打包配置；`requirements.txt` 是唯一依赖声明。
- 当前 `main.py` 只调用了 `scheduler.run_daily()`（每天 02:00 定时，阻塞运行）。「启动时先执行一轮全部账号」的 `scheduler.run_all_accounts()` 被注释掉了；同样 `tasks/task.py` 的 `run_tasks()` 里「看新闻 / 看直播」两个任务也被注释，实际只执行「看视频 / 听新闻」。

## 架构分层

调用链：`main.py` → `utils/scheduler.py` → `tasks/task.py` → core/utils 各模块

- **`main.py`** 入口：`scheduler.run_all_accounts()` 执行一轮全部账号，然后 `run_daily()` 进入每日循环。
- **`utils/scheduler.py`**：`schedule` 库每天 02:00 触发 `run_all_accounts()`；遍历 `config/accounts.py` 的账号，每个账号跑完 `task.run_tasks()` 后调 `account_switcher.switch_to_next_account()` 切换账号。
- **`tasks/task.py`**：核心业务层。四个任务流程 `task_watch_video` / `task_watch_news` / `task_listen_news` / `task_watch_living_video`，全部基于 `core/uia.py` 控件定位（不再用模板匹配和硬编码坐标）；`run_tasks()` 先经 `account_switcher.ensure_logged_in()` 检查登录态；`safe_run(fn, name)` 统一重试包装（失败→`close_app`+`open_app` 重启 App，最多 3 次）。
- **`core/`** 底层能力（被 tasks/utils 调用）：
  - `uia.py` — uiautomator2 封装，主要定位手段：`tap`（按 resource-id/text）、`exists`、`text_of`/`texts_of`、`attr_of`（读 content-desc 等）、`is_checked`、`list_items`（遍历列表卡片）、`set_text`（无障碍 ACTION_SET_TEXT，**中文输入唯一可用通道**——AdbKeyboard IME 装不上、`adb input text` 发不了中文）、`swipe_up`（默认大滑动 1200→300，短滑翻不动全屏 ViewPager）。控件 id 常量在 `config/settings.py`（`ID_*`），各页面控件清单与坑点见 `dump_ui/UI_LOCATABILITY.md`。
  - `adb.py` — ADB 封装，uia 之外仍被使用的部分：`screencap`（看新闻生成评论要截图）、`human_swipe`（模拟真人滑动）、`get_clipboard`（剪贴板经 `pyperclip` 读 PC 端，依赖 MuMu 与 PC 共享剪贴板）、`open_url`、`open_app`/`close_app`（`safe_run` 重试用）。
  - `template_match.py` — OpenCV 模板匹配（灰度/边缘/Hu 矩）。**已无任何调用方**（四个任务与账号切换均已迁移到 uia），保留仅供参考，可安全删除（连带 `templates/buttons/` 与 `settings.py` 里的 `*_BTN_PATH` 常量）。
  - `ocr.py` — 百度 OCR，`OCR_ACCOUNTS` 多账号轮询，额度用尽（error_code 17）或识别失败自动切换下一个。现仅剩一个用途：`task_watch_news` 截图识别新闻正文（正文在 WebView 里 u2 读不到）。听新闻分钟数已改为直接读 `playtime` 控件文本。
  - `comment.py` — DeepSeek（`deepseek-chat`，openai SDK 兼容）生成新闻评论，风格随机。注意它硬编码 `base_url="https://api.deepseek.com"`，并未使用 `settings.DEEPSEEK_API`。
- **`utils/`** 高层辅助：`account_switcher.py`（登出/登录/切换，全部基于 uia：个人页 `btn_logout` 退出、密码登录表单 `et_name`/`et_pwd`/`btn_login`+`cb_agree` 协议勾选；`ensure_logged_in()` 到我的页读昵称控件判断登录态）、`common.py`（`safe_run` 统一重试包装）、`image_utils.py`（PNG 编码/裁剪）、`text_utils.py`（OCR 文本清洗、话题提取）、`logger.py`（日志配置）。
- **`config/`** 配置：`__init__.py` 在 import 时 `load_dotenv` 加载 `config/.env`；`settings.py`（控件 id 常量 `ID_*`、包名/Activity、设备号，及从环境变量读 `OCR_ACCOUNTS` / `DEEPSEEK_API_KEY`）、`accounts.py`（从环境变量 `ACCOUNTS` 读账号凭据 + 全局 `CURRENT_INDEX`）。`.gitignore` 只忽略 `config/.env`（敏感值），`config/*.py` 与 `.env.example` 正常入库。
- **`templates/`** 素材：`buttons/` 按钮模板图（已随模板匹配退役）、`screenshots/` 调试截图；`dump_ui/` 是 UI 探索产出（各页面 accessibility XML + 可定位清单 + 分析报告）。

## 关键约定（改代码前必读）

1. **控件定位优先**：涉及 UI 的改动优先用 `core/uia.py` 按 resource-id/text 定位（id 常量在 `config/settings.py`），不要引入新的硬编码坐标或模板匹配。页面结构变了先跑 `dump_ui.py`/`step.py` 重新 dump（产出在 `dump_ui/`，坑点见 `dump_ui/UI_LOCATABILITY.md`）。
2. **已知 UI 坑**（详见 UI_LOCATABILITY.md）：列表卡片时长 `rtv_video_time` 被 RecyclerView 回用不刷新，不可采信；滚动后顶部残留裁切窄条要按高度过滤；`close` id 在听新闻弹层和直播页重复出现；「推荐」子 tab 条目 id 是 `tv_title` 而「24小时」是 `title`（日期列同 id 需过滤）；全屏播放器翻页需约 900px 大滑。
3. **中文输入只能走 `uia.set_text`**：u2 的 `send_keys` 依赖的 AdbKeyboard 在本环境装不上，`adb input text` 发不了中文。
4. **多账号流程**：`CURRENT_INDEX` 是全局状态，`switch_to_next_account` 先 `logout()` 再 `login()` 下一账号；`run_tasks()` 用 `ensure_logged_in()` 检查登录态。`safe_run(fn, name)` 统一重试包装定义在 `utils/common.py`。
5. **听新闻完成判据**：播放弹层 `playtime` 控件文本「已听 X 分钟」，X ≥ 60 视为完成，否则等 `(60-X)` 分钟（语义同原 OCR 版本，见 `task.py` 的 `_listen_status`）。
6. **日志**：标准库 `logging`。入口 `main.py` 调一次 `setup_logging()`（见 `utils/logger.py`，控制台 INFO+，文件 `logs/task.log` DEBUG+）。各模块用 `logger = logging.getLogger(__name__)`，级别映射 `info`/`warning`/`error`/`success`（`logger.success` 是自定义 SUCCESS 级别）。不要用 `print` 打日志。
