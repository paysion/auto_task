import tests

import unittest
from unittest.mock import patch

from utils import account_switcher


class AccountSwitcherTests(unittest.TestCase):
    @patch("utils.account_switcher.safe_run", return_value=True)
    def test_switch_to_account_logs_out_then_logs_in(self, safe_run):
        account = {
            "name": "账号A",
            "username": "13812345678",
            "password": "secret",
        }

        result = account_switcher.switch_to_account(account)

        self.assertTrue(result)
        self.assertEqual(safe_run.call_count, 2)
        self.assertEqual(safe_run.call_args_list[0].args[1], "退出")
        self.assertEqual(safe_run.call_args_list[1].args[1], "登录")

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
    @patch("utils.account_switcher.safe_run", side_effect=[False, True])
    def test_switch_to_account_does_not_login_when_logout_fails(self, safe_run):
        account = {
            "name": "账号A",
            "username": "13812345678",
            "password": "secret",
        }

        result = account_switcher.switch_to_account(account)

        self.assertFalse(result)
        self.assertEqual(safe_run.call_count, 1)


if __name__ == "__main__":
    unittest.main()
