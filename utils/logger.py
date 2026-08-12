"""项目统一日志配置。

用法：入口处调用一次 setup_logging()，其余模块只需:
    import logging
    logger = logging.getLogger(__name__)
然后 logger.info(...) / logger.warning(...) / logger.error(...) / logger.success(...)
"""
import logging
from logging.handlers import RotatingFileHandler
import os

# 自定义 SUCCESS 级别（介于 INFO=20 和 WARNING=30 之间）
SUCCESS = 25
logging.addLevelName(SUCCESS, "SUCCESS")


def _success(self, msg, *args, **kwargs):
    self.log(SUCCESS, msg, *args, **kwargs)


logging.Logger.success = _success

# 控制台 / 文件格式
_CONSOLE_FMT = "%(asctime)s [%(levelname)-7s] %(name)-25s %(message)s"
_FILE_FMT = "%(asctime)s [%(levelname)-7s] %(name)-25s %(message)s"

# 避免重复配置（多入口 import 时只生效一次）
_configured = False


def setup_logging(log_dir="logs"):
    """配置全局日志：控制台输出 INFO+，文件 logs/task.log 输出 DEBUG+"""
    global _configured
    if _configured:
        return
    _configured = True

    root = logging.getLogger()
    root.setLevel(logging.DEBUG)

    # 控制台：INFO+
    console = logging.StreamHandler()
    console.setLevel(logging.INFO)
    console.setFormatter(logging.Formatter(_CONSOLE_FMT, datefmt="%Y-%m-%d %H:%M:%S"))
    root.addHandler(console)

    # 文件：DEBUG+（自动轮转，单文件最大 1MB，保留 3 份）
    os.makedirs(log_dir, exist_ok=True)
    file_handler = RotatingFileHandler(
        os.path.join(log_dir, "task.log"),
        maxBytes=1_048_576,
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(logging.Formatter(_FILE_FMT, datefmt="%Y-%m-%d %H:%M:%S"))
    root.addHandler(file_handler)
