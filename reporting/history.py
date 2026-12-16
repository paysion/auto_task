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
    """以 JSON Lines 文件追加和读取整轮执行历史。"""

    def __init__(self, path):
        """初始化执行历史文件路径。"""
        self.path = Path(path)

    def append(self, cycle: CycleResult) -> None:
        """将一轮执行结果追加到历史文件。"""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.path.open("a", encoding="utf-8") as handle:
            handle.write(json.dumps(cycle.to_dict(), ensure_ascii=False) + "\n")

    def load_all(self) -> List[CycleResult]:
        """读取全部有效历史记录，跳过损坏的 JSON 行。"""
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
        """读取开始时间包含、结束时间不包含区间内的历史记录。"""
        return [
            cycle
            for cycle in self.load_all()
            if start <= cycle.started_at < end
        ]


class NotificationStateStore:
    """持久化每日通知和周报的去重状态。"""

    def __init__(self, path):
        """初始化通知状态文件路径。"""
        self.path = Path(path)

    def load(self) -> Dict[str, Any]:
        """读取通知状态，文件缺失或损坏时返回空字典。"""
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
        """通过临时文件原子替换通知状态文件。"""
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temp_path = self.path.with_suffix(self.path.suffix + ".tmp")
        with temp_path.open("w", encoding="utf-8") as handle:
            json.dump(state, handle, ensure_ascii=False, indent=2)
        os.replace(temp_path, self.path)
