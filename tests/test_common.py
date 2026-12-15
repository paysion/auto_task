import tests

import unittest
from unittest.mock import Mock, patch

from utils.common import NonRetryableError, safe_run_result
from utils.run_result import RunStatus, TaskOutcome


class SafeRunResultTests(unittest.TestCase):
    @patch("utils.common.adb.open_app")
    @patch("utils.common.adb.close_app")
    def test_retries_failed_outcome_and_returns_attempt_count(self, close_app, open_app):
        first = TaskOutcome.failed("第一次失败")
        second = TaskOutcome.success({"watched": 12, "target": 12})
        task_fn = Mock(side_effect=[first, second])

        result = safe_run_result(task_fn, "看视频", retries=3)

        self.assertEqual(result.status, RunStatus.SUCCESS)
        self.assertEqual(result.attempts, 2)
        self.assertEqual(result.metrics, {"watched": 12, "target": 12})
        self.assertEqual(task_fn.call_count, 2)
        close_app.assert_called_once()
        open_app.assert_called_once()

    def test_partial_outcome_is_returned_without_retry(self):
        task_fn = Mock(
            return_value=TaskOutcome.partial(
                {"watched": 10, "target": 12},
                "只完成了 10 个视频",
            )
        )

        result = safe_run_result(task_fn, "看视频", retries=3)

        self.assertEqual(result.status, RunStatus.PARTIAL)
        self.assertEqual(result.attempts, 1)
        self.assertEqual(result.error, "只完成了 10 个视频")
        self.assertEqual(task_fn.call_count, 1)

    @patch("utils.common._restart_app")
    def test_non_retryable_error_stops_immediately(self, restart_app):
        task_fn = Mock(side_effect=NonRetryableError("手机号或密码错误"))

        result = safe_run_result(task_fn, "登录", retries=3)

        self.assertEqual(result.status, RunStatus.FAILED)
        self.assertEqual(result.attempts, 1)
        self.assertEqual(result.error, "手机号或密码错误")
        self.assertEqual(task_fn.call_count, 1)
        restart_app.assert_not_called()


if __name__ == "__main__":
    unittest.main()
