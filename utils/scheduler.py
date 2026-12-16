"""账号任务编排、执行结果汇总与定时调度。"""
from datetime import datetime
from typing import List
import logging
import time
import uuid

import schedule

import tasks.runner as task_runner
import config.accounts as accounts
import config.settings as settings
import utils.account_switcher as account_switcher
from reporting.formatter import format_task_result, status_label
from reporting.service import ReportingService
from utils.run_result import (
    AccountResult,
    CycleResult,
    RunStatus,
    TaskResult,
    account_display_name,
    account_key,
)

logger = logging.getLogger(__name__)

_reporting_service = None


def get_reporting_service() -> ReportingService:
    """获取进程内复用的报告服务实例。"""
    global _reporting_service
    if _reporting_service is None:
        _reporting_service = ReportingService.from_settings()
    return _reporting_service


def _new_run_id() -> str:
    """生成包含时间和随机后缀的单轮执行标识。"""
    timestamp = datetime.now().strftime("%Y%m%dT%H%M%S")
    return f"{timestamp}-{uuid.uuid4().hex[:8]}"


def _failed_task(name: str, error: str) -> TaskResult:
    """为缺失结果的任务构造失败记录。"""
    now = datetime.now()
    return TaskResult(
        name=name,
        status=RunStatus.FAILED,
        attempts=0,
        started_at=now,
        finished_at=now,
        error=error,
    )


def _normalize_tasks(tasks, account_error: str = "") -> List[TaskResult]:
    """确保看视频和听新闻都有结果，缺失项按账号错误补齐。"""
    reason = account_error or "任务未返回执行结果"
    task_list = list(tasks or [])
    by_name = {item.name: item for item in task_list}
    normalized = []
    for name in ("看视频", "听新闻"):
        normalized.append(by_name.get(name) or _failed_task(name, reason))
    return normalized


def run_all_accounts(reporting_service=None) -> CycleResult:
    """按账号顺序执行全部任务，并记录每个账号的独立结果。"""
    cycle = CycleResult(run_id=_new_run_id())
    logger.info("[Scheduler] 开始执行所有账号任务：run_id=%s", cycle.run_id)

    for account in accounts.ACCOUNTS:
        display_name = account_display_name(account)
        started_at = datetime.now()
        login_status = RunStatus.FAILED
        tasks = []
        account_error = ""

        logger.info("[Scheduler] 开始执行账号 %s", display_name)
        try:
            switch_result = account_switcher.switch_to_account(account)
            if switch_result:
                login_status = RunStatus.SUCCESS
                tasks = _normalize_tasks(task_runner.run_tasks(account))
            else:
                account_error = str(
                    getattr(switch_result, "error", "") or ""
                ).strip()
                account_error = (
                    account_error or "登录失败，后续任务未执行"
                )
                logger.error("账号 %s 登录失败，跳过", display_name)
        except Exception as exc:
            account_error = f"{type(exc).__name__}: {exc}"
            logger.exception("账号 %s 执行异常", display_name)

        if login_status != RunStatus.SUCCESS:
            tasks = [
                TaskResult.skipped("看视频", account_error or "登录失败"),
                TaskResult.skipped("听新闻", account_error or "登录失败"),
            ]

        account_result = AccountResult(
            account_key=account_key(account.get("username", "")),
            display_name=display_name,
            login_status=login_status,
            tasks=tasks,
            feishu_open_id=str(
                account.get("feishu_open_id", "") or ""
            ).strip(),
            started_at=started_at,
            finished_at=datetime.now(),
            error=account_error,
        )
        cycle.accounts.append(account_result)

        task_summary = "；".join(
            format_task_result(task, include_attempts=True)
            for task in account_result.tasks
        )
        account_log = (
            logger.info if account_result.is_success else logger.warning
        )
        account_log(
            "[Scheduler] 账号 %s 执行结果：%s；登录：%s；%s",
            display_name,
            status_label(account_result.status),
            status_label(account_result.login_status),
            task_summary,
        )

    cycle.finish()
    logger.info(
        (
            "[Scheduler] 所有账号任务执行完毕：%s 个成功，"
            "%s 个部分完成，%s 个失败；run_id=%s"
        ),
        cycle.accounts_succeeded,
        cycle.accounts_partial,
        cycle.accounts_failed,
        cycle.run_id,
    )

    service = reporting_service or get_reporting_service()
    try:
        service.after_cycle(cycle)
    except Exception as exc:
        logger.error("记录任务结果或发送通知失败：%s", exc)
    return cycle


def send_weekly_report() -> bool:
    """按当前历史生成并发送周报，异常时返回 False。"""
    try:
        return get_reporting_service().maybe_send_weekly_report()
    except Exception as exc:
        logger.error("生成周报失败：%s", exc)
        return False


def run_daily():
    """每天定时执行账号任务，并在每周一发送账号级周报。"""
    schedule.every().day.at(settings.DAILY_RUN_TIME).do(run_all_accounts)
    schedule.every().monday.at(settings.WEEKLY_REPORT_TIME).do(send_weekly_report)

    logger.info(
        "每日计划任务已启动：每天 %s 执行，每周一 %s 发送周报",
        settings.DAILY_RUN_TIME,
        settings.WEEKLY_REPORT_TIME,
    )
    try:
        while True:
            schedule.run_pending()
            time.sleep(1)
    except KeyboardInterrupt:
        logger.info("收到退出信号，定时任务已停止")
