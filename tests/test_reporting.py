import tests

import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from reporting.formatter import build_failure_message, build_weekly_message
from reporting.history import NotificationStateStore, RunHistoryStore
from reporting.service import ReportingService
from utils.run_result import AccountResult, CycleResult, RunStatus, TaskResult


def task(name, status, metrics=None, error=""):
    return TaskResult(
        name=name,
        status=status,
        metrics=metrics or {},
        error=error,
    )


def account(
    key,
    name,
    login=RunStatus.SUCCESS,
    tasks=None,
    feishu_open_id="",
    error="",
):
    return AccountResult(
        account_key=key,
        display_name=name,
        login_status=login,
        tasks=tasks or [],
        feishu_open_id=feishu_open_id,
        error=error,
    )


def cycle(run_id, started_at, accounts):
    return CycleResult(
        run_id=run_id,
        accounts=accounts,
        started_at=started_at,
        finished_at=started_at + timedelta(minutes=30),
    )


class FakeNotifier:
    def __init__(self):
        self.messages = []

    def send_text(self, text):
        self.messages.append(text)
        return True


class ReportingTests(unittest.TestCase):
    def test_failure_message_lists_each_account_and_both_tasks(self):
        item = cycle(
            "run-failure",
            datetime(2026, 12, 7, 2, 0),
            [
                account(
                    "a",
                    "账号A（138****0000）",
                    feishu_open_id="ou_account_a",
                    tasks=[
                        task("看视频", RunStatus.SUCCESS, {"watched": 10, "watch_target": 10, "shared": 12, "share_target": 12, "points_earned": 10, "points_expected": 22}),
                        task(
                            "听新闻",
                            RunStatus.PARTIAL,
                            {"minutes": 47, "target": 60},
                            "多次确认后仍未完成",
                        ),
                    ],
                ),
                account(
                    "b",
                    "账号B（139****1111）",
                    login=RunStatus.FAILED,
                    error="手机号或密码错误，请检查 config/.env",
                    tasks=[
                        TaskResult.skipped("看视频", "登录失败"),
                        TaskResult.skipped("听新闻", "登录失败"),
                    ],
                ),
            ],
        )

        message = build_failure_message(item)

        self.assertIn("【大江每日任务异常】", message)
        self.assertIn(
            '<at user_id="ou_account_a">账号A（138****0000）</at>',
            message,
        )
        self.assertIn("账号A（138****0000）", message)
        self.assertIn("\n账号B（139****1111）", message)
        self.assertIn("看视频：成功，看视频 10/10，去分享 12/12，积分 +10/22", message)
        self.assertIn("听新闻：部分完成，47/60 分钟", message)
        self.assertIn("登录：失败", message)
        self.assertIn(
            "账号异常：手机号或密码错误，请检查 config/.env",
            message,
        )

    def test_failure_message_does_not_duplicate_page_progress(self):
        item = cycle(
            "run-page-status",
            datetime(2026, 12, 9, 2, 0),
            [
                account(
                    "a",
                    "账号A（138****0000）",
                    tasks=[
                        task(
                            "看视频",
                            RunStatus.PARTIAL,
                            {
                                "watch_progress": 0,
                                "watch_max": 10,
                                "share_progress": 2,
                                "share_max": 12,
                                "points_earned": 2,
                                "points_expected": 22,
                            },
                            "积分任务页面显示看视频或去分享未完成",
                        ),
                        task(
                            "听新闻",
                            RunStatus.SUCCESS,
                            {
                                "minutes": 66,
                                "target": 60,
                                "points_task_progress": 20,
                                "points_task_max": 20,
                                "points_earned": 20,
                                "points_expected": 20,
                            },
                        ),
                    ],
                )
            ],
        )

        message = build_failure_message(item)

        self.assertEqual(message.count("看视频 0/10，去分享 2/12"), 1)
        self.assertIn("积分任务 20/20 分，累计收听 66 分钟", message)

    def test_weekly_message_aggregates_metrics_by_account(self):
        day = datetime(2026, 12, 8, 2, 0)
        cycles = [
            cycle(
                "run-1",
                day,
                [
                    account(
                        "a",
                        "账号A（138****0000）",
                        tasks=[
                            task("看视频", RunStatus.SUCCESS, {"watched": 12, "target": 12}),
                            task("听新闻", RunStatus.SUCCESS, {"minutes": 60, "target": 60}),
                        ],
                    ),
                    account(
                        "b",
                        "账号B（139****1111）",
                        tasks=[
                            task("看视频", RunStatus.SUCCESS, {"watched": 12, "target": 12}),
                            task("听新闻", RunStatus.PARTIAL, {"minutes": 47, "target": 60}),
                        ],
                    ),
                ],
            ),
            cycle(
                "run-2",
                day + timedelta(days=1),
                [
                    account(
                        "a",
                        "账号A（138****0000）",
                        tasks=[
                            task("看视频", RunStatus.SUCCESS, {"watched": 12, "target": 12}),
                            task("听新闻", RunStatus.SUCCESS, {"minutes": 60, "target": 60}),
                        ],
                    ),
                    account(
                        "b",
                        "账号B（139****1111）",
                        tasks=[
                            task("看视频", RunStatus.SUCCESS, {"watched": 12, "target": 12}),
                            task("听新闻", RunStatus.SUCCESS, {"minutes": 60, "target": 60}),
                        ],
                    ),
                ],
            ),
        ]

        message = build_weekly_message(
            cycles,
            datetime(2026, 12, 7, 9, 0),
            datetime(2026, 12, 14, 9, 0),
        )

        self.assertIn("账号A（138****0000）", message)
        self.assertIn("看视频：24/24 个", message)
        self.assertIn("听新闻：120/120 分钟", message)
        self.assertIn("完全成功：2 轮", message)
        self.assertIn("账号B（139****1111）", message)
        self.assertIn("听新闻：107/120 分钟", message)
        self.assertIn("部分完成：1 轮", message)

    def test_after_cycle_ignores_video_failure_when_listen_succeeds(self):
        notifier = FakeNotifier()
        with tempfile.TemporaryDirectory() as tmp:
            history = RunHistoryStore(Path(tmp) / "history.jsonl")
            state = NotificationStateStore(Path(tmp) / "state.json")
            service = ReportingService(
                notifier=notifier,
                history=history,
                state=state,
                weekly_enabled=False,
            )
            item = cycle(
                "run-failure",
                datetime(2026, 12, 9, 2, 0),
                [
                    account(
                        "a",
                        "账号A（138****0000）",
                        tasks=[
                            task("看视频", RunStatus.FAILED, {"watched": 0, "target": 12}),
                            task("听新闻", RunStatus.SUCCESS, {"minutes": 60, "target": 60}),
                        ],
                    )
                ],
            )

            service.after_cycle(item)

            self.assertEqual(len(history.load_all()), 1)
            self.assertEqual(len(notifier.messages), 0)

    def test_after_cycle_is_idempotent_for_same_run(self):
        notifier = FakeNotifier()
        with tempfile.TemporaryDirectory() as tmp:
            history = RunHistoryStore(Path(tmp) / "history.jsonl")
            state = NotificationStateStore(Path(tmp) / "state.json")
            service = ReportingService(
                notifier=notifier,
                history=history,
                state=state,
                weekly_enabled=False,
            )
            item = cycle(
                "run-once",
                datetime(2026, 12, 9, 2, 0),
                [
                    account(
                        "a",
                        "账号A（138****0000）",
                        tasks=[
                            task("看视频", RunStatus.FAILED, {"watched": 0, "target": 12}),
                            task("听新闻", RunStatus.PARTIAL, {"minutes": 30, "target": 60}),
                        ],
                    )
                ],
            )

            service.after_cycle(item)
            service.after_cycle(item)

            self.assertEqual(len(history.load_all()), 1)
            self.assertEqual(len(notifier.messages), 1)
            self.assertIn("【大江每日任务异常】", notifier.messages[0])

    def test_after_cycle_only_notifies_accounts_that_need_attention(self):
        notifier = FakeNotifier()
        with tempfile.TemporaryDirectory() as tmp:
            service = ReportingService(
                notifier=notifier,
                history=RunHistoryStore(Path(tmp) / "history.jsonl"),
                state=NotificationStateStore(Path(tmp) / "state.json"),
                weekly_enabled=False,
            )
            item = cycle(
                "run-mixed",
                datetime(2026, 12, 9, 2, 0),
                [
                    account(
                        "a",
                        "账号A（138****0000）",
                        tasks=[
                            task("看视频", RunStatus.SUCCESS),
                            task("听新闻", RunStatus.FAILED, error="未进入听新闻页面"),
                        ],
                        feishu_open_id="ou_account_a",
                    ),
                    account(
                        "b",
                        "账号B（139****1111）",
                        tasks=[
                            task("看视频", RunStatus.PARTIAL),
                            task("听新闻", RunStatus.SUCCESS),
                        ],
                        feishu_open_id="ou_account_b",
                    ),
                ],
            )

            service.after_cycle(item)

            self.assertEqual(len(notifier.messages), 1)
            self.assertIn(
                '<at user_id="ou_account_a">账号A（138****0000）</at>',
                notifier.messages[0],
            )
            self.assertNotIn("账号B（139****1111）", notifier.messages[0])

    def test_after_cycle_notifies_login_failure(self):
        notifier = FakeNotifier()
        with tempfile.TemporaryDirectory() as tmp:
            service = ReportingService(
                notifier=notifier,
                history=RunHistoryStore(Path(tmp) / "history.jsonl"),
                state=NotificationStateStore(Path(tmp) / "state.json"),
                weekly_enabled=False,
            )
            item = cycle(
                "run-login-failed",
                datetime(2026, 12, 9, 2, 0),
                [
                    account(
                        "a",
                        "账号A（138****0000）",
                        login=RunStatus.FAILED,
                        tasks=[
                            TaskResult.skipped("看视频", "登录失败"),
                            TaskResult.skipped("听新闻", "登录失败"),
                        ],
                    )
                ],
            )

            service.after_cycle(item)

            self.assertEqual(len(notifier.messages), 1)
            self.assertIn("登录：失败", notifier.messages[0])

    def test_after_cycle_notifies_missing_listen_result(self):
        notifier = FakeNotifier()
        with tempfile.TemporaryDirectory() as tmp:
            service = ReportingService(
                notifier=notifier,
                history=RunHistoryStore(Path(tmp) / "history.jsonl"),
                state=NotificationStateStore(Path(tmp) / "state.json"),
                weekly_enabled=False,
            )
            item = cycle(
                "run-missing-listen",
                datetime(2026, 12, 9, 2, 0),
                [
                    account(
                        "a",
                        "账号A（138****0000）",
                        tasks=[task("看视频", RunStatus.SUCCESS)],
                    )
                ],
            )

            service.after_cycle(item)

            self.assertEqual(len(notifier.messages), 1)

    def test_after_cycle_notifies_empty_account_configuration(self):
        notifier = FakeNotifier()
        with tempfile.TemporaryDirectory() as tmp:
            service = ReportingService(
                notifier=notifier,
                history=RunHistoryStore(Path(tmp) / "history.jsonl"),
                state=NotificationStateStore(Path(tmp) / "state.json"),
                weekly_enabled=False,
            )
            item = cycle(
                "run-no-accounts",
                datetime(2026, 12, 9, 2, 0),
                [],
            )

            service.after_cycle(item)

            self.assertEqual(len(notifier.messages), 1)
            self.assertIn("请检查账号配置", notifier.messages[0])

    def test_success_after_failure_does_not_send_recovery_notice(self):
        notifier = FakeNotifier()
        with tempfile.TemporaryDirectory() as tmp:
            history = RunHistoryStore(Path(tmp) / "history.jsonl")
            state = NotificationStateStore(Path(tmp) / "state.json")
            service = ReportingService(
                notifier=notifier,
                history=history,
                state=state,
                weekly_enabled=False,
            )
            failed = cycle(
                "run-failed",
                datetime(2026, 12, 9, 2, 0),
                [
                    account(
                        "a",
                        "账号A（138****0000）",
                        tasks=[
                            task("看视频", RunStatus.FAILED, {"watched": 0, "target": 12}),
                            task("听新闻", RunStatus.FAILED, error="听新闻未完成"),
                        ],
                    )
                ],
            )
            recovered = cycle(
                "run-recovered",
                datetime(2026, 12, 10, 2, 0),
                [
                    account(
                        "a",
                        "账号A（138****0000）",
                        tasks=[
                            task("看视频", RunStatus.SUCCESS, {"watched": 12, "target": 12}),
                            task("听新闻", RunStatus.SUCCESS, {"minutes": 60, "target": 60}),
                        ],
                    )
                ],
            )

            service.after_cycle(failed)
            service.after_cycle(recovered)

            self.assertEqual(len(notifier.messages), 1)
            self.assertIn("【大江每日任务异常】", notifier.messages[0])

    def test_fatal_error_notification_is_formatted_and_sent(self):
        notifier = FakeNotifier()
        with tempfile.TemporaryDirectory() as tmp:
            service = ReportingService(
                notifier=notifier,
                history=RunHistoryStore(Path(tmp) / "history.jsonl"),
                state=NotificationStateStore(Path(tmp) / "state.json"),
                weekly_enabled=False,
            )

            service.notify_fatal_error(RuntimeError("模拟器启动失败"))

            self.assertEqual(len(notifier.messages), 1)
            self.assertIn("【大江任务脚本异常】", notifier.messages[0])
            self.assertIn("RuntimeError: 模拟器启动失败", notifier.messages[0])

    def test_weekly_message_includes_points_check_totals(self):
        item = cycle(
            "run-points",
            datetime(2026, 12, 10, 2, 0),
            [
                account(
                    "a",
                    "账号A（138****0000）",
                    tasks=[
                        task(
                            "看视频",
                            RunStatus.SUCCESS,
                            {"watched": 12, "target": 12, "points_earned": 10},
                        ),
                        task(
                            "听新闻",
                            RunStatus.SUCCESS,
                            {"minutes": 60, "target": 60, "points_earned": 20},
                        ),
                    ],
                )
            ],
        )

        message = build_weekly_message(
            [item],
            datetime(2026, 12, 7, 9, 0),
            datetime(2026, 12, 14, 9, 0),
        )

        self.assertIn("积分核对：+30 分", message)
    def test_weekly_report_is_sent_once_for_the_same_period(self):
        notifier = FakeNotifier()
        with tempfile.TemporaryDirectory() as tmp:
            history = RunHistoryStore(Path(tmp) / "history.jsonl")
            state = NotificationStateStore(Path(tmp) / "state.json")
            service = ReportingService(
                notifier=notifier,
                history=history,
                state=state,
                weekly_enabled=True,
            )
            item = cycle(
                "run-1",
                datetime(2026, 12, 10, 2, 0),
                [
                    account(
                        "a",
                        "账号A（138****0000）",
                        tasks=[
                            task("看视频", RunStatus.SUCCESS, {"watched": 12, "target": 12}),
                            task("听新闻", RunStatus.SUCCESS, {"minutes": 60, "target": 60}),
                        ],
                    )
                ],
            )
            history.append(item)
            now = datetime(2026, 12, 14, 9, 5)

            service.maybe_send_weekly_report(now)
            service.maybe_send_weekly_report(now)

            self.assertEqual(len(notifier.messages), 1)
            self.assertIn("【大江任务周报】", notifier.messages[0])


if __name__ == "__main__":
    unittest.main()
