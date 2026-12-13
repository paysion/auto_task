"""新闻阅读与评论任务（当前默认停用，保留供后续启用）。"""
import logging
import re
import time

import core.adb as adb
import core.comment as comment
import core.ocr as ocr
import core.uia as uia
import config.selectors as selectors
import utils.image_utils as image_utils
from tasks.navigation import goto_bottom_tab, goto_sub_tab

logger = logging.getLogger(__name__)


def _pick_news_item(watched) -> str:
    """从新闻列表挑一条没看过的新闻，点进详情并返回标题。失败返回空串。

    不同子 tab 的条目 id 不同：「推荐」用 tv_title，「24小时」用 title
    （日期列「18日」也是 title，需滤掉）。列表需要滚动加载：可见条目都
    看过就上滑再找。
    """
    for _ in range(3):
        for rid in (selectors.ID_VIDEO_TITLE, selectors.ID_NEWS_ITEM_TITLE):
            titles = [t for t in uia.texts_of(rid)
                      if t and not re.match(r"^\d+日$", t)]
            fresh = next((t for t in titles if t not in watched), None)
            if fresh is not None:
                if uia.tap(f"新闻「{fresh[:20]}…」", rid=rid, text=fresh):
                    return fresh
        logger.info("当前可见新闻都已看过，上滑加载更多")
        uia.swipe_up()
    return ""


def _comment_current_news(text: str) -> bool:
    """在当前新闻详情页发表评论：发表评论 → 输入 → 发送。

    中文输入走无障碍 set_text（输入法通道在本环境不可用）。
    """
    if not uia.tap("「发表评论」按钮", rid=selectors.ID_COMMENT_BOX):
        return False
    time.sleep(2)
    if not uia.set_text(selectors.ID_COMMENT_INPUT, text, "评论输入框"):
        return False
    if not uia.tap("「发送」按钮", rid=selectors.ID_COMMENT_SEND):
        return False
    time.sleep(1)
    return True


def task_watch_news(count=7, sub_tab="24小时"):
    """看新闻任务：新闻页子 tab → 逐条点开新闻 → 生成并发表评论。

    定位全部走 resource-id / text，替代原来的「新闻 tab 模板匹配 +
    (380,175) 子 tab + y=509+i*99 固定坐标 + (100,1560)/(820,1490) 评论坐标」。
    说明：原 (380,175) 实际落在「赣超」区域，注释写的「热榜」对不上 UI，
    这里默认选「24小时」子 tab，可用 sub_tab 参数调整。
    """
    logger.info("开始执行【看新闻】任务")

    if not goto_bottom_tab("新闻"):
        logger.error("无法进入新闻页面")
        return False
    if not goto_sub_tab(sub_tab):
        logger.error("无法切到「%s」子 tab", sub_tab)
        return False

    watched = []
    for i in range(1, count + 1):
        title = _pick_news_item(watched)
        if not title:
            logger.error("第 %s/%s 个：找不到可看的新闻，任务中断", i, count)
            break
        watched.append(title)
        logger.info("正在观看第 %s/%s 个新闻：%s", i, count, title)

        time.sleep(2)
        if not uia.exists(rid=selectors.ID_COMMENT_BOX):
            logger.error("未进入新闻详情页，跳过")
            uia.press_back()
            continue

        # 生成评论（正文在 WebView 里，u2 读不到，仍走 OCR + DeepSeek）
        image = adb.screencap()
        image_bytes = image_utils.encode_png(image)
        res_ocr = ocr.ocr_image(image_bytes)
        res_comment = comment.gen_comment(res_ocr)
        if res_comment == "unknown":
            logger.error("调用deepseek评论生成失败")
            uia.tap("详情页返回", rid=selectors.ID_NEWS_BACK)
            continue

        # 滑动观看新闻正文
        for _ in range(4):
            adb.human_swipe()

        if not _comment_current_news(res_comment):
            logger.warning("第 %s/%s 个新闻评论失败，跳过", i, count)

        # 回到新闻列表
        uia.tap("详情页返回", rid=selectors.ID_NEWS_BACK)
        time.sleep(2)

    logger.success("看新闻任务结束，共观看 %s/%s 个新闻", len(watched), count)
    return len(watched) > 0
