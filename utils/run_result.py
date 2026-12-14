"""账号级任务执行结果模型。"""
from dataclasses import dataclass, field
from datetime import datetime
from hashlib import sha256
from typing import Any, Dict, List, Optional


class RunStatus:
    SUCCESS = "success"
    PARTIAL = "partial"
    FAILED = "failed"
    SKIPPED = "skipped"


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
    masked = mask_account(account.get("username", ""))
    alias = str(account.get("name", "")).strip()
    if alias:
        return f"{alias}（{masked}）"
    return masked


def _iso(value: datetime) -> str:
    return value.isoformat(timespec="seconds")


def _parse_datetime(value: Optional[str]) -> datetime:
    if not value:
        return datetime.now()
    try:
        return datetime.fromisoformat(value)
    except ValueError:
        return datetime.now()


@dataclass
class TaskResult:
    name: str
    status: str
    attempts: int = 1
    started_at: datetime = field(default_factory=datetime.now)
    finished_at: datetime = field(default_factory=datetime.now)
    metrics: Dict[str, Any] = field(default_factory=dict)
    error: str = ""

    @property
    def is_success(self) -> bool:
        return self.status == RunStatus.SUCCESS

    @property
    def has_issue(self) -> bool:
        return self.status != RunStatus.SUCCESS

    @classmethod
    def skipped(cls, name: str, reason: str) -> "TaskResult":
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
        return self.status == RunStatus.SUCCESS

    def to_dict(self) -> Dict[str, Any]:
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
    run_id: str
    accounts: List[AccountResult] = field(default_factory=list)
    started_at: datetime = field(default_factory=datetime.now)
    finished_at: datetime = field(default_factory=datetime.now)

    @property
    def status(self) -> str:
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
        return self.status == RunStatus.SUCCESS

    @property
    def accounts_succeeded(self) -> int:
        return sum(1 for account in self.accounts if account.is_success)

    @property
    def accounts_failed(self) -> int:
        return sum(1 for account in self.accounts if account.status == RunStatus.FAILED)

    @property
    def accounts_with_issues(self) -> int:
        return sum(1 for account in self.accounts if not account.is_success)

    @property
    def duration_seconds(self) -> int:
        return max(0, int((self.finished_at - self.started_at).total_seconds()))

    def finish(self) -> None:
        self.finished_at = datetime.now()

    def to_dict(self) -> Dict[str, Any]:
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
        return self.status == RunStatus.SUCCESS

    @classmethod
    def success(cls, metrics: Optional[Dict[str, Any]] = None) -> "TaskOutcome":
        return cls(status=RunStatus.SUCCESS, metrics=metrics or {})

    @classmethod
    def partial(
        cls,
        metrics: Optional[Dict[str, Any]] = None,
        error: str = "",
    ) -> "TaskOutcome":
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
        return cls(
            status=RunStatus.FAILED,
            metrics=metrics or {},
            error=error,
        )
