"""报告模块兼容入口。

实际实现已拆分到 reporting/formatter.py、reporting/history.py、
reporting/service.py，保留本文件用于兼容旧导入。
"""
from reporting.formatter import (
    build_failure_message,
    build_recovery_message,
    build_weekly_message,
)
from reporting.history import NotificationStateStore, RunHistoryStore
from reporting.service import ReportingService

__all__ = [
    "ReportingService",
    "RunHistoryStore",
    "NotificationStateStore",
    "build_failure_message",
    "build_recovery_message",
    "build_weekly_message",
]
