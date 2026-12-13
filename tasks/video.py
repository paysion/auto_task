"""视频页的看视频和去分享任务。"""
import logging
import time

import core.adb as adb
import core.uia as uia
import config.selectors as selectors
from config.requirements import (
    VIDEO_MAX_ATTEMPTS,
    VIDEO_SHARE_RETRY_TIMES,
    VIDEO_SHARE_TARGET,
    VIDEO_WATCH_SECONDS,
    VIDEO_WATCH_TARGET,
)
from tasks.navigation import goto_bottom_tab, goto_sub_tab
from utils.run_result import RunStatus, TaskOutcome

logger = logging.getLogger(__name__)


def _goto_hot_videos() -> bool:
    """切到底部「视频」tab，再切到「热点」子 tab"""
    if not goto_bottom_tab("视频"):
        return False
    return goto_sub_tab("热点")


def _pick_card(last_title):
    """挑一张可播的卡片：取基本完整显示、且不是刚播过的那个。

    列表滚动后被回收的节点会残留在顶部（高度明显偏小），其子控件文本还可能
    是上一个条目的，必须按高度剔除，否则会读到时长串位的脏数据。
    """
    cards = uia.list_items(
        selectors.ID_VIDEO_CARD,
        {"title": selectors.ID_VIDEO_TITLE},
        timeout=5,
    )
    cards = [c for c in cards if c["title"]]
    if not cards:
        return None
    tallest = max(c["height"] for c in cards)
    usable = [c for c in cards if c["height"] >= tallest * 0.6]
    return next((c for c in usable if c["title"] != last_title), usable[0] if usable else None)


def _ensure_playing(timeout=10) -> bool:
    """确认内嵌视频进度在推进，必要时补点一次播放器。"""
    first = uia.attr_of(selectors.ID_PLAYER_PROGRESS, "contentDescription")
    if not first:
        # 当前竖屏全屏播放器不暴露进度节点，以全屏容器存在作为播放信号。
        return True

    deadline = time.time() + timeout
    while time.time() < deadline:
        time.sleep(2)
        pos = uia.attr_of(selectors.ID_PLAYER_PROGRESS, "contentDescription")
        if pos and pos != first:
            return True

    logger.info("进度未推进（停在 %s），补点一次播放器", first)
    if not uia.tap_ratio(
        "内嵌播放器",
        rid=selectors.ID_PLAYER_VIEW,
        x_ratio=0.2,
        y_ratio=0.75,
    ):
        return False
    time.sleep(3)
    pos = uia.attr_of(selectors.ID_PLAYER_PROGRESS, "contentDescription")
    return bool(pos and pos != first)


def _enter_fullscreen() -> str:
    """从热点列表进入全屏播放器，返回当前视频标题。"""
    card = _pick_card(None)
    if card is None:
        logger.error("热点列表里没找到可播的视频卡片")
        return ""
    if not uia.tap_element(card["element"], card["title"]):
        return ""
    time.sleep(2)

    # 当前版本点击播放器中心会命中 Qzone 浮层，使用左下相对位置进入全屏。
    if uia.tap_ratio(
        "内嵌播放器（进全屏）",
        rid=selectors.ID_PLAYER_VIEW,
        x_ratio=0.2,
        y_ratio=0.75,
    ):
        time.sleep(2)
        if uia.exists(rid=selectors.ID_FULLSCREEN_PLAYER):
            return uia.text_of(selectors.ID_VIDEO_TITLE)

    if not _ensure_playing():
        logger.error("视频进度未推进，放弃当前视频")
        return ""
    if not uia.tap_ratio(
        "再次尝试进入全屏",
        rid=selectors.ID_PLAYER_VIEW,
        x_ratio=0.2,
        y_ratio=0.75,
    ):
        return ""
    time.sleep(2)
    if not uia.exists(rid=selectors.ID_FULLSCREEN_PLAYER):
        logger.error("未能进入全屏播放器")
        return ""
    return uia.text_of(selectors.ID_VIDEO_TITLE)

def _clipboard_candidates():
    """依次读取 PC 和设备剪贴板，兼容 MuMu 剪贴板偶发不可用。"""
    values = []
    try:
        values.append(adb.get_clipboard())
    except Exception as exc:
        logger.warning("读取 PC 剪贴板失败：%s", exc)
    try:
        values.append(uia.device().clipboard or "")
    except Exception as exc:
        logger.warning("读取设备剪贴板失败：%s", exc)
    return values


def _ensure_fullscreen_playing(timeout=10) -> bool:
    """确认全屏视频进度在推进，必要时点击播放器恢复。"""
    if not uia.exists(rid=selectors.ID_FULLSCREEN_PLAYER, timeout=3):
        logger.warning("当前不在全屏播放器，尝试返回")
        uia.press_back()
        time.sleep(2)
    if not uia.exists(rid=selectors.ID_FULLSCREEN_PLAYER, timeout=3):
        return False

    first = uia.attr_of(selectors.ID_PLAYER_PROGRESS, "contentDescription")
    deadline = time.time() + timeout
    while time.time() < deadline:
        time.sleep(2)
        pos = uia.attr_of(selectors.ID_PLAYER_PROGRESS, "contentDescription")
        if pos and pos != first:
            return True

    logger.info("全屏进度未推进（停在 %s），点击播放器恢复播放", first)
    if not uia.tap("全屏播放器", rid=selectors.ID_FULLSCREEN_PLAYER):
        return False
    time.sleep(3)
    pos = uia.attr_of(selectors.ID_PLAYER_PROGRESS, "contentDescription")
    return bool(pos and pos != first)


def _ensure_watch_screen():
    """分享后恢复到全屏视频页，确保后续 30 秒观看能在正确页面完成。"""
    if uia.exists(rid=selectors.ID_FULLSCREEN_PLAYER):
        return True
    logger.warning("当前不在全屏播放器，尝试重新进入视频页")
    if not _goto_hot_videos():
        return False
    return bool(_enter_fullscreen())


def _share_current_video(previous_url=""):
    """分享当前视频，返回 (是否成功, 链接, 错误摘要)。"""
    baseline_urls = {
        value for value in _clipboard_candidates()
        if value and value.startswith("https://dj.jxnews.com.cn/")
    }
    if not uia.tap("分享按钮", rid=selectors.ID_SHARE):
        return False, "", "未找到分享按钮"
    time.sleep(1)
    if not uia.tap("复制链接", rid=selectors.ID_SHARE_ITEM, text="复制链接"):
        uia.tap("取消分享面板", rid=selectors.ID_SHARE_CANCEL)
        return False, "", "未找到复制链接按钮"

    url = ""
    for _ in range(4):
        time.sleep(0.5)
        for candidate in _clipboard_candidates():
            if (
                candidate
                and candidate.startswith("https://dj.jxnews.com.cn/")
                and candidate != previous_url
                and candidate not in baseline_urls
            ):
                url = candidate
                break
        if url:
            break

    if not url:
        uia.tap("取消分享面板", rid=selectors.ID_SHARE_CANCEL)
        return False, "", "未读取到新的分享链接"

    logger.info("分享链接获取成功")
    adb.open_url(url)
    uia.press_back()
    time.sleep(2)
    if uia.current_package() != selectors.DJ_NEWS_PACKAGE:
        logger.warning("打开链接后未回到 App，重新拉起")
        uia.device().app_start(selectors.DJ_NEWS_PACKAGE)
        time.sleep(5)
    if not uia.exists(rid=selectors.ID_FULLSCREEN_PLAYER):
        logger.warning("分享后不在全屏播放器，尝试返回")
        uia.press_back()
        time.sleep(2)
    return True, url, ""


def _go_next_video(current_title):
    """尝试上下滑切换视频，并用标题变化确认切换成功。"""
    for gesture_name, gesture in (
        ("上滑", uia.swipe_up),
        ("下滑", uia.swipe_down),
    ):
        gesture()
        time.sleep(2)
        next_title = uia.text_of(selectors.ID_VIDEO_TITLE)
        if next_title and next_title != current_title:
            logger.info("%s切换视频成功", gesture_name)
            return next_title
        logger.warning("%s后视频标题未变化", gesture_name)
    return ""


def _video_outcome(watched, shared, watch_target, share_target, last_share_error=""):
    metrics = {
        "watched": watched,
        "watch_target": watch_target,
        "shared": shared,
        "share_target": share_target,
    }
    error = "未达到每日积分任务目标"
    if last_share_error:
        error += f"；最近分享错误：{last_share_error}"
    if watched >= watch_target and shared >= share_target:
        return TaskOutcome.success(metrics)
    if watched > 0 or shared > 0:
        return TaskOutcome.partial(metrics, error)
    return TaskOutcome.failed(error, metrics)


def task_watch_video(
    watch_target=VIDEO_WATCH_TARGET,
    share_target=VIDEO_SHARE_TARGET,
    max_attempts=VIDEO_MAX_ATTEMPTS,
):
    """观看视频并分享稿件，分别满足看视频和去分享的每日要求。"""
    logger.info(
        "开始执行【看视频/去分享】任务：观看 %s 个，分享 %s 次，最多尝试 %s 轮",
        watch_target,
        share_target,
        max_attempts,
    )
    if uia.exists(rid=selectors.ID_FULLSCREEN_PLAYER):
        title = uia.text_of(selectors.ID_VIDEO_TITLE)
        logger.info("已经在全屏视频页，直接开始任务")
    else:
        if not _goto_hot_videos():
            logger.error("无法进入视频页「热点」，请检查 App 当前状态")
            return TaskOutcome.failed("无法进入视频页「热点」")
        title = _enter_fullscreen()
    if not title:
        logger.error("无法进入全屏播放器")
        return TaskOutcome.failed("无法进入全屏播放器")

    watched = 0
    shared = 0
    last_shared_url = ""
    last_share_error = ""
    attempts = 0

    while (
        watched < watch_target or shared < share_target
    ) and attempts < max_attempts:
        attempts += 1
        if not uia.exists(rid=selectors.ID_FULLSCREEN_PLAYER):
            logger.warning("不在全屏播放器，尝试重新进入")
            title = _enter_fullscreen()
            if not title:
                logger.error("重新进入全屏播放器失败，任务中断")
                break

        logger.info(
            "第 %s 轮：观看 %s/%s，分享 %s/%s，当前视频：%s",
            attempts,
            watched,
            watch_target,
            shared,
            share_target,
            title,
        )

        if shared < share_target:
            share_ok = False
            for share_attempt in range(1, VIDEO_SHARE_RETRY_TIMES + 1):
                share_ok, url, last_share_error = _share_current_video(last_shared_url)
                if share_ok:
                    shared += 1
                    last_shared_url = url
                    break
                logger.warning(
                    "第 %s 轮分享失败（第 %s/%s 次）：%s",
                    attempts,
                    share_attempt,
                    VIDEO_SHARE_RETRY_TIMES,
                    last_share_error,
                )
                if share_attempt < VIDEO_SHARE_RETRY_TIMES:
                    time.sleep(1)

        if not _ensure_fullscreen_playing():
            if not _ensure_watch_screen():
                logger.warning("分享后无法恢复全屏视频，当前轮不计入观看")
                continue

        if watched < watch_target:
            # 当前全屏播放器不提供可靠完成信号，按产品要求在正确页面停留 30 秒。
            time.sleep(VIDEO_WATCH_SECONDS)
            if not uia.exists(rid=selectors.ID_FULLSCREEN_PLAYER):
                logger.warning("观看 30 秒后不在全屏播放器，当前轮不计入观看")
                continue
            watched += 1

        if watched < watch_target or shared < share_target:
            next_title = _go_next_video(title)
            if next_title:
                title = next_title
            else:
                logger.warning("上下滑均未切换视频，尝试重新进入全屏")
                title = _enter_fullscreen()
                if not title:
                    break

    uia.tap("退出全屏", rid=selectors.ID_FULLSCREEN_BACK)
    outcome = _video_outcome(
        watched,
        shared,
        watch_target,
        share_target,
        last_share_error,
    )
    if outcome.status == RunStatus.SUCCESS:
        logger.success(
            "看视频/去分享任务完成：观看 %s/%s，分享 %s/%s",
            watched,
            watch_target,
            shared,
            share_target,
        )
    else:
        logger.error("看视频/去分享任务未完全完成：%s", outcome.error)
    return outcome
