"""账号级任务执行结果模型。"""
from dataclasses import dataclass, field
from datetime import datetime
from hashlib import sha256
from typing import Any, Dict, List, Optional


class RunStatus:
    """任务、账号和整轮执行使用的状态常量。"""

    SUCCESS = "success"
    PARTIAL = "partial"
    FAILED = "failed"
    SKIPPED = "skipped"


RUN_STATUS_LABELS = {
    RunStatus.SUCCESS: "成功",
    RunStatus.PARTIAL: "部分完成",
    RunStatus.FAILED: "失败",
    RunStatus.SKIPPED: "未执行",
}


def status_label(status: str) -> str:
    """将内部状态值转换为中文展示文本。"""
    return RUN_STATUS_LABELS.get(status, status)


def mask_account(username: str) -> str:
    """脱敏账号名，手机号保留前三后四。"""
    value = str(username or "")
    if not value:
        return "未知账号"
    if len(value) <= 4:
        return "*" * len(value)
    if len(value) <= 7:
        return value[0] + "****" + value[-2:]
    return value[:3] + "****" + value[-4:]


def account_key(username: str) -> str:
    """生成不暴露账号原文的稳定标识。"""
    return sha256(str(username or "").encode("utf-8")).hexdigest()[:16]


def account_display_name(account: Dict[str, Any]) -> str:
    """优先组合账号别名与脱敏账号，用于日志和通知。"""
    masked = mask_account(account.get("username", ""))
    alias = str(account.get("name", "")).strip()
    if alias:
        return f"{alias}（{masked}）"
    return masked


def _iso(value: datetime) -> str:
    """将时间格式化为精确到秒的 ISO 字符串。"""
    return value.isoformat(timespec="seconds")


def _parse_datetime(value: Optional[str]) -> datetime:
    """解析历史时间字符串，缺失或非法时回退到当前时间。"""
    if not value:
        return datetime.now()
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return datetime.now()


@dataclass
class TaskResult:
    """单个任务在一次账号执行中的最终结果。"""

    name: str
    status: str
    attempts: int = 1
    started_at: datetime = field(default_factory=datetime.now)
    finished_at: datetime = field(default_factory=datetime.now)
    metrics: Dict[str, Any] = field(default_factory=dict)
    error: str = ""

    @property
    def is_success(self) -> bool:
        """任务是否完全成功。"""
        return self.status == RunStatus.SUCCESS

    @property
    def has_issue(self) -> bool:
        """任务是否存在失败、部分完成或跳过等异常。"""
        return self.status != RunStatus.SUCCESS

    @classmethod
    def skipped(cls, name: str, reason: str) -> "TaskResult":
        """构造未执行任务结果，并记录跳过原因。"""
        now = datetime.now()
        return cls(
            name=name,
            status=RunStatus.SKIPPED,
            attempts=0,
            started_at=now,
            finished_at=now,
            error=reason,
        )

    def to_dict(self) -> Dict[str, Any]:
        """转换为可写入 JSON 历史的字典。"""
        return {
            "name": self.name,
            "status": self.status,
            "attempts": self.attempts,
            "started_at": _iso(self.started_at),
            "finished_at": _iso(self.finished_at),
            "metrics": self.metrics,
            "error": self.error,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "TaskResult":
        """从历史字典恢复任务结果。"""
        return cls(
            name=str(data.get("name", "")),
            status=str(data.get("status", RunStatus.FAILED)),
            attempts=int(data.get("attempts", 1)),
            started_at=_parse_datetime(data.get("started_at")),
            finished_at=_parse_datetime(data.get("finished_at")),
            metrics=dict(data.get("metrics") or {}),
            error=str(data.get("error", "")),
        )


@dataclass
class AccountResult:
    """单个账号的登录状态、任务结果和当轮通知信息。"""

    account_key: str
    display_name: str
    login_status: str
    tasks: List[TaskResult] = field(default_factory=list)
    feishu_open_id: str = ""  # 仅用于当轮通知，不写入执行历史
    started_at: datetime = field(default_factory=datetime.now)
    finished_at: datetime = field(default_factory=datetime.now)
    error: str = ""

    @property
    def status(self) -> str:
        """根据登录状态和各任务状态汇总账号结果。"""
        if self.login_status != RunStatus.SUCCESS:
            return RunStatus.FAILED
        if not self.tasks:
            return RunStatus.FAILED
        statuses = [task.status for task in self.tasks]
        if all(status == RunStatus.SUCCESS for status in statuses):
            return RunStatus.SUCCESS
        if any(status == RunStatus.SUCCESS for status in statuses):
            return RunStatus.PARTIAL
        return RunStatus.FAILED

    @property
    def is_success(self) -> bool:
        """账号是否登录成功且全部任务成功。"""
        return self.status == RunStatus.SUCCESS

    def to_dict(self) -> Dict[str, Any]:
        """转换为执行历史字典，不写入仅用于通知的 open_id。"""
        return {
            "account_key": self.account_key,
            "display_name": self.display_name,
            "login_status": self.login_status,
            "status": self.status,
            "started_at": _iso(self.started_at),
            "finished_at": _iso(self.finished_at),
            "error": self.error,
            "tasks": [task.to_dict() for task in self.tasks],
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "AccountResult":
        """从历史字典恢复账号结果。"""
        return cls(
            account_key=str(data.get("account_key", "")),
            display_name=str(data.get("display_name", "")),
            login_status=str(data.get("login_status", RunStatus.FAILED)),
            tasks=[TaskResult.from_dict(item) for item in data.get("tasks", [])],
            feishu_open_id=str(data.get("feishu_open_id", "")),
            started_at=_parse_datetime(data.get("started_at")),
            finished_at=_parse_datetime(data.get("finished_at")),
            error=str(data.get("error", "")),
        )


@dataclass
class CycleResult:
    """一次定时执行中全部账号的结果集合。"""

    run_id: str
    accounts: List[AccountResult] = field(default_factory=list)
    started_at: datetime = field(default_factory=datetime.now)
    finished_at: datetime = field(default_factory=datetime.now)

    @property
    def status(self) -> str:
        """根据全部账号状态汇总整轮执行结果。"""
        if not self.accounts:
            return RunStatus.FAILED
        statuses = [account.status for account in self.accounts]
        if all(status == RunStatus.SUCCESS for status in statuses):
            return RunStatus.SUCCESS
        if any(status == RunStatus.SUCCESS for status in statuses):
            return RunStatus.PARTIAL
        return RunStatus.FAILED

    @property
    def is_success(self) -> bool:
        """整轮执行是否全部账号成功。"""
        return self.status == RunStatus.SUCCESS

    @property
    def accounts_succeeded(self) -> int:
        """返回完全成功的账号数量。"""
        return sum(1 for account in self.accounts if account.is_success)

    @property
    def accounts_failed(self) -> int:
        """返回最终状态为失败的账号数量。"""
        return sum(1 for account in self.accounts if account.status == RunStatus.FAILED)

    @property
    def accounts_partial(self) -> int:
        """返回部分完成的账号数量。"""
        return sum(1 for account in self.accounts if account.status == RunStatus.PARTIAL)

    @property
    def accounts_with_issues(self) -> int:
        """返回所有未完全成功的账号数量。"""
        return sum(1 for account in self.accounts if not account.is_success)

    @property
    def duration_seconds(self) -> int:
        """返回整轮执行的持续秒数。"""
        return max(0, int((self.finished_at - self.started_at).total_seconds()))

    def finish(self) -> None:
        """将整轮完成时间更新为当前时间。"""
        self.finished_at = datetime.now()

    def to_dict(self) -> Dict[str, Any]:
        """转换为可写入 JSON 历史的字典。"""
        return {
            "run_id": self.run_id,
            "status": self.status,
            "started_at": _iso(self.started_at),
            "finished_at": _iso(self.finished_at),
            "duration_seconds": self.duration_seconds,
            "accounts": [account.to_dict() for account in self.accounts],
        }

    @classmethod
    def from_dict(cls, data: Dict[str, Any]) -> "CycleResult":
        """从历史字典恢复整轮执行结果。"""
        return cls(
            run_id=str(data.get("run_id", "")),
            accounts=[
                AccountResult.from_dict(item)
                for item in data.get("accounts", [])
            ],
            started_at=_parse_datetime(data.get("started_at")),
            finished_at=_parse_datetime(data.get("finished_at")),
        )


@dataclass
class TaskOutcome:
    """单个任务一次尝试的结构化结果。"""

    status: str
    metrics: Dict[str, Any] = field(default_factory=dict)
    error: str = ""

    def __bool__(self) -> bool:
        """仅完全成功时返回 True。"""
        return self.status == RunStatus.SUCCESS

    @classmethod
    def success(cls, metrics: Optional[Dict[str, Any]] = None) -> "TaskOutcome":
        """构造成功结果，并可携带任务指标。"""
        return cls(status=RunStatus.SUCCESS, metrics=metrics or {})

    @classmethod
    def partial(
        cls,
        metrics: Optional[Dict[str, Any]] = None,
        error: str = "",
    ) -> "TaskOutcome":
        """构造部分完成结果，并记录未完成原因。"""
        return cls(
            status=RunStatus.PARTIAL,
            metrics=metrics or {},
            error=error,
        )

    @classmethod
    def failed(
        cls,
        error: str,
        metrics: Optional[Dict[str, Any]] = None,
    ) -> "TaskOutcome":
        """构造失败结果，并保留已取得的指标。"""
        return cls(
            status=RunStatus.FAILED,
            metrics=metrics or {},
            error=error,
        )
