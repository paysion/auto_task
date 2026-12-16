import argparse
import logging

import core.adb as adb
import core.mumu as mumu
import config.settings as settings
import utils.scheduler as scheduler
from utils.logger import setup_logging

logger = logging.getLogger(__name__)


def open_news_app() -> None:
    """启动大江新闻；失败时终止本轮，避免在模拟器桌面直接执行任务。"""
    component = f"{settings.DJ_NEWS_PACKAGE}/{settings.DJ_NEWS_ACTIVITY}"
    logger.info("正在打开大江新闻：%s", component)
    if not adb.open_app(component):
        raise RuntimeError("启动大江新闻失败")
    logger.info("大江新闻已启动")


def run_once(manage_emulator: bool = False) -> int:
    """执行一轮全部账号任务；可选托管 MuMu 的启动和关闭。"""
    reporting_service = scheduler.get_reporting_service()
    try:
        if manage_emulator:
            with mumu.emulator_session() as device:
                logger.info("MuMu 托管模式已就绪，当前设备：%s", device)
                open_news_app()
                scheduler.run_all_accounts(reporting_service=reporting_service)
        else:
            scheduler.run_all_accounts(reporting_service=reporting_service)
    except Exception as exc:
        logger.exception("一次性任务执行失败")
        reporting_service.notify_fatal_error(exc)
        return 1

    logger.info("一次性任务执行完毕")
    return 0


def _parse_args(argv=None):
    """解析一次性执行、模拟器托管和周报命令参数。"""
    parser = argparse.ArgumentParser(description="大江新闻自动化任务")
    parser.add_argument(
        "--once",
        action="store_true",
        help="只执行一轮后退出，不进入常驻定时循环",
    )
    parser.add_argument(
        "--manage-emulator",
        action="store_true",
        help="执行前启动或复用 MuMu，结束后关闭实例和主程序",
    )
    parser.add_argument(
        "--weekly-report",
        action="store_true",
        help="发送当前周期周报后退出",
    )
    return parser.parse_args(argv)


def main(argv=None) -> int:
    """初始化日志并按参数进入一次性、周报或常驻调度模式。"""
    setup_logging()
    args = _parse_args(argv)

    if args.weekly_report:
        scheduler.send_weekly_report()
        return 0

    if args.manage_emulator and not args.once:
        raise SystemExit("--manage-emulator 只能与 --once 一起使用")

    if args.once:
        return run_once(manage_emulator=args.manage_emulator)

    logger.info("自动化任务系统启动")

    reporting_service = scheduler.get_reporting_service()
    try:
        scheduler.run_all_accounts(reporting_service=reporting_service)
    except Exception as exc:
        logger.exception("启动任务执行失败")
        reporting_service.notify_fatal_error(exc)

    scheduler.run_daily()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
