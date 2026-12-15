import tests

import unittest
from unittest.mock import call, patch

from tasks import navigation


class NavigationTests(unittest.TestCase):
    @patch("tasks.navigation.time.sleep")
    @patch("tasks.navigation.uia.dismiss_unlogin_prompt")
    @patch("tasks.navigation.uia.tap", return_value=True)
    def test_goto_bottom_tab_dismisses_popup_before_tap(
        self,
        tap,
        dismiss_unlogin_prompt,
        _sleep,
    ):
        result = navigation.goto_bottom_tab("我的")

        self.assertTrue(result)
        dismiss_unlogin_prompt.assert_called_once_with()
        tap.assert_called_once_with(
            "底部「我的」tab",
            rid=navigation.selectors.ID_BOTTOM_TAB_TEXT,
            text="我的",
        )

    @patch("tasks.navigation.time.sleep")
    @patch("tasks.navigation.uia.device")
    @patch("tasks.navigation.uia.press_back")
    @patch("tasks.navigation.uia.dismiss_unlogin_prompt")
    @patch("tasks.navigation.uia.tap")
    def test_goto_bottom_tab_retries_with_popup_cleanup(
        self,
        tap,
        dismiss_unlogin_prompt,
        press_back,
        device,
        _sleep,
    ):
        tap.side_effect = [False, False, False, True]

        result = navigation.goto_bottom_tab("新闻")

        self.assertTrue(result)
        self.assertEqual(dismiss_unlogin_prompt.call_count, 4)
        self.assertEqual(press_back.call_count, 3)
        device.return_value.app_start.assert_called_once_with(
            navigation.selectors.DJ_NEWS_PACKAGE
        )
        self.assertEqual(
            tap.call_args_list[0],
            call(
                "底部「新闻」tab",
                rid=navigation.selectors.ID_BOTTOM_TAB_TEXT,
                text="新闻",
            ),
        )


if __name__ == "__main__":
    unittest.main()
