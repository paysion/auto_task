import tests

import unittest
from unittest.mock import patch

from utils import account_switcher
from utils.run_result import RunStatus, TaskResult


def run_result(name, status=RunStatus.SUCCESS, error=""):
    return TaskResult(name=name, status=status, error=error)


class AccountSwitcherTests(unittest.TestCase):
    @patch("utils.account_switcher.time.sleep")
    @patch("utils.account_switcher.uia.tap", return_value=True)
    @patch("utils.account_switcher.uia.dismiss_unlogin_prompt")
    def test_goto_mine_dismisses_unlogin_prompt_before_navigation(
        self,
        dismiss_unlogin_prompt,
        tap,
        _sleep,
    ):
        result = account_switcher._goto_mine()

        self.assertTrue(result)
        dismiss_unlogin_prompt.assert_called_once_with()
        tap.assert_called_once_with(
            "底部「我的」tab",
            rid=account_switcher.settings.ID_BOTTOM_TAB_TEXT,
            text="我的",
        )

    @patch("utils.account_switcher.safe_run_result")
    def test_switch_to_account_logs_out_then_logs_in(self, safe_run_result):
        account = {
            "name": "账号A",
            "username": "13812345678",
            "password": "secret",
        }
        safe_run_result.side_effect = [
            run_result("退出"),
            run_result("登录"),
        ]

        result = account_switcher.switch_to_account(account)

        self.assertTrue(result)
        self.assertEqual(safe_run_result.call_count, 2)
        self.assertEqual(safe_run_result.call_args_list[0].args[1], "退出")
        self.assertEqual(safe_run_result.call_args_list[1].args[1], "登录")

    @patch("utils.account_switcher.login")
    @patch("utils.account_switcher._is_logged_in", return_value=True)
    @patch("utils.account_switcher._goto_mine", return_value=True)
    def test_ensure_logged_in_rejects_unknown_existing_session(
        self,
        _goto_mine,
        _is_logged_in,
        login,
    ):
        result = account_switcher.ensure_logged_in("13812345678", "secret")

        self.assertFalse(result)
        login.assert_not_called()
    @patch("utils.account_switcher.safe_run_result")
    def test_switch_to_account_does_not_login_when_logout_fails(
        self,
        safe_run_result,
    ):
        account = {
            "name": "账号A",
            "username": "13812345678",
            "password": "secret",
        }
        safe_run_result.return_value = run_result(
            "退出",
            RunStatus.FAILED,
            "未找到退出按钮",
        )

        result = account_switcher.switch_to_account(account)

        self.assertFalse(result)
        self.assertIn("未找到退出按钮", result.error)
        self.assertEqual(safe_run_result.call_count, 1)

    @patch("utils.account_switcher.safe_run_result")
    def test_switch_to_account_returns_credential_failure_reason(
        self,
        safe_run_result,
    ):
        account = {
            "name": "账号A",
            "username": "13812345678",
            "password": "wrong-password",
        }
        reason = "手机号或密码错误，请检查 config/.env"
        safe_run_result.side_effect = [
            run_result("退出"),
            run_result("登录", RunStatus.FAILED, reason),
        ]

        result = account_switcher.switch_to_account(account)

        self.assertFalse(result)
        self.assertEqual(result.error, reason)

    def test_credential_error_is_classified_as_non_retryable(self):
        message = account_switcher._non_retryable_login_error(
            "账号或密码错误"
        )

        self.assertIn("config/.env", message)
        self.assertIn("账号或密码错误", message)

    def test_unknown_toast_is_not_treated_as_credential_error(self):
        self.assertEqual(
            account_switcher._non_retryable_login_error("网络连接失败"),
            "",
        )

    @patch("utils.account_switcher.time.sleep")
    @patch("utils.account_switcher.uia.toast_text")
    @patch("utils.account_switcher.uia.clear_toast")
    @patch("utils.account_switcher.uia.tap", return_value=True)
    @patch("utils.account_switcher.uia.set_text", return_value=True)
    @patch("utils.account_switcher.uia.is_checked", return_value=True)
    @patch("utils.account_switcher._is_logged_in", return_value=False)
    @patch("utils.account_switcher._goto_mine", return_value=True)
    @patch("utils.account_switcher._close_login_panel_if_open")
    def test_login_raises_immediately_on_wrong_credentials(
        self,
        _close_login_panel,
        _goto_mine,
        _is_logged_in,
        _is_checked,
        _set_text,
        _tap,
        clear_toast,
        toast_text,
        _sleep,
    ):
        toast_text.return_value = "账号或密码错误"

        with self.assertRaises(account_switcher.LoginCredentialError):
            account_switcher.login("13812345678", "wrong-password")

        clear_toast.assert_called_once()


if __name__ == "__main__":
    unittest.main()
