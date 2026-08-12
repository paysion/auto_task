# CLAUDE.md

This file provides guidance to Claude Code (claude.ai/code) when working with code in this repository.

## 项目概述

基于 **ADB + OpenCV 模板匹配 + 百度 OCR + DeepSeek AI** 的安卓手机自动化任务系统，目标 App 为「大江新闻」（包名 `com.jxnews.jxttn`），自动完成每日积分任务（看视频、看新闻、听新闻、看直播）。在 Windows 上通过 `adb` 控制 MuMu 模拟器（设备 `127.0.0.1:5555`），无图形界面、纯脚本运行。

## 运行命令

```bash
pip install -r requirements.txt
set DEEPSEEK_API_KEY=你的key   # 或 export（Windows 用 set）
python main.py
```

- 前置条件：`adb devices` 能看到 `127.0.0.1:5555` 设备（MuMu 模拟器）。
- 无测试套件、无 linter、无打包配置；`requirements.txt` 是唯一依赖声明。
- 启动后先执行一轮全部账号任务，再进入每天 02:00 的定时调度（阻塞运行）。

## 架构分层

调用链：`main.py` → `utils/scheduler.py` → `tasks/task.py` → core/utils 各模块

- **`main.py`** 入口：`scheduler.run_all_accounts()` 执行一轮全部账号，然后 `run_daily()` 进入每日循环。
- **`utils/scheduler.py`**：`schedule` 库每天 02:00 触发 `run_all_accounts()`；遍历 `config/accounts.py` 的账号，每个账号跑完 `task.run_tasks()` 后调 `account_switcher.switch_to_next_account()` 切换账号。
- **`tasks/task.py`**：核心业务层。四个任务流程 `task_watch_video` / `task_watch_news` / `task_listen_news` / `task_watch_living_video`；`run_tasks()` 按账号串行执行全部任务并先检测未登录弹窗；`safe_run(fn, name)` 统一重试包装（失败→`close_app`+`open_app` 重启 App，最多 3 次）。
- **`core/`** 底层能力（被 tasks/utils 调用）：
  - `adb.py` — ADB 封装：`tap`/`swipe`/`screencap`/`input_text`/`back`/`open_url`/`get_clipboard`（剪贴板经 `pyperclip` 读 PC 端，依赖 MuMu 与 PC 共享剪贴板）；`wait_and_tap()` 校验模板匹配坐标与目标坐标的欧氏距离 ≤ 阈值后再点击。
  - `template_match.py` — 三种匹配策略：灰度 `find_template`、Canny 边缘 `find_template_edge`、Hu 矩 `find_template_hu`；`find_template_robust`（灰度→边缘降级）、`find_best_template_robust`（多模板遍历取最优）。
  - `ocr.py` — 百度 OCR，`OCR_ACCOUNTS` 多账号轮询，额度用尽（error_code 17）或识别失败自动切换下一个。
  - `comment.py` — DeepSeek（`deepseek-chat`，openai SDK 兼容）生成新闻评论，风格随机。
- **`utils/`** 高层辅助：`account_switcher.py`（登出/登录/切换）、`image_utils.py`（PNG 编码/裁剪）、`text_utils.py`（OCR 文本清洗、"已听X分钟" 正则、话题提取）、`chrome_utils.py`（Selenium 无头 Chrome，**当前仅被 import 未被任务流程调用**，`share_news` 是未完成代码）。
- **`config/`** 配置：`settings.py`（OCR 账号、按钮模板路径、DeepSeek/中转 API key、包名/Activity、设备号）、`accounts.py`（多账号凭据 + 全局 `CURRENT_INDEX`）。注意 `.gitignore` 忽略了 `config/**`，该目录不入库但运行时强依赖。
- **`templates/`** 素材：`buttons/` 按钮模板图（PNG）、`screenshots/` 调试截图。

## 关键约定（改代码前必读）

1. **硬编码屏幕坐标**：`tasks/task.py`、`utils/account_switcher.py` 中大量 `adb.tap(x, y)` 坐标是调试时针对特定模拟器分辨率/布局固定的。涉及布局/UI 的改动时，坐标很可能需要重新校准。
2. **按钮定位**：UI 按钮先用模板匹配定位（如 `settings.VIDEO_BTN_PATH`、`NEWS_BTN_PATH` 等），不要只靠硬编码坐标点。模板图放 `templates/buttons/`，新模板需在 `settings.py` 注册路径。
3. **`wait_and_tap` 双保险**：`adb.wait_and_tap(desc, 期望x, 期望y, 实际x, 实际y)` — 期望坐标是兜底点击位，实际坐标来自模板匹配，两者欧氏距离 ≤ 阈值（默认 30）才点击，失败自动重试。
4. **多账号流程**：`CURRENT_INDEX` 是全局状态，`switch_to_next_account` 先 `logout()` 再 `login()` 下一账号。注意 `tasks/task.py` 与 `utils/account_switcher.py` 各自复制了一份 `safe_run`（重复代码）。
5. **OCR 状态机**：`ocr.ocr_minutes()` 返回 `("done"|"ing"|"unknown", remain)`，听新闻任务据此动态计算等待秒数（`remain*60+5`）。
6. **日志**：标准库 `logging`。入口 `main.py` 调一次 `setup_logging()`（见 `utils/logger.py`，控制台 INFO+，文件 `logs/task.log` DEBUG+）。各模块用 `logger = logging.getLogger(__name__)`，级别映射 `info`/`warning`/`error`/`success`（`logger.success` 是自定义 SUCCESS 级别，`utils/logger.py` 定义）。不要用 `print` 打日志。
