"""通知策略：每日关键任务失败通知、周报和状态去重。"""
import logging
from datetime import datetime, time, timedelta
from typing import Any, Dict, Optional

from reporting.formatter import (
    build_failure_message,
    build_weekly_message,
    format_time,
)
from reporting.history import NotificationStateStore, RunHistoryStore
from utils.feishu_notifier import FeishuNotifier
from utils.run_result import CycleResult, RunStatus

logger = logging.getLogger(__name__)

_DAILY_REQUIRED_TASK = "听新闻"


class ReportingService:
    """负责历史落盘、每日异常通知和周报发送策略。"""

    def __init__(
        self,
        notifier=None,
        history: Optional[RunHistoryStore] = None,
        state: Optional[NotificationStateStore] = None,
        enabled: bool = True,
        weekly_enabled: bool = True,
        weekly_weekday: int = 0,
        weekly_time: str = "09:00",
    ):
        """初始化通知器、历史存储、状态存储和周报计划。"""
        self.notifier = notifier
        self.history = history or RunHistoryStore("logs/run_history.jsonl")
        self.state = state or NotificationStateStore(
            "logs/notification_state.json"
        )
        self.enabled = enabled
        self.weekly_enabled = weekly_enabled
        self.weekly_weekday = weekly_weekday
        self.weekly_time = self._parse_time(weekly_time)

    @staticmethod
    def _parse_time(value: str) -> time:
        """解析 HH:MM 周报时间，非法配置回退到 09:00。"""
        try:
            hour, minute = (int(part) for part in value.split(":", 1))
            return time(hour=hour, minute=minute)
        except (TypeError, ValueError):
            logger.warning("周报时间配置无效：%s，使用 09:00", value)
            return time(hour=9, minute=0)

    @property
    def can_notify(self) -> bool:
        """当前是否已启用通知并配置了通知器。"""
        return self.enabled and self.notifier is not None

    @staticmethod
    def _needs_daily_alert(account) -> bool:
        """判断账号是否因登录或听新闻失败需要每日告警。"""
        if account.login_status != RunStatus.SUCCESS:
            return True
        listen_task = next(
            (
                task
                for task in account.tasks
                if task.name == _DAILY_REQUIRED_TASK
            ),
            None,
        )
        return listen_task is None or listen_task.status != RunStatus.SUCCESS

    def after_cycle(self, cycle: CycleResult) -> None:
        """记录整轮结果，按需发送异常通知和到期周报。"""
        state = self.state.load()
        previous_run_id = state.get("last_cycle_run_id")
        if previous_run_id == cycle.run_id:
            return

        try:
            self.history.append(cycle)
        except Exception as exc:
            logger.error("写入执行历史失败：%s", exc)

        if self.can_notify:
            try:
                alert_accounts = [
                    account
                    for account in cycle.accounts
                    if self._needs_daily_alert(account)
                ]
                if alert_accounts or not cycle.accounts:
                    self.notifier.send_text(
                        build_failure_message(cycle, alert_accounts)
                    )
            except Exception as exc:
                logger.error("发送执行状态通知失败：%s", exc)

        if self.can_notify and self.weekly_enabled:
            self._maybe_send_weekly_report(cycle.finished_at, state)

        state["last_cycle_status"] = cycle.status
        state["last_cycle_run_id"] = cycle.run_id
        state["last_cycle_finished_at"] = cycle.finished_at.isoformat(
            timespec="seconds"
        )
        self.state.save(state)

    def _weekly_due(self, now: datetime) -> datetime:
        """计算当前时间之前最近一个应发送的周报周期。"""
        days_since = (now.weekday() - self.weekly_weekday) % 7
        due = datetime.combine(
            (now - timedelta(days=days_since)).date(),
            self.weekly_time,
        )
        if now < due:
            due -= timedelta(days=7)
        return due

    def _maybe_send_weekly_report(
        self,
        now: datetime,
        state: Dict[str, Any],
    ) -> bool:
        """满足周期条件且未发送过时发送周报，并更新状态。"""
        due = self._weekly_due(now)
        period_key = due.isoformat(timespec="minutes")
        if state.get("last_weekly_report_period") == period_key:
            return False

        start = due - timedelta(days=7)
        cycles = self.history.load_between(start, due)
        message = build_weekly_message(cycles, start, due)
        try:
            self.notifier.send_text(message)
        except Exception as exc:
            logger.error("发送任务周报失败：%s", exc)
            return False
        state["last_weekly_report_period"] = period_key
        state["last_weekly_report_sent_at"] = now.isoformat(timespec="seconds")
        return True

    def maybe_send_weekly_report(self, now: Optional[datetime] = None) -> bool:
        """检查并发送周报，成功发送时持久化去重状态。"""
        if not self.can_notify or not self.weekly_enabled:
            return False
        now = now or datetime.now()
        state = self.state.load()
        sent = self._maybe_send_weekly_report(now, state)
        if sent:
            self.state.save(state)
        return sent

    def notify_fatal_error(self, error: Exception) -> None:
        """发送脚本级致命异常通知，发送失败只记录日志。"""
        if not self.can_notify:
            return
        message = (
            "【大江任务脚本异常】\n"
            f"时间：{format_time(datetime.now())}\n"
            f"异常：{type(error).__name__}: {error}\n"
            "详细日志：logs/task.log"
        )
        try:
            self.notifier.send_text(message)
        except Exception as exc:
            logger.error("发送脚本异常通知失败：%s", exc)

    @classmethod
    def from_settings(cls) -> "ReportingService":
        """根据环境配置构造报告服务及飞书通知器。"""
        import config.settings as settings

        notifier = None
        if settings.FEISHU_NOTIFY_ENABLED:
            if settings.FEISHU_WEBHOOK:
                notifier = FeishuNotifier(
                    settings.FEISHU_WEBHOOK,
                    secret=settings.FEISHU_SECRET,
                    timeout=settings.FEISHU_TIMEOUT,
                    max_attempts=settings.FEISHU_MAX_ATTEMPTS,
                )
            else:
                logger.warning(
                    "未配置 FEISHU_WEBHOOK，任务结果只写入本地历史"
                )
        return cls(
            notifier=notifier,
            history=RunHistoryStore(settings.RUN_HISTORY_PATH),
            state=NotificationStateStore(settings.NOTIFICATION_STATE_PATH),
            enabled=settings.FEISHU_NOTIFY_ENABLED,
            weekly_enabled=settings.WEEKLY_REPORT_ENABLED,
            weekly_weekday=settings.WEEKLY_REPORT_WEEKDAY,
            weekly_time=settings.WEEKLY_REPORT_TIME,
        )
