"""视频页的看直播任务（当前默认停用，保留供后续启用）。"""
import logging
import time

import core.uia as uia
import config.selectors as selectors
from tasks.navigation import goto_bottom_tab, goto_sub_tab

logger = logging.getLogger(__name__)


def _tap_live_card(max_attempts=3) -> bool:
    """找到可看的直播卡片点进去：优先「正在直播」，其次「直播回顾」，
    跳过未开播的「直播预告」；当前页没有就上滑再找。"""
    for attempt in range(1, max_attempts + 1):
        logger.info("第 %s 次查找直播卡片...", attempt)
        tags = uia.texts_of(selectors.ID_LIVE_TAG)
        candidates = [t for t in tags if t and "预告" not in t]
        if candidates:
            prefer = "正在直播" if "正在直播" in candidates else candidates[0]
            btns = list(uia.device()(resourceId=selectors.ID_LIVE_PLAY))
            idx = tags.index(prefer)
            if idx < len(btns):
                return uia.tap_element(btns[idx], prefer)
        if attempt < max_attempts:
            logger.info("当前页没有可看的直播，上滑继续找")
            uia.swipe_up()
    logger.error("连续尝试均失败，未找到任何直播卡片！")
    return False


def task_watch_living_video(watch_seconds=1860):
    """看直播任务：视频页「直播」子 tab → 点可看的直播卡片，观看 30 分钟。

    定位全部走 resource-id / text，替代原来的「视频 tab 模板匹配 +
    (310,85) 直播按钮 + 直播按钮模板匹配 + (857,98) 退出」。
    """
    logger.info("开始执行【看直播】任务")

    if not goto_bottom_tab("视频"):
        logger.error("无法进入视频页面")
        return False
    if not goto_sub_tab("直播"):
        logger.error("无法切到「直播」子 tab")
        return False

    if not _tap_live_card():
        return False
    time.sleep(3)
    if not uia.exists(rid=selectors.ID_LIVE_PLAYER):
        logger.error("未能进入直播播放页")
        return False

    logger.info("正在观看：%s（%s 秒）", uia.text_of(selectors.ID_LIVE_TITLE), watch_seconds)
    time.sleep(watch_seconds)

    uia.tap("退出直播", rid=selectors.ID_LISTEN_CLOSE)
    logger.success("看直播任务结束")
    return True
