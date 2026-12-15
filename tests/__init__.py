"""Shared test stubs for optional device/UI dependencies."""
import sys
import types
from unittest.mock import Mock


def _install_stubs():
    if getattr(sys, "_auto_task_test_stubs_installed", False):
        return

    core_adb = types.ModuleType("core.adb")
    core_adb.close_app = Mock()
    core_adb.open_app = Mock()
    core_adb.screencap = Mock()
    core_adb.human_swipe = Mock()
    core_adb.get_clipboard = Mock(return_value="")
    core_adb.open_url = Mock()
    sys.modules.setdefault("core.adb", core_adb)

    core_uia = types.ModuleType("core.uia")
    for name in (
        "tap",
        "texts_of",
        "text_of",
        "exists",
        "swipe_up",
        "swipe_down",
        "device",
        "list_items",
        "attr_of",
        "press_back",
        "current_package",
        "tap_element",
        "tap_ratio",
        "set_text",
        "is_checked",
        "clear_toast",
        "toast_text",
        "dismiss_unlogin_prompt",
    ):
        setattr(core_uia, name, Mock())
    sys.modules.setdefault("core.uia", core_uia)

    sys.modules.setdefault("core.ocr", types.ModuleType("core.ocr"))
    sys.modules.setdefault("core.comment", types.ModuleType("core.comment"))
    sys.modules.setdefault(
        "utils.image_utils",
        types.ModuleType("utils.image_utils"),
    )

    schedule_module = types.ModuleType("schedule")
    schedule_module.every = Mock()
    schedule_module.run_pending = Mock()
    sys.modules.setdefault("schedule", schedule_module)

    sys._auto_task_test_stubs_installed = True


_install_stubs()

import logging

logging.disable(logging.CRITICAL)

