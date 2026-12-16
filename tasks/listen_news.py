"""底部新闻页的听新闻任务。"""
import logging
import re
import time

import core.uia as uia
import config.selectors as selectors
from config.requirements import (
    LISTEN_GRACE_SECONDS,
    LISTEN_POLL_SECONDS,
    LISTEN_STALL_LIMIT,
    LISTEN_TARGET_MINUTES,
    LISTEN_ZERO_PROGRESS_RECOVERY_LIMIT,
)
from tasks.navigation import goto_bottom_tab
from utils.run_result import TaskOutcome

logger = logging.getLogger(__name__)


def _listen_status():
    """读取播放页的 '已听 X 分钟'，返回 (status, remain, minutes)。"""
    text = uia.text_of(selectors.ID_LISTEN_PLAYTIME)
    match = re.search(r"已听\s*(\d+)\s*分钟", text or "")
    if not match:
        return "unknown", None, None
    minutes = int(match.group(1))
    logger.info("已听 %s 分钟", minutes)
    if minutes >= LISTEN_TARGET_MINUTES:
        return "done", None, minutes
    return "ing", LISTEN_TARGET_MINUTES - minutes, minutes


def _read_listen_status_with_retry(attempts=3, interval=2):
    """短暂重试读取进度，避免页面刚打开时误判为未知。"""
    last = ("unknown", None, None)
    for attempt in range(1, attempts + 1):
        last = _listen_status()
        if last[0] != "unknown":
            return last
        if attempt < attempts:
            logger.info("未识别到收听进度，%s 秒后重试", interval)
            time.sleep(interval)
    return last


def _listen_partial_outcome(minutes, error):
    """根据已听分钟数生成部分完成或失败结果。"""
    value = minutes if minutes is not None else 0
    metrics = {"minutes": value, "target": LISTEN_TARGET_MINUTES}
    if value > 0:
        logger.error(error)
        return TaskOutcome.partial(metrics, error)
    logger.error(error)
    return TaskOutcome.failed(error, metrics)


def _recover_listen_playback() -> bool:
    """进度停滞时检查播放器并尝试恢复播放。"""
    if not uia.exists(rid=selectors.ID_LISTEN_DIALOG, timeout=5):
        logger.error("听新闻播放页已消失")
        return False

    toggle_text = uia.text_of(selectors.ID_LISTEN_TOGGLE_TEXT)
    if toggle_text == "播放":
        logger.warning("听新闻处于暂停状态，尝试恢复播放")
        if not uia.tap("播放按钮", rid=selectors.ID_LISTEN_TOGGLE):
            return False
        time.sleep(5)
        return True

    if toggle_text != "暂停":
        logger.error("听新闻播放状态异常：%s", toggle_text)
        return False

    logger.warning("听新闻进度未增长，尝试暂停后重新播放")
    if not uia.tap("暂停听新闻", rid=selectors.ID_LISTEN_TOGGLE):
        return False
    time.sleep(1)
    if not uia.tap("重新播放听新闻", rid=selectors.ID_LISTEN_TOGGLE):
        return False
    time.sleep(5)
    return True


def _wait_for_listen_completion(initial_minutes, max_wait_seconds=None):
    """轮询收听进度，发现停滞时恢复播放，超过截止时间提前返回。"""
    last_minutes = initial_minutes if initial_minutes is not None else 0
    if max_wait_seconds is None:
        remaining_seconds = max(
            0,
            (LISTEN_TARGET_MINUTES - last_minutes) * 60,
        )
        max_wait_seconds = remaining_seconds + LISTEN_GRACE_SECONDS

    deadline = time.monotonic() + max_wait_seconds
    stalled_polls = 0
    unknown_polls = 0
    zero_progress_recoveries = 0

    while time.monotonic() < deadline:
        now = time.monotonic()
        sleep_seconds = min(LISTEN_POLL_SECONDS, max(1, deadline - now))
        time.sleep(sleep_seconds)

        if not uia.exists(rid=selectors.ID_LISTEN_DIALOG, timeout=5):
            return _listen_partial_outcome(
                last_minutes,
                f"听新闻播放页意外消失（已听 {last_minutes}/{LISTEN_TARGET_MINUTES} 分钟）",
            )

        status, remain, minutes = _listen_status()
        if status == "done":
            logger.success("听新闻任务确认完成，返回主界面")
            uia.tap("关闭听新闻弹层", rid=selectors.ID_LISTEN_CLOSE)
            return TaskOutcome.success(
                {
                    "minutes": minutes if minutes is not None else LISTEN_TARGET_MINUTES,
                    "target": LISTEN_TARGET_MINUTES,
                }
            )

        if status == "unknown":
            unknown_polls += 1
            if unknown_polls >= 3:
                return _listen_partial_outcome(
                    last_minutes,
                    "连续多次未识别到听新闻进度",
                )
            continue

        unknown_polls = 0
        if minutes is not None and minutes > last_minutes:
            last_minutes = minutes
            stalled_polls = 0
            zero_progress_recoveries = 0
        else:
            stalled_polls += 1

        if stalled_polls >= LISTEN_STALL_LIMIT:
            if (
                last_minutes == 0
                and zero_progress_recoveries
                >= LISTEN_ZERO_PROGRESS_RECOVERY_LIMIT
            ):
                return _listen_partial_outcome(
                    last_minutes,
                    (
                        "听新闻零进度恢复后仍无进展"
                        f"（{last_minutes}/{LISTEN_TARGET_MINUTES} 分钟）"
                    ),
                )
            if not _recover_listen_playback():
                return _listen_partial_outcome(
                    last_minutes,
                    f"听新闻进度停滞且恢复播放失败（{last_minutes}/{LISTEN_TARGET_MINUTES} 分钟）",
                )
            stalled_polls = 0
            if last_minutes == 0:
                zero_progress_recoveries += 1
                logger.warning(
                    "听新闻仍为 0 分钟，将在下一次 %s 秒轮询时复核",
                    LISTEN_POLL_SECONDS,
                )

    return _listen_partial_outcome(
        last_minutes,
        f"听新闻等待超时（{last_minutes}/{LISTEN_TARGET_MINUTES} 分钟）",
    )


def task_listen_news():
    """听新闻任务：打开播放弹层并轮询进度直到听满 60 分钟。"""
    logger.info("开始执行【听新闻】任务")

    if not goto_bottom_tab("新闻"):
        logger.error("无法进入新闻页面")
        return TaskOutcome.failed("无法进入新闻页面")

    if not uia.exists(rid=selectors.ID_LISTEN_BAR):
        logger.error("新闻页没有「听新闻」条，请检查账号状态")
        return TaskOutcome.failed("新闻页没有「听新闻」条")
    if not uia.tap("底部「听新闻」条", rid=selectors.ID_LISTEN_BAR):
        return TaskOutcome.failed("无法打开听新闻播放页")
    time.sleep(2)
    if not uia.exists(rid=selectors.ID_LISTEN_DIALOG):
        logger.error("未能进入听新闻播放页")
        return TaskOutcome.failed("未能进入听新闻播放页")

    status, remain, minutes = _read_listen_status_with_retry()
    if status == "done":
        logger.success("听新闻任务已完成，返回主界面")
        uia.tap("关闭听新闻弹层", rid=selectors.ID_LISTEN_CLOSE)
        return TaskOutcome.success(
            {"minutes": minutes if minutes is not None else LISTEN_TARGET_MINUTES,
             "target": LISTEN_TARGET_MINUTES}
        )

    if status == "unknown":
        return TaskOutcome.failed(
            "未识别到听新闻分钟数",
            {"minutes": 0, "target": LISTEN_TARGET_MINUTES},
        )

    toggle_text = uia.text_of(selectors.ID_LISTEN_TOGGLE_TEXT)
    if toggle_text == "播放":
        logger.info("当前是暂停态，点击开始播放")
        if not uia.tap("播放按钮", rid=selectors.ID_LISTEN_TOGGLE):
            return _listen_partial_outcome(minutes, "无法恢复听新闻播放")
        time.sleep(3)
    elif toggle_text != "暂停":
        logger.warning("听新闻播放状态未知：%s", toggle_text)

    return _wait_for_listen_completion(minutes)
