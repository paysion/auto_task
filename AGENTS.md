# 仓库贡献指南

## 项目结构与模块组织

本项目使用 Python 自动化控制“大江新闻”Android App。请在仓库根目录执行命令，因为资源、日志和配置均使用相对路径。

- **main.py**：程序入口；启动时执行一轮全部账号任务，之后每天 02:00 定时执行。
- **config/**：环境变量加载与非敏感配置，包括 ID_* 控件 resource ID。
- **core/**：ADB、UI、OCR、评论生成和模板匹配等基础能力。
- **tasks/**：任务流程编排；**utils/**：调度、账号切换、日志、图像和文本辅助工具。
- **templates/**、**dump_ui/**、**logs/**：图片素材、UI 快照和运行日志。
- **step.py**、**dump_ui.py**、**nav_dump.py**：设备 UI 探索工具。

## 构建、测试与开发命令

项目没有构建或打包步骤。

    python -m venv .venv
    .\.venv\Scripts\Activate.ps1
    python -m pip install -r requirements.txt
    Copy-Item config\.env.example config\.env
    adb devices
    python main.py

运行前确认 adb devices 能列出 127.0.0.1:5555，并填写 config/.env。使用 python -m compileall -q config core tasks utils main.py step.py dump_ui.py nav_dump.py 做语法检查；使用 python dump_ui.py LABEL 将当前 UI 保存到 dump_ui/。

## 代码风格与命名规范

遵循 PEP 8，使用四空格缩进和 UTF-8 编码。函数与变量使用 snake_case，类使用 PascalCase，模块常量使用 UPPER_SNAKE_CASE。私有函数以 _ 开头，任务函数以 task_ 开头，配置常量以 ID_ 开头。

UI 操作优先使用 core/uia.py 和 config/settings.py 中的 resource ID，不要新增固定坐标或模板匹配。中文输入使用 uia.set_text，日志使用标准 logging（包括 logger.success），不要使用 print。除非经过验证，否则保留用于等待页面和模拟真人的延迟。项目当前未配置格式化或 lint 工具。

## 测试指南

项目暂无自动化测试或覆盖率要求。新增测试请放在 tests/ 下并命名为 test_module.py，优先使用标准库 unittest；运行命令为 python -m unittest discover -s tests。

提交 PR 前，请执行语法检查，并在已配置的 MuMu 设备上手动验证受影响流程。UI 改动需重新生成 dump 并附上相关证据。

## 提交与拉取请求指南

提交信息保持简洁，例如 feat: add login retry、fix: handle missing share button 或 docs: update setup；仓库历史中也常用中文摘要。

PR 应说明问题与实现方式、关联 issue、验证步骤以及测试设备和 App 版本。涉及可见界面变化时附截图或 UI dump。保持改动聚焦，不要提交生成的日志、__pycache__ 或敏感信息。

## 配置与安全

账号、手机号和 API Key 只能保存在 config/.env。新增变量时同步更新 config/.env.example，切勿提交真实值。
