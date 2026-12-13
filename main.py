import logging

import utils.scheduler as scheduler
from utils.logger import setup_logging

logger = logging.getLogger(__name__)


def main():
    setup_logging()
    logger.info("自动化任务系统启动")

    reporting_service = scheduler.get_reporting_service()
    try:
        scheduler.run_all_accounts(reporting_service=reporting_service)
    except Exception as exc:
        logger.exception("启动任务执行失败")
        reporting_service.notify_fatal_error(exc)

    scheduler.run_daily()


if __name__ == "__main__":
    main()
