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
    """向标准 Logger 增加 SUCCESS 级别记录方法。"""
    self.log(SUCCESS, msg, *args, **kwargs)


logging.Logger.success = _success

# 控制台 / 文件格式
_CONSOLE_FMT = "%(asctime)s [%(levelname)-7s] %(name)-25s %(message)s"
_FILE_FMT = "%(asctime)s [%(levelname)-7s] %(name)-25s %(message)s"
_REDACTED = "***"
_SENSITIVE_ENV_MARKERS = (
    "PASSWORD",
    "PASSWD",
    "TOKEN",
    "SECRET",
    "API_KEY",
)

# 避免重复配置（多入口 import 时只生效一次）
_configured = False


def _sensitive_values():
    """收集运行时已知的账号和凭据值，用于日志兜底脱敏。"""
    values = set()

    try:
        import config.accounts as accounts

        for account in accounts.ACCOUNTS:
            for key in ("username", "password"):
                value = str(account.get(key, "") or "").strip()
                if value:
                    values.add(value)
            for key in ("token", "api_key", "secret"):
                value = str(account.get(key, "") or "").strip()
                if value:
                    values.add(value)
    except Exception:
        pass

    for key, value in os.environ.items():
        if any(marker in key.upper() for marker in _SENSITIVE_ENV_MARKERS):
            value = str(value or "").strip()
            if value:
                values.add(value)

    return {value for value in values if len(value) >= 4}


def redact_sensitive_text(text, sensitive_values=None):
    """替换已知敏感值，避免异常文本或第三方日志泄漏凭据。"""
    redacted = str(text)
    values = (
        _sensitive_values()
        if sensitive_values is None
        else sensitive_values
    )
    for value in sorted(
        {str(item) for item in values if len(str(item)) >= 4},
        key=len,
        reverse=True,
    ):
        redacted = redacted.replace(value, _REDACTED)
    return redacted


class SensitiveDataFilter(logging.Filter):
    """在日志进入控制台或文件前执行统一脱敏。"""

    def __init__(self, sensitive_values=None):
        """初始化敏感值集合；未传入时从账号和环境变量收集。"""
        super().__init__()
        self.sensitive_values = (
            _sensitive_values()
            if sensitive_values is None
            else set(sensitive_values)
        )

    def filter(self, record):
        """在日志输出前替换记录中的已知敏感值。"""
        message = record.getMessage()
        redacted = redact_sensitive_text(
            message,
            self.sensitive_values,
        )
        if redacted != message:
            record.msg = redacted
            record.args = ()
        return True


def setup_logging(log_dir="logs"):
    """配置全局日志；第三方 UI 请求日志保持 INFO 以上，防止输入泄漏。"""
    global _configured
    if _configured:
        return
    _configured = True

    root = logging.getLogger()
    root.setLevel(logging.DEBUG)
    sensitive_filter = SensitiveDataFilter()

    # 控制台：INFO+
    console = logging.StreamHandler()
    console.setLevel(logging.INFO)
    console.setFormatter(logging.Formatter(_CONSOLE_FMT, datefmt="%Y-%m-%d %H:%M:%S"))
    console.addFilter(sensitive_filter)
    root.addHandler(console)

    # 文件：项目日志 DEBUG+，会记录完整异常栈
    os.makedirs(log_dir, exist_ok=True)
    file_handler = RotatingFileHandler(
        os.path.join(log_dir, "task.log"),
        maxBytes=1_048_576,
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(logging.Formatter(_FILE_FMT, datefmt="%Y-%m-%d %H:%M:%S"))
    file_handler.addFilter(sensitive_filter)
    root.addHandler(file_handler)

    # uiautomator2 的 DEBUG 会记录 setText 等请求的完整参数。
    logging.getLogger("uiautomator2").setLevel(logging.INFO)
