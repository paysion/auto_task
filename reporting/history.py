"""执行历史和通知状态持久化。"""
import json
import logging
import os
from datetime import datetime
from pathlib import Path
from typing import Any, Dict, List

from utils.run_result import CycleResult

logger = logging.getLogger(__name__)


class RunHistoryStore:
    def __init__(self, path):
        self.path = Path(path)

    def append(self, cycle: CycleResult) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(cycle.to_dict(), ensure_ascii=False) + "\n")

    def load_all(self) -> List[CycleResult]:
        if not self.path.exists():
            return []
        cycles = []
        with self.path.open("r", encoding="utf-8") as handle:
            for line_number, line in enumerate(handle, start=1):
                line = line.strip()
                if not line:
                    continue
                try:
                    cycles.append(CycleResult.from_dict(json.loads(line)))
                except (json.JSONDecodeError, TypeError, ValueError) as exc:
                    logger.warning(
                        "忽略执行历史第 %s 行：%s",
                        line_number,
                        exc,
                    )
        return cycles

    def load_between(self, start: datetime, end: datetime) -> List[CycleResult]:
        return [
            cycle
            for cycle in self.load_all()
            if start <= cycle.started_at < end
        ]


class NotificationStateStore:
    def __init__(self, path):
        self.path = Path(path)

    def load(self) -> Dict[str, Any]:
        if not self.path.exists():
            return {}
        try:
            with self.path.open("r", encoding="utf-8") as handle:
                data = json.load(handle)
            return data if isinstance(data, dict) else {}
        except (json.JSONDecodeError, OSError) as exc:
            logger.warning("读取通知状态失败：%s", exc)
            return {}

    def save(self, state: Dict[str, Any]) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp_path = self.path.with_suffix(self.path.suffix + ".tmp")
        with temp_path.open("w", encoding="utf-8") as handle:
            json.dump(state, handle, ensure_ascii=False, indent=2)
        os.replace(temp_path, self.path)
