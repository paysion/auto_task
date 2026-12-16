"""读取积分任务页面，判断每日任务完成情况。"""
import logging
import re
import time
import xml.etree.ElementTree as ET

import core.uia as uia
import config.selectors as selectors
from config.requirements import LISTEN_POINTS_TARGET, VIDEO_TOTAL_POINTS
from tasks.navigation import goto_bottom_tab
from utils.run_result import RunStatus, status_label

logger = logging.getLogger(__name__)

DEFAULT_TASKS = ("听新闻", "看视频", "去分享")
_PROGRESS_RE = re.compile(r"^(\d+)/(\d+)分$")
_BOUNDS_RE = re.compile(r"\[(\d+),(\d+)\]\[(\d+),(\d+)\]")


def _bounds_center(bounds):
    """解析 Android bounds 字符串并返回控件中心坐标。"""
    match = _BOUNDS_RE.match(bounds or "")
    if not match:
        return None
    x1, y1, x2, y2 = (int(value) for value in match.groups())
    return (x1 + x2) // 2, (y1 + y2) // 2


def _text_nodes_from_xml(xml):
    """从 UI XML 中提取带中心坐标的非空文本节点。"""
    root = ET.fromstring(xml)
    nodes = []
    for node in root.iter("node"):
        text = node.get("text", "").strip()
        if not text:
            continue
        center = _bounds_center(node.get("bounds", ""))
        if center is None:
            continue
        nodes.append({"text": text, "x": center[0], "y": center[1]})
    return nodes


def _parse_task_statuses_from_nodes(nodes, task_names=DEFAULT_TASKS):
    """根据 WebView 文本节点位置提取任务进度和状态。"""
    results = {}
    for name in task_names:
        task_nodes = [node for node in nodes if node["text"] == name]
        for task_node in task_nodes:
            nearby = [node for node in nodes if abs(node["y"] - task_node["y"]) <= 180]
            progress_nodes = [node for node in nearby if _PROGRESS_RE.match(node["text"])]
            status_nodes = [node for node in nearby if node["text"] in ("已完成", "未完成")]
            if not progress_nodes:
                continue

            progress_node = min(progress_nodes, key=lambda node: abs(node["y"] - task_node["y"]))
            match = _PROGRESS_RE.match(progress_node["text"])
            progress = int(match.group(1))
            maximum = int(match.group(2))
            status_node = (
                min(status_nodes, key=lambda node: abs(node["y"] - task_node["y"]))
                if status_nodes else None
            )
            results[name] = {
                "progress": progress,
                "max": maximum,
                "status": status_node["text"] if status_node else "",
                "completed": status_node["text"] == "已完成" or progress >= maximum,
                "raw_progress": progress_node["text"],
            }
            break
    return results


def _read_page_statuses(task_names=DEFAULT_TASKS):
    """读取当前积分任务 WebView，并解析指定任务状态。"""
    xml = uia.device().dump_hierarchy()
    return _parse_task_statuses_from_nodes(_text_nodes_from_xml(xml), task_names)


def read_daily_task_statuses(task_names=DEFAULT_TASKS):
    """进入我的 -> 积分任务页面并读取目标任务状态。"""
    if not goto_bottom_tab("我的"):
        logger.warning("积分任务核对：无法进入我的页")
        return None
    if not uia.tap("积分任务", rid=selectors.ID_POINTS_TASK_ENTRY):
        logger.warning("积分任务核对：无法打开积分任务页面")
        return None
    if not uia.exists(rid=selectors.ID_POINTS_TASK_WEBVIEW, timeout=8):
        logger.warning("积分任务核对：积分任务 WebView 未加载")
        uia.press_back()
        return None

    time.sleep(2)
    collected = {}
    for index in range(6):
        collected.update(_read_page_statuses(task_names))
        if all(name in collected for name in task_names):
            break
        if index < 5:
            uia.swipe_up()
            time.sleep(2)

    uia.press_back()
    time.sleep(1.5)
    return collected


def _apply_page_status(result, info, expected_points, label):
    """用积分页进度覆盖单任务结果，并记录积分指标。"""
    previous_status = result.status
    result.metrics["points_checked"] = True
    result.metrics["points_expected"] = expected_points
    result.metrics["points_task_progress"] = info["progress"]
    result.metrics["points_task_max"] = info["max"]
    result.metrics["points_task_status"] = info["status"]
    result.metrics["points_earned"] = info["progress"]
    result.metrics["points_task_label"] = label

    if info["completed"]:
        result.status = RunStatus.SUCCESS
        result.error = ""
    elif info["progress"] > 0:
        result.status = RunStatus.PARTIAL
        result.error = f"积分任务页面显示{label}未完成"
    else:
        result.status = RunStatus.FAILED
        result.error = f"积分任务页面显示{label}未完成"

    logger_fn = (
        logger.info
        if result.status == RunStatus.SUCCESS
        else logger.warning
    )
    logger_fn(
        "积分任务核对更新「%s」：%s -> %s；积分页 %s/%s",
        label,
        status_label(previous_status),
        status_label(result.status),
        info["progress"],
        info["max"],
    )


def attach_task_status_metrics(results, statuses):
    """使用积分任务页面覆盖执行结果中的任务完成状态和指标。"""
    if not statuses:
        logger.warning("积分任务核对未取得任务状态，保留任务执行结果")
        for result in results:
            result.metrics["points_checked"] = False
        return

    for result in results:
        if result.name == "看视频":
            watch = statuses.get("看视频")
            share = statuses.get("去分享")
            if not watch and not share:
                logger.warning("积分任务核对未取得「看视频/去分享」状态")
                result.metrics["points_checked"] = False
                continue
            previous_status = result.status
            local_watched = result.metrics.get("watched", 0)
            local_watch_target = result.metrics.get("watch_target", 10)
            local_shared = result.metrics.get("shared", 0)
            local_share_target = result.metrics.get("share_target", 12)
            result.metrics["watch_progress"] = watch["progress"] if watch else 0
            result.metrics["watch_max"] = watch["max"] if watch else 10
            result.metrics["watch_completed"] = watch["completed"] if watch else False
            result.metrics["share_progress"] = share["progress"] if share else 0
            result.metrics["share_max"] = share["max"] if share else 12
            result.metrics["share_completed"] = share["completed"] if share else False
            result.metrics["points_checked"] = True
            result.metrics["points_expected"] = VIDEO_TOTAL_POINTS
            result.metrics["points_earned"] = (
                (watch["progress"] if watch else 0)
                + (share["progress"] if share else 0)
            )
            completed = bool(
                watch and share and watch["completed"] and share["completed"]
            )
            if completed:
                result.status = RunStatus.SUCCESS
                result.error = ""
            else:
                result.status = RunStatus.PARTIAL
                result.error = "积分任务页面显示看视频或去分享未完成"
            logger_fn = (
                logger.info
                if result.status == RunStatus.SUCCESS
                else logger.warning
            )
            logger_fn(
                (
                    "积分任务核对更新「看视频」：%s -> %s；"
                    "本地观看 %s/%s、分享 %s/%s；"
                    "积分页观看 %s/%s、分享 %s/%s、积分 %s/%s"
                ),
                status_label(previous_status),
                status_label(result.status),
                local_watched,
                local_watch_target,
                local_shared,
                local_share_target,
                result.metrics["watch_progress"],
                result.metrics["watch_max"],
                result.metrics["share_progress"],
                result.metrics["share_max"],
                result.metrics["points_earned"],
                result.metrics["points_expected"],
            )
        elif result.name == "听新闻":
            listen = statuses.get("听新闻")
            if listen:
                _apply_page_status(result, listen, LISTEN_POINTS_TARGET, "听新闻")
