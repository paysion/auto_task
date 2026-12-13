"""单账号任务编排。"""
import logging
import time

from tasks.listen_news import task_listen_news
from tasks.points import attach_task_status_metrics, read_daily_task_statuses
from tasks.video import task_watch_video
from utils.common import safe_run_result
from utils.run_result import account_display_name

logger = logging.getLogger(__name__)


def run_tasks(account):
    """执行指定账号的看视频、听新闻，并核对积分任务页面。"""
    display_name = account_display_name(account)
    logger.info("开始执行每日积分任务，当前账号为 %s", display_name)

    results = [safe_run_result(task_watch_video, "看视频")]
    time.sleep(10)

    results.append(safe_run_result(task_listen_news, "听新闻"))
    time.sleep(5)

    statuses = read_daily_task_statuses()
    attach_task_status_metrics(results, statuses)

    logger.info("账号 %s 的积分任务执行结束", display_name)
    return results
