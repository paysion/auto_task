"""App 页面公共导航。"""
import logging
import time

import core.uia as uia
import config.selectors as selectors

logger = logging.getLogger(__name__)


def goto_bottom_tab(text: str) -> bool:
    """切到底部指定 tab，失败时逐层返回并重启 App。"""
    for attempt in range(3):
        uia.dismiss_unlogin_prompt()
        if uia.tap(f"底部「{text}」tab", rid=selectors.ID_BOTTOM_TAB_TEXT, text=text):
            time.sleep(1.5)
            return True
        logger.info("找不到底部导航，按返回键后重试（第 %s 次）", attempt + 1)
        uia.press_back()
        time.sleep(2)
    logger.warning("仍找不到底部导航，重启 App")
    uia.device().app_start(selectors.DJ_NEWS_PACKAGE)
    time.sleep(8)
    uia.dismiss_unlogin_prompt()
    if not uia.tap(f"底部「{text}」tab", rid=selectors.ID_BOTTOM_TAB_TEXT, text=text):
        return False
    time.sleep(1.5)
    return True


def goto_sub_tab(text: str) -> bool:
    """切到当前页的子 tab。"""
    if not uia.tap(f"「{text}」子 tab", rid=selectors.ID_SUB_TAB, text=text):
        return False
    time.sleep(1.5)
    return True
