import tests

import unittest

from utils.run_result import (
    AccountResult,
    CycleResult,
    RunStatus,
    TaskResult,
    account_display_name,
    mask_account,
)


class RunResultTests(unittest.TestCase):
    def test_account_is_partial_when_one_task_is_not_successful(self):
        account = AccountResult(
            account_key="a1",
            display_name="账号A（138****0000）",
            login_status=RunStatus.SUCCESS,
            tasks=[
                TaskResult(name="看视频", status=RunStatus.SUCCESS),
                TaskResult(name="听新闻", status=RunStatus.PARTIAL),
            ],
        )

        self.assertEqual(account.status, RunStatus.PARTIAL)

    def test_cycle_status_is_failed_when_no_account_succeeds(self):
        cycle = CycleResult(
            run_id="run-1",
            accounts=[
                AccountResult(
                    account_key="a1",
                    display_name="账号A",
                    login_status=RunStatus.FAILED,
                    tasks=[
                        TaskResult.skipped("看视频", "登录失败"),
                        TaskResult.skipped("听新闻", "登录失败"),
                    ],
                )
            ],
        )

        self.assertEqual(cycle.status, RunStatus.FAILED)
        self.assertEqual(cycle.accounts_succeeded, 0)
        self.assertEqual(cycle.accounts_failed, 1)

    def test_cycle_round_trip_preserves_metrics(self):
        cycle = CycleResult(
            run_id="run-2",
            accounts=[
                AccountResult(
                    account_key="a2",
                    display_name="账号B（139****1111）",
                    login_status=RunStatus.SUCCESS,
                    tasks=[
                        TaskResult(
                            name="看视频",
                            status=RunStatus.SUCCESS,
                            attempts=2,
                            metrics={"watched": 12, "target": 12},
                        ),
                        TaskResult(
                            name="听新闻",
                            status=RunStatus.SUCCESS,
                            metrics={"minutes": 60, "target": 60},
                        ),
                    ],
                )
            ],
        )

        restored = CycleResult.from_dict(cycle.to_dict())

        self.assertEqual(restored.run_id, "run-2")
        self.assertEqual(restored.status, RunStatus.SUCCESS)
        self.assertEqual(restored.accounts[0].tasks[0].attempts, 2)
        self.assertEqual(
            restored.accounts[0].tasks[0].metrics,
            {"watched": 12, "target": 12},
        )

    def test_display_name_uses_alias_and_masks_phone(self):
        account = {"name": "主账号", "username": "13812345678"}

        self.assertEqual(mask_account(account["username"]), "138****5678")
        self.assertEqual(account_display_name(account), "主账号（138****5678）")

    def test_feishu_open_id_is_not_written_to_history(self):
        item = AccountResult(
            account_key="a1",
            display_name="账号A（138****0000）",
            login_status=RunStatus.SUCCESS,
            feishu_open_id="ou_account_a",
        )

        self.assertNotIn("feishu_open_id", item.to_dict())


if __name__ == "__main__":
    unittest.main()
