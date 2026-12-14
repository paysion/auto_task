import tests

import subprocess
import unittest
from unittest.mock import Mock, patch

import config.settings as settings
import core.mumu as mumu


class MuMuTests(unittest.TestCase):
    def test_wait_for_ready_checks_candidates_in_configured_order(self):
        checked = []

        def ready(address):
            checked.append(address)
            return address == "127.0.0.1:5555"

        with patch.object(
            mumu,
            "_connect_device",
        ), patch.object(
            mumu,
            "check_device_ready",
            side_effect=ready,
        ):
            selected = mumu.wait_for_ready(
                devices=("127.0.0.1:16384", "127.0.0.1:5555"),
                timeout=10,
            )

        self.assertEqual(selected, "127.0.0.1:5555")
        self.assertEqual(
            checked,
            ["127.0.0.1:16384", "127.0.0.1:5555"],
        )

    def test_check_device_ready_requires_boot_completed(self):
        completed = subprocess.CompletedProcess(
            args=[],
            returncode=0,
            stdout="1\n",
            stderr="",
        )
        with patch.object(
            mumu,
            "_device_state",
            return_value="device",
        ), patch.object(
            mumu,
            "_run_adb",
            return_value=completed,
        ):
            self.assertTrue(mumu.check_device_ready("127.0.0.1:16384"))

    def test_existing_device_is_reused_and_kept_for_if_launched_policy(self):
        with patch.object(
            settings,
            "MUMU_SHUTDOWN_POLICY",
            "if_launched",
        ), patch.object(
            mumu,
            "_manager_binary",
            return_value="MuMuManager.exe",
        ), patch.object(
            mumu,
            "_adb_binary",
            return_value="adb.exe",
        ), patch.object(
            mumu,
            "wait_for_ready",
            return_value="127.0.0.1:16384",
        ), patch.object(
            mumu,
            "launch_instance",
        ) as launch, patch.object(
            mumu,
            "shutdown_instance",
        ) as shutdown:
            with mumu.emulator_session() as selected:
                self.assertEqual(selected, "127.0.0.1:16384")
                self.assertEqual(settings.DEVICE, "127.0.0.1:16384")

        launch.assert_not_called()
        shutdown.assert_not_called()

    def test_existing_device_is_closed_for_always_policy(self):
        original_device = settings.DEVICE
        with patch.object(
            settings,
            "MUMU_SHUTDOWN_POLICY",
            "always",
        ), patch.object(
            mumu,
            "_manager_binary",
            return_value="MuMuManager.exe",
        ), patch.object(
            mumu,
            "_adb_binary",
            return_value="adb.exe",
        ), patch.object(
            mumu,
            "wait_for_ready",
            return_value="127.0.0.1:16384",
        ), patch.object(
            mumu,
            "shutdown_instance",
            return_value=True,
        ) as shutdown:
            with mumu.emulator_session() as selected:
                self.assertEqual(selected, "127.0.0.1:16384")

        shutdown.assert_called_once_with()
        self.assertEqual(settings.DEVICE, original_device)

    def test_launched_instance_is_closed_after_ready_timeout(self):
        with patch.object(
            mumu,
            "_manager_binary",
            return_value="MuMuManager.exe",
        ), patch.object(
            mumu,
            "_adb_binary",
            return_value="adb.exe",
        ), patch.object(
            mumu,
            "wait_for_ready",
            side_effect=[None, None],
        ), patch.object(
            mumu,
            "launch_instance",
        ) as launch, patch.object(
            mumu,
            "connect_instance_adb",
        ) as connect_adb, patch.object(
            mumu,
            "shutdown_instance",
            return_value=True,
        ) as shutdown, patch.object(
            mumu.time,
            "sleep",
        ):
            with self.assertRaises(mumu.MuMuError):
                with mumu.emulator_session():
                    pass

        launch.assert_called_once_with()
        connect_adb.assert_called_once_with()
        shutdown.assert_called_once_with()

    def test_launch_instance_uses_configured_instance_index(self):
        with patch.object(
            settings,
            "MUMU_INSTANCE_INDEX",
            3,
        ), patch.object(
            mumu,
            "_run_manager",
            return_value=Mock(),
        ) as run_manager:
            mumu.launch_instance()

        run_manager.assert_called_once_with(
            ["control", "-v", "3", "launch"],
            description="启动 MuMu 实例",
        )


if __name__ == "__main__":
    unittest.main()
