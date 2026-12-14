"""失败、恢复和周报消息格式化。"""
from datetime import datetime
from html import escape
from typing import Any, Dict, List, Optional

from utils.run_result import AccountResult, CycleResult, RunStatus, TaskResult


_STATUS_LABELS = {
    RunStatus.SUCCESS: "成功",
    RunStatus.PARTIAL: "部分完成",
    RunStatus.FAILED: "失败",
    RunStatus.SKIPPED: "未执行",
}


def _status_label(status: str) -> str:
    return _STATUS_LABELS.get(status, status)


def format_time(value: datetime) -> str:
    return value.strftime("%Y-%m-%d %H:%M")


def _format_period(start: datetime, end: datetime) -> str:
    return f"{start.strftime('%m/%d')} - {end.strftime('%m/%d')}"


def _task_line(task: TaskResult) -> str:
    status = _status_label(task.status)
    metrics = task.metrics or {}
    if task.name == "看视频" and "watch_progress" in metrics:
        line = (
            f"{task.name}：{status}，看视频 "
            f"{metrics.get('watch_progress', 0)}/{metrics.get('watch_max', 10)}，去分享 "
            f"{metrics.get('share_progress', 0)}/{metrics.get('share_max', 12)}"
        )
    elif task.name == "看视频" and "watched" in metrics:
        watch_target = metrics.get("watch_target", metrics.get("target", 0))
        shared = metrics.get("shared", 0)
        share_target = metrics.get("share_target", 0)
        line = (
            f"{task.name}：{status}，看视频 {metrics['watched']}/{watch_target}，"
            f"去分享 {shared}/{share_target}"
        )
    elif task.name == "听新闻" and "points_task_progress" in metrics:
        line = (
            f"{task.name}：{status}，积分任务 "
            f"{metrics['points_task_progress']}/{metrics['points_task_max']} 分"
        )
        if "minutes" in metrics:
            line += f"，累计收听 {metrics['minutes']} 分钟"
    elif task.name == "听新闻" and "minutes" in metrics and "target" in metrics:
        line = f"{task.name}：{status}，{metrics['minutes']}/{metrics['target']} 分钟"
    else:
        line = f"{task.name}：{status}"
    points_earned = metrics.get("points_earned")
    if points_earned is not None:
        points_expected = metrics.get("points_expected")
        if points_expected:
            line += f"，积分 +{points_earned}/{points_expected}"
        else:
            line += f"，积分 +{points_earned}"
    if task.error:
        line += f"；{task.error}"
    return line


def _account_heading(account) -> str:
    open_id = str(getattr(account, "feishu_open_id", "") or "").strip()
    if not open_id:
        return account.display_name
    label = escape(account.display_name)
    user_id = escape(open_id, quote=True)
    return f'<at user_id="{user_id}">{label}</at>'


def _account_lines(account) -> List[str]:
    lines = [_account_heading(account)]
    lines.append(f"- 登录：{_status_label(account.login_status)}")
    if account.error:
        lines.append(f"- 账号异常：{account.error}")
    for task in account.tasks:
        lines.append(f"- {_task_line(task)}")
    return lines


def build_failure_message(
    cycle: CycleResult,
    accounts: Optional[List[AccountResult]] = None,
) -> str:
    selected_accounts = list(
        cycle.accounts if accounts is None else accounts
    )
    lines = [
        "【大江每日任务异常】",
        f"时间：{format_time(cycle.started_at)} - {format_time(cycle.finished_at)}",
        (
            f"本轮：{len(cycle.accounts)} 个账号，"
            f"{len(selected_accounts)} 个账号需要处理"
        ),
        "",
    ]
    if not selected_accounts:
        lines.append("本轮没有账号执行结果，请检查账号配置。")
        lines.append("")
    for account in selected_accounts:
        lines.extend(_account_lines(account))
        lines.append("")
    lines.append("详细日志：logs/task.log")
    return "\n".join(lines).rstrip()


def build_recovery_message(cycle: CycleResult) -> str:
    lines = [
        "【大江任务已恢复】",
        f"时间：{format_time(cycle.started_at)} - {format_time(cycle.finished_at)}",
        f"本轮 {len(cycle.accounts)} 个账号全部执行成功。",
        "",
    ]
    for account in cycle.accounts:
        lines.extend(_account_lines(account))
        lines.append("")
    return "\n".join(lines).rstrip()


def _aggregate_weekly(cycles: List[CycleResult]) -> Dict[str, Dict[str, Any]]:
    aggregated: Dict[str, Dict[str, Any]] = {}
    for cycle in sorted(cycles, key=lambda item: item.started_at):
        for account in cycle.accounts:
            item = aggregated.setdefault(
                account.account_key,
                {
                    "display_name": account.display_name,
                    "rounds": 0,
                    "success": 0,
                    "partial": 0,
                    "failed": 0,
                    "video": {"value": 0, "target": 0},
                    "share": {"value": 0, "target": 0},
                    "listen": {"value": 0, "target": 0},
                    "last_issue": "",
                    "points": 0,
                    "points_checked": 0,
                },
            )
            item["display_name"] = account.display_name
            item["rounds"] += 1
            if account.status == RunStatus.SUCCESS:
                item["success"] += 1
            elif account.status == RunStatus.PARTIAL:
                item["partial"] += 1
            else:
                item["failed"] += 1

            for task in account.tasks:
                metric = task.metrics or {}
                if task.name == "看视频":
                    item["video"]["value"] += int(metric.get("watched", 0) or 0)
                    item["video"]["target"] += int(
                        metric.get("watch_target", metric.get("target", 0)) or 0
                    )
                    item["share"]["value"] += int(metric.get("shared", 0) or 0)
                    item["share"]["target"] += int(metric.get("share_target", 0) or 0)
                elif task.name == "听新闻":
                    item["listen"]["value"] += int(metric.get("minutes", 0) or 0)
                    item["listen"]["target"] += int(metric.get("target", 0) or 0)

                if "points_earned" in metric:
                    item["points"] += int(metric.get("points_earned", 0) or 0)
                    item["points_checked"] += 1

                if task.status != RunStatus.SUCCESS:
                    issue = (
                        f"{cycle.started_at.strftime('%m/%d')} "
                        f"{task.name} {_status_label(task.status)}"
                    )
                    if task.error:
                        issue += f"：{task.error}"
                    item["last_issue"] = issue
    return aggregated


def build_weekly_message(
    cycles: List[CycleResult],
    start: datetime,
    end: datetime,
) -> str:
    lines = [
        "【大江任务周报】",
        f"统计周期：{_format_period(start, end)}",
        f"执行轮次：{len(cycles)} 轮",
        "",
    ]
    if not cycles:
        lines.append("过去 7 天没有执行记录。")
        return "\n".join(lines)

    aggregated = _aggregate_weekly(cycles)
    for item in aggregated.values():
        lines.append(item["display_name"])
        lines.append(
            f"- 执行：{item['rounds']} 轮；"
            f"完全成功：{item['success']} 轮；"
            f"部分完成：{item['partial']} 轮；"
            f"失败：{item['failed']} 轮"
        )
        video = item["video"]
        share = item["share"]
        listen = item["listen"]
        if video["target"]:
            lines.append(f"- 看视频：{video['value']}/{video['target']} 个")
        if share["target"]:
            lines.append(f"- 去分享：{share['value']}/{share['target']} 次")
        if listen["target"]:
            lines.append(f"- 听新闻：{listen['value']}/{listen['target']} 分钟")
        if item["points_checked"]:
            lines.append(f"- 积分核对：+{item['points']} 分")
        if item["last_issue"]:
            lines.append(f"- 最近异常：{item['last_issue']}")
        lines.append("")
    return "\n".join(lines).rstrip()
