import tests

import unittest
from contextlib import contextmanager
from unittest.mock import Mock, patch

import main as main_module


class MainTests(unittest.TestCase):
    def test_run_once_with_managed_emulator_uses_selected_device(self):
        reporting = Mock()
        call_order = []

        @contextmanager
        def fake_session():
            yield "127.0.0.1:16384"

        with patch.object(
            main_module.scheduler,
            "get_reporting_service",
            return_value=reporting,
        ), patch.object(
            main_module.mumu,
            "emulator_session",
            side_effect=fake_session,
        ), patch.object(
            main_module.adb,
            "open_app",
            side_effect=lambda component: call_order.append("open_app") or True,
        ) as open_app, patch.object(
            main_module.scheduler,
            "run_all_accounts",
            side_effect=lambda **kwargs: call_order.append("run_tasks"),
        ) as run_all_accounts:
            exit_code = main_module.run_once(manage_emulator=True)

        self.assertEqual(exit_code, 0)
        open_app.assert_called_once_with(
            "com.jxnews.jxttn/"
            "com.zjonline.xsb_main.MainAliasActivity.MainAliasActivityDefault"
        )
        run_all_accounts.assert_called_once_with(reporting_service=reporting)
        self.assertEqual(call_order, ["open_app", "run_tasks"])

    def test_run_once_stops_when_news_app_cannot_open(self):
        reporting = Mock()

        @contextmanager
        def fake_session():
            yield "127.0.0.1:5555"

        with patch.object(
            main_module.scheduler,
            "get_reporting_service",
            return_value=reporting,
        ), patch.object(
            main_module.mumu,
            "emulator_session",
            side_effect=fake_session,
        ), patch.object(
            main_module.adb,
            "open_app",
            return_value=False,
        ), patch.object(
            main_module.scheduler,
            "run_all_accounts",
        ) as run_all_accounts:
            exit_code = main_module.run_once(manage_emulator=True)

        self.assertEqual(exit_code, 1)
        run_all_accounts.assert_not_called()
        reporting.notify_fatal_error.assert_called_once()

    def test_run_once_notifies_after_emulator_start_failure(self):
        reporting = Mock()

        with patch.object(
            main_module.scheduler,
            "get_reporting_service",
            return_value=reporting,
        ), patch.object(
            main_module.mumu,
            "emulator_session",
            side_effect=RuntimeError("start failed"),
        ):
            exit_code = main_module.run_once(manage_emulator=True)

        self.assertEqual(exit_code, 1)
        reporting.notify_fatal_error.assert_called_once()


if __name__ == "__main__":
    unittest.main()
