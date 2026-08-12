"""公共工具：安全重试执行。"""
import logging

import core.adb as adb
import config.settings as settings

logger = logging.getLogger(__name__)


def safe_run(task_fn, name, retries=3):
    """执行任务函数，失败时重启 App 重试，最多 retries 次。

    :param task_fn: 待执行的无参函数
    :param name: 任务名称（用于日志）
    :param retries: 最大尝试次数
    :return: 是否成功
    """
    for i in range(retries):
        try:
            logger.info("执行 %s（第 %s 次）", name, i + 1)
            success = task_fn()
            if success:
                logger.success("%s 执行成功", name)
                return True
            logger.error("%s 执行失败，重启 App 后重试", name)
            adb.close_app(settings.DJ_NEWS_PACKAGE)
            adb.open_app(f"{settings.DJ_NEWS_PACKAGE}/{settings.DJ_NEWS_ACTIVITY}")
        except Exception as e:
            logger.error("执行 %s 异常：%s", name, e)
            adb.close_app(settings.DJ_NEWS_PACKAGE)
            adb.open_app(f"{settings.DJ_NEWS_PACKAGE}/{settings.DJ_NEWS_ACTIVITY}")
    logger.error("执行 %s 最终失败，跳过", name)
    return False
