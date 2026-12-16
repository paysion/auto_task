"""公共工具：安全重试执行。"""
from datetime import datetime
import logging

import core.adb as adb
import config.settings as settings
import utils.logger  # noqa: F401  注册 logger.success
from utils.run_result import RunStatus, TaskOutcome, TaskResult

logger = logging.getLogger(__name__)


class NonRetryableError(RuntimeError):
    """当前轮次重试也无法恢复的业务错误。"""


def _restart_app() -> None:
    """强制重启大江新闻，供任务重试前恢复页面状态。"""
    try:
        adb.close_app(settings.DJ_NEWS_PACKAGE)
        adb.open_app(
            f"{settings.DJ_NEWS_PACKAGE}/{settings.DJ_NEWS_ACTIVITY}"
        )
    except Exception as exc:
        logger.error("重启 App 失败：%s", exc)


def safe_run_result(task_fn, name: str, retries: int = 3) -> TaskResult:
    """执行任务并返回包含尝试次数、指标和错误的结果。"""
    started_at = datetime.now()
    last_error = ""

    for attempt in range(1, retries + 1):
        try:
            logger.info("执行 %s（第 %s 次）", name, attempt)
            outcome = task_fn()
            if isinstance(outcome, TaskOutcome):
                status = outcome.status
                metrics = outcome.metrics
                error = outcome.error
            else:
                status = RunStatus.SUCCESS if outcome else RunStatus.FAILED
                metrics = {}
                error = ""

            if status == RunStatus.SUCCESS:
                logger.success("%s 执行成功", name)
                return TaskResult(
                    name=name,
                    status=status,
                    attempts=attempt,
                    started_at=started_at,
                    finished_at=datetime.now(),
                    metrics=metrics,
                )

            if status == RunStatus.PARTIAL:
                message = error or f"{name} 部分完成"
                logger.warning("%s 部分完成：%s", name, message)
                return TaskResult(
                    name=name,
                    status=status,
                    attempts=attempt,
                    started_at=started_at,
                    finished_at=datetime.now(),
                    metrics=metrics,
                    error=error,
                )

            last_error = error or f"{name} 执行失败"
            logger.error("%s 执行失败：%s", name, last_error)
        except NonRetryableError as exc:
            logger.error("执行 %s 失败且不可重试：%s", name, exc)
            return TaskResult(
                name=name,
                status=RunStatus.FAILED,
                attempts=attempt,
                started_at=started_at,
                finished_at=datetime.now(),
                error=str(exc),
            )
        except Exception as exc:
            last_error = f"{type(exc).__name__}: {exc}"
            logger.exception("执行 %s 异常（第 %s 次）", name, attempt)

        if attempt < retries:
            _restart_app()

    logger.error("执行 %s 最终失败，跳过：%s", name, last_error)
    return TaskResult(
        name=name,
        status=RunStatus.FAILED,
        attempts=retries,
        started_at=started_at,
        finished_at=datetime.now(),
        error=last_error,
    )


def safe_run(task_fn, name, retries=3):
    """兼容原有调用方，返回任务是否完全成功。"""
    return safe_run_result(task_fn, name, retries=retries).is_success
