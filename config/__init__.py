"""config 包初始化：加载 .env 环境变量。

任何 `import config.xxx` 都会先执行本文件，
保证 settings.py / accounts.py 读取环境变量前 .env 已加载。
"""
import os
import logging
from pathlib import Path

from dotenv import load_dotenv

logger = logging.getLogger(__name__)

# 加载 config/.env（不覆盖已存在的系统环境变量）
load_dotenv(Path(__file__).resolve().parent / ".env")

# .env 文件不存在时给出提示，方便排查
if not (Path(__file__).resolve().parent / ".env").exists():
    logger.warning("未找到 config/.env，请复制 config/.env.example 为 config/.env 并填写配置")
