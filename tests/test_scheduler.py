import tests

import sys
import types
import unittest
from unittest.mock import Mock, patch

import tasks as tasks_package
import utils as utils_package

schedule_module = sys.modules["schedule"]

original_task_module = sys.modules.get("tasks.runner")
original_switcher_module = sys.modules.get("utils.account_switcher")
original_task_attr = getattr(tasks_package, "runner", None)
original_switcher_attr = getattr(utils_package, "account_switcher", None)

task_module = types.ModuleType("tasks.runner")
task_module.run_tasks = Mock()
sys.modules["tasks.runner"] = task_module
tasks_package.runner = task_module

switcher_module = types.ModuleType("utils.account_switcher")
switcher_module.switch_to_account = Mock()
sys.modules["utils.account_switcher"] = switcher_module
utils_package.account_switcher = switcher_module

from utils.run_result import RunStatus, TaskResult
from utils import scheduler

if original_task_module is None:
    sys.modules.pop("tasks.runner", None)
    if original_task_attr is None:
        delattr(tasks_package, "runner")
else:
    sys.modules["tasks.runner"] = original_task_module
    tasks_package.runner = original_task_attr

if original_switcher_module is None:
    sys.modules.pop("utils.account_switcher", None)
    if original_switcher_attr is None:
        delattr(utils_package, "account_switcher")
else:
    sys.modules["utils.account_switcher"] = original_switcher_module
    utils_package.account_switcher = original_switcher_attr


class FakeReporting:
    def __init__(self):
        self.cycle = None

    def after_cycle(self, cycle):
        self.cycle = cycle


class FailedSwitch:
    def __init__(self, error):
        self.error = error

    def __bool__(self):
        return False


class SchedulerTests(unittest.TestCase):
    def setUp(self):
        self.accounts = [
            {
                "name": "账号A",
                "username": "13812345678",
                "password": "a",
                "feishu_open_id": "ou_account_a",
            },
            {"name": "账号B", "username": "13911112222", "password": "b"},
        ]

    def test_missing_task_result_is_recorded_as_failure(self):
        reporting = FakeReporting()
        video_only = [
            TaskResult(
                name="看视频",
                status=RunStatus.SUCCESS,
                metrics={"watched": 12, "target": 12},
            )
        ]

        with patch.object(scheduler.accounts, "ACCOUNTS", self.accounts[:1]), patch.object(
            scheduler.account_switcher,
            "switch_to_account",
            return_value=True,
        ), patch.object(
            scheduler.task_runner,
            "run_tasks",
            return_value=video_only,
        ):
            cycle = scheduler.run_all_accounts(reporting_service=reporting)

        account = cycle.accounts[0]
        self.assertEqual(account.status, RunStatus.PARTIAL)
        self.assertEqual([task.name for task in account.tasks], ["看视频", "听新闻"])
        self.assertEqual(account.tasks[1].status, RunStatus.FAILED)
    def test_login_failure_records_skipped_tasks_and_continues_next_account(self):
        reporting = FakeReporting()
        account_a_tasks = [
            TaskResult(
                name="看视频",
                status=RunStatus.SUCCESS,
                metrics={"watched": 12, "target": 12},
            ),
            TaskResult(
                name="听新闻",
                status=RunStatus.SUCCESS,
                metrics={"minutes": 60, "target": 60},
            ),
        ]

        with patch.object(scheduler.accounts, "ACCOUNTS", self.accounts), patch.object(
            scheduler.account_switcher,
            "switch_to_account",
            side_effect=[True, False],
        ), patch.object(
            scheduler.task_runner,
            "run_tasks",
            return_value=account_a_tasks,
        ) as run_tasks:
            cycle = scheduler.run_all_accounts(reporting_service=reporting)

        self.assertEqual(len(cycle.accounts), 2)
        self.assertEqual(cycle.accounts[0].status, RunStatus.SUCCESS)
        self.assertEqual(cycle.accounts[0].feishu_open_id, "ou_account_a")
        self.assertEqual(cycle.accounts[1].status, RunStatus.FAILED)
        self.assertEqual(
            [task.status for task in cycle.accounts[1].tasks],
            [RunStatus.SKIPPED, RunStatus.SKIPPED],
        )
        self.assertEqual(run_tasks.call_count, 1)
        self.assertIs(reporting.cycle, cycle)

    def test_account_exception_does_not_stop_remaining_accounts(self):
        reporting = FakeReporting()
        success_tasks = [
            TaskResult(
                name="看视频",
                status=RunStatus.SUCCESS,
                metrics={"watched": 12, "target": 12},
            ),
            TaskResult(
                name="听新闻",
                status=RunStatus.SUCCESS,
                metrics={"minutes": 60, "target": 60},
            ),
        ]

        with patch.object(scheduler.accounts, "ACCOUNTS", self.accounts), patch.object(
            scheduler.account_switcher,
            "switch_to_account",
            side_effect=[RuntimeError("adb unavailable"), True],
        ), patch.object(
            scheduler.task_runner,
            "run_tasks",
            return_value=success_tasks,
        ) as run_tasks:
            cycle = scheduler.run_all_accounts(reporting_service=reporting)

        self.assertEqual(cycle.accounts[0].status, RunStatus.FAILED)
        self.assertEqual(cycle.accounts[1].status, RunStatus.SUCCESS)
        self.assertEqual(run_tasks.call_count, 1)

    def test_login_failure_keeps_specific_reason_for_notification(self):
        reporting = FakeReporting()
        reason = "手机号或密码错误，请检查 config/.env"

        with patch.object(
            scheduler.accounts,
            "ACCOUNTS",
            self.accounts[:1],
        ), patch.object(
            scheduler.account_switcher,
            "switch_to_account",
            return_value=FailedSwitch(reason),
        ):
            cycle = scheduler.run_all_accounts(reporting_service=reporting)

        self.assertEqual(cycle.accounts[0].error, reason)
        self.assertEqual(cycle.accounts[0].status, RunStatus.FAILED)

    def test_account_result_logs_final_status_metrics_and_attempts(self):
        reporting = FakeReporting()
        tasks = [
            TaskResult(
                name="看视频",
                status=RunStatus.PARTIAL,
                attempts=1,
                metrics={
                    "watched": 10,
                    "watch_target": 10,
                    "shared": 12,
                    "share_target": 12,
                    "watch_progress": 6,
                    "watch_max": 10,
                    "share_progress": 12,
                    "share_max": 12,
                    "points_earned": 18,
                    "points_expected": 22,
                },
                error="积分任务页面显示看视频或去分享未完成",
            ),
            TaskResult(
                name="听新闻",
                status=RunStatus.SUCCESS,
                attempts=2,
                metrics={"minutes": 60, "target": 60},
            ),
        ]

        with patch.object(
            scheduler.accounts,
            "ACCOUNTS",
            self.accounts[:1],
        ), patch.object(
            scheduler.account_switcher,
            "switch_to_account",
            return_value=True,
        ), patch.object(
            scheduler.task_runner,
            "run_tasks",
            return_value=tasks,
        ), patch.object(
            scheduler.logger,
            "warning",
        ) as warning, patch.object(
            scheduler.logger,
            "info",
        ) as info:
            scheduler.run_all_accounts(reporting_service=reporting)

        warning_messages = []
        for call in warning.call_args_list:
            if not call.args:
                continue
            message = str(call.args[0])
            if len(call.args) > 1:
                message = message % call.args[1:]
            warning_messages.append(message)

        info_messages = []
        for call in info.call_args_list:
            if not call.args:
                continue
            message = str(call.args[0])
            if len(call.args) > 1:
                message = message % call.args[1:]
            info_messages.append(message)
        self.assertTrue(
            any(
                "账号A" in message
                and "执行结果：部分完成" in message
                and "看视频 6/10" in message
                and "听新闻：成功（尝试 2 次）" in message
                for message in warning_messages
            ),
            warning_messages,
        )
        self.assertTrue(
            any(
                "0 个成功，1 个部分完成，0 个失败" in message
                for message in info_messages
            )
        )


if __name__ == "__main__":
    unittest.main()
