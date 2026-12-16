import tests

import unittest
from unittest.mock import patch

from tasks import listen_news, points, runner, video
from utils.run_result import RunStatus, TaskOutcome, TaskResult


class RunnerTests(unittest.TestCase):
    @patch("tasks.runner.time.sleep")
    @patch("tasks.runner.read_daily_task_statuses")
    @patch("tasks.runner.safe_run_result")
    def test_run_tasks_executes_video_and_listen_and_attaches_points(
        self,
        safe_run_result,
        read_points,
        _sleep,
    ):
        video_result = TaskResult(
            name="看视频",
            status=RunStatus.SUCCESS,
            metrics={"watched": 10, "watch_target": 10, "shared": 12, "share_target": 12},
        )
        listen_result = TaskResult(
            name="听新闻",
            status=RunStatus.SUCCESS,
            metrics={"minutes": 60, "target": 60},
        )
        safe_run_result.side_effect = [video_result, listen_result]
        read_points.return_value = {
            "听新闻": {"progress": 20, "max": 20, "status": "已完成", "completed": True, "raw_progress": "20/20分"},
            "看视频": {"progress": 0, "max": 10, "status": "未完成", "completed": False, "raw_progress": "0/10分"},
            "去分享": {"progress": 2, "max": 12, "status": "未完成", "completed": False, "raw_progress": "2/12分"},
        }
        account = {"name": "账号A", "username": "13812345678", "password": "secret"}

        results = runner.run_tasks(account)

        self.assertEqual([item.name for item in results], ["看视频", "听新闻"])
        self.assertEqual(safe_run_result.call_count, 2)
        self.assertEqual(
            [call.args[1] for call in safe_run_result.call_args_list],
            ["看视频", "听新闻"],
        )
        self.assertEqual(results[0].status, RunStatus.PARTIAL)
        self.assertEqual(results[0].metrics["watch_progress"], 0)
        self.assertEqual(results[0].metrics["share_progress"], 2)
        self.assertEqual(results[0].metrics["points_earned"], 2)
        self.assertEqual(results[0].metrics["points_expected"], 22)
        self.assertEqual(results[1].status, RunStatus.SUCCESS)
        self.assertEqual(results[1].metrics["points_earned"], 20)
        self.assertEqual(results[1].metrics["points_expected"], 20)


class VideoTaskTests(unittest.TestCase):
    @patch("tasks.video._ensure_fullscreen_playing", return_value=True)
    @patch("tasks.video._share_current_video")
    @patch("tasks.video.uia.tap")
    @patch("tasks.video.uia.text_of", return_value="视频标题")
    @patch("tasks.video._go_next_video", return_value="下一个视频")
    @patch("tasks.video.uia.exists", return_value=True)
    @patch("tasks.video._enter_fullscreen", return_value="视频标题")
    @patch("tasks.video._goto_hot_videos", return_value=True)
    @patch("tasks.video.time.sleep")
    def test_video_task_returns_success_metrics(
        self,
        _sleep,
        _goto_hot_videos,
        _enter_fullscreen,
        _exists,
        _go_next_video,
        _text_of,
        _tap,
        share,
        _ensure_fullscreen,
    ):
        share.side_effect = [
            (True, "https://dj.jxnews.com.cn/video?id=1", ""),
            (True, "https://dj.jxnews.com.cn/video?id=2", ""),
        ]

        outcome = video.task_watch_video(watch_target=2, share_target=2, max_attempts=2)

        self.assertIsInstance(outcome, TaskOutcome)
        self.assertEqual(outcome.status, RunStatus.SUCCESS)
        self.assertEqual(
            outcome.metrics,
            {"watched": 2, "watch_target": 2, "shared": 2, "share_target": 2},
        )
        self.assertGreaterEqual(_sleep.call_args_list.count(unittest.mock.call(30)), 2)

    @patch("tasks.video._ensure_fullscreen_playing", return_value=True)
    @patch("tasks.video._share_current_video")
    @patch("tasks.video.uia.tap")
    @patch("tasks.video.uia.text_of", return_value="视频标题")
    @patch("tasks.video._go_next_video", return_value="下一个视频")
    @patch("tasks.video.uia.exists", side_effect=[True, True, True, False])
    @patch("tasks.video._enter_fullscreen", side_effect=["", ""])
    @patch("tasks.video._goto_hot_videos", return_value=True)
    @patch("tasks.video.time.sleep")
    def test_video_task_returns_partial_when_it_stops_early(
        self,
        _sleep,
        _goto_hot_videos,
        _enter_fullscreen,
        _exists,
        _go_next_video,
        _text_of,
        _tap,
        share,
        _ensure_fullscreen,
    ):
        share.return_value = (True, "https://dj.jxnews.com.cn/video?id=1", "")

        outcome = video.task_watch_video(watch_target=2, share_target=2, max_attempts=2)

        self.assertEqual(outcome.status, RunStatus.PARTIAL)
        self.assertEqual(
            outcome.metrics,
            {"watched": 1, "watch_target": 2, "shared": 1, "share_target": 2},
        )

    @patch("tasks.video._ensure_fullscreen_playing", return_value=True)
    @patch("tasks.video._share_current_video")
    @patch("tasks.video.uia.tap")
    @patch("tasks.video.uia.text_of", return_value="视频标题")
    @patch("tasks.video._go_next_video", return_value="下一个视频")
    @patch("tasks.video.uia.exists", return_value=True)
    @patch("tasks.video._enter_fullscreen", return_value="视频标题")
    @patch("tasks.video._goto_hot_videos", return_value=True)
    @patch("tasks.video.time.sleep")
    def test_video_is_partial_when_watching_works_but_share_fails(
        self,
        _sleep,
        _goto_hot_videos,
        _enter_fullscreen,
        _exists,
        _go_next_video,
        _text_of,
        _tap,
        share,
        _ensure_fullscreen,
    ):
        share.return_value = (False, "", "剪贴板读取失败")

        outcome = video.task_watch_video(watch_target=1, share_target=1, max_attempts=1)

        self.assertEqual(outcome.status, RunStatus.PARTIAL)
        self.assertEqual(
            outcome.metrics,
            {"watched": 1, "watch_target": 1, "shared": 0, "share_target": 1},
        )
        self.assertIn("未达到每日积分任务目标", outcome.error)

    def test_video_outcome_uses_independent_watch_and_share_targets(self):
        success = video._video_outcome(10, 12, 10, 12, "")
        missing_watch = video._video_outcome(9, 12, 10, 12, "")
        missing_share = video._video_outcome(10, 11, 10, 12, "")

        self.assertEqual(success.status, RunStatus.SUCCESS)
        self.assertEqual(missing_watch.status, RunStatus.PARTIAL)
        self.assertEqual(missing_share.status, RunStatus.PARTIAL)
        self.assertIn("未达到每日积分任务目标", missing_watch.error)
        self.assertIn("未达到每日积分任务目标", missing_share.error)

    @patch("tasks.video.uia.tap")
    @patch("tasks.video.uia.exists", return_value=True)
    def test_fullscreen_playing_check_does_not_click_player(
        self,
        _exists,
        tap,
    ):
        self.assertTrue(video._ensure_fullscreen_playing())
        tap.assert_not_called()

    @patch("tasks.video._enter_fullscreen", return_value="恢复视频")
    @patch("tasks.video._goto_hot_videos", return_value=True)
    @patch("tasks.video.uia.exists", return_value=False)
    def test_ensure_watch_screen_reenters_video_page(
        self,
        _exists,
        _goto_hot_videos,
        _enter_fullscreen,
    ):
        self.assertTrue(video._ensure_watch_screen())
        _goto_hot_videos.assert_called_once()
        _enter_fullscreen.assert_called_once()

    @patch("tasks.video.time.sleep")
    @patch("tasks.video.uia.text_of", return_value="视频标题")
    @patch("tasks.video.uia.exists", return_value=True)
    @patch("tasks.video.uia.tap_ratio", return_value=True)
    @patch("tasks.video.uia.tap_element", return_value=True)
    @patch("tasks.video._ensure_playing", return_value=True)
    @patch("tasks.video._pick_card", return_value={"element": object(), "title": "视频标题"})
    def test_enter_fullscreen_uses_non_center_tap(
        self,
        _pick_card,
        _ensure_playing,
        tap_element,
        tap_ratio,
        _exists,
        _text_of,
        _sleep,
    ):
        result = video._enter_fullscreen()

        self.assertEqual(result, "视频标题")
        tap_element.assert_called_once()
        tap_ratio.assert_called_once()

    @patch("tasks.video.time.sleep")
    @patch("tasks.video.uia.text_of")
    @patch("tasks.video.uia.swipe_down")
    @patch("tasks.video.uia.swipe_up")
    def test_go_next_video_falls_back_to_other_direction(
        self,
        swipe_up,
        swipe_down,
        text_of,
        _sleep,
    ):
        text_of.side_effect = ["旧标题", "新标题"]

        result = video._go_next_video("旧标题")

        self.assertEqual(result, "新标题")
        swipe_up.assert_called_once()
        swipe_down.assert_called_once()

    @patch("tasks.video.random.uniform", return_value=0.9)
    @patch("tasks.video.time.sleep")
    @patch("tasks.video.uia.text_of", return_value="新标题")
    @patch("tasks.video.uia.swipe_up")
    def test_go_next_video_uses_short_random_settle_time(
        self,
        swipe_up,
        _text_of,
        _sleep,
        _uniform,
    ):
        result = video._go_next_video("旧标题")

        self.assertEqual(result, "新标题")
        swipe_up.assert_called_once()
        _uniform.assert_called_once_with(0.8, 1.2)
        _sleep.assert_called_once_with(0.9)

    @patch("tasks.video.time.sleep")
    @patch("tasks.video.uia.exists", return_value=True)
    @patch("tasks.video.adb.open_url")
    @patch(
        "tasks.video._clipboard_candidates",
        side_effect=[
            ["https://dj.jxnews.com.cn/video?id=2"],
            ["https://dj.jxnews.com.cn/video?id=3"],
        ],
    )
    @patch("tasks.video.uia.tap", return_value=True)
    def test_share_ignores_stale_clipboard_and_uses_new_url(
        self,
        _tap,
        _clipboard,
        _open_url,
        _exists,
        _sleep,
    ):
        new_url = "https://dj.jxnews.com.cn/video?id=3"

        ok, url, error = video._share_current_video("")

        self.assertTrue(ok)
        self.assertEqual(url, new_url)
        self.assertEqual(error, "")

    @patch("tasks.video.uia.device")
    @patch("tasks.video.adb.get_clipboard", return_value="")
    def test_clipboard_candidates_include_device_clipboard(self, _pc_clipboard, device):
        url = "https://dj.jxnews.com.cn/video?id=3"
        device.return_value.clipboard = url

        values = video._clipboard_candidates()

        self.assertIn(url, values)

    @patch("tasks.video.logger.warning")
    @patch("tasks.video.uia.device")
    @patch(
        "tasks.video.adb.get_clipboard",
        side_effect=RuntimeError("OpenClipboard failed"),
    )
    def test_device_clipboard_is_first_and_pc_error_logs_once(
        self,
        _pc_clipboard,
        device,
        warning,
    ):
        url = "https://dj.jxnews.com.cn/video?id=3"
        device.return_value.clipboard = url
        state = video._new_clipboard_state()

        first = video._clipboard_candidates(state)
        second = video._clipboard_candidates(state)

        self.assertEqual(first[0], url)
        self.assertEqual(second[0], url)
        warning.assert_called_once()
        self.assertIn("PC 剪贴板不可用", str(warning.call_args))


class ListenTaskTests(unittest.TestCase):
    @patch("tasks.listen_news._wait_for_listen_completion")
    @patch("tasks.listen_news.uia.text_of", return_value="暂停")
    @patch("tasks.listen_news.uia.tap", return_value=True)
    @patch("tasks.listen_news.uia.exists", return_value=True)
    @patch("tasks.listen_news._listen_status", return_value=("ing", 1, 59))
    @patch("tasks.listen_news.goto_bottom_tab", return_value=True)
    @patch("tasks.listen_news.time.sleep")
    def test_listen_task_wraps_wait_result(
        self,
        _sleep,
        _goto_bottom_tab,
        _listen_status,
        _exists,
        _tap,
        _text_of,
        wait_for_completion,
    ):
        wait_for_completion.return_value = TaskOutcome.success(
            {"minutes": 60, "target": 60}
        )

        outcome = listen_news.task_listen_news()

        self.assertEqual(outcome.status, RunStatus.SUCCESS)
        self.assertEqual(outcome.metrics, {"minutes": 60, "target": 60})
        wait_for_completion.assert_called_once_with(59)

    @patch("tasks.listen_news._recover_listen_playback", return_value=True)
    @patch("tasks.listen_news.uia.exists", return_value=True)
    @patch("tasks.listen_news.time.sleep")
    @patch("tasks.listen_news.time.monotonic", return_value=0)
    @patch("tasks.listen_news._listen_status")
    def test_listen_wait_recovers_stalled_playback(
        self,
        listen_status,
        _monotonic,
        _sleep,
        _exists,
        recover,
    ):
        listen_status.side_effect = [
            ("ing", 2, 58),
            ("done", None, 60),
        ]

        outcome = listen_news._wait_for_listen_completion(58)

        self.assertEqual(outcome.status, RunStatus.SUCCESS)
        self.assertEqual(outcome.metrics, {"minutes": 60, "target": 60})
        recover.assert_called_once()

    @patch("tasks.listen_news._listen_status")
    @patch("tasks.listen_news.uia.exists", return_value=True)
    @patch("tasks.listen_news.time.sleep")
    @patch("tasks.listen_news.time.monotonic", return_value=0)
    def test_listen_wait_polls_every_ten_minutes(
        self,
        _monotonic,
        sleep,
        _exists,
        listen_status,
    ):
        listen_status.return_value = ("done", None, 60)

        outcome = listen_news._wait_for_listen_completion(0)

        self.assertEqual(outcome.status, RunStatus.SUCCESS)
        sleep.assert_called_once_with(600)

    @patch("tasks.listen_news._recover_listen_playback", return_value=True)
    @patch("tasks.listen_news._listen_status")
    @patch("tasks.listen_news.uia.exists", return_value=True)
    @patch("tasks.listen_news.time.sleep")
    @patch("tasks.listen_news.time.monotonic", return_value=0)
    def test_listen_wait_fails_after_zero_progress_on_next_ten_minute_poll(
        self,
        _monotonic,
        sleep,
        _exists,
        listen_status,
        recover,
    ):
        listen_status.side_effect = [
            ("ing", 60, 0),
            ("ing", 60, 0),
        ]

        outcome = listen_news._wait_for_listen_completion(0)

        self.assertEqual(outcome.status, RunStatus.FAILED)
        self.assertIn("零进度恢复后仍无进展", outcome.error)
        recover.assert_called_once()
        self.assertEqual(
            [call.args for call in sleep.call_args_list],
            [(600,), (600,)],
        )


class PointsTests(unittest.TestCase):
    def test_parse_task_statuses_from_webview_nodes(self):
        nodes = [
            {"text": "听新闻", "x": 100, "y": 100},
            {"text": "20/20分", "x": 300, "y": 110},
            {"text": "已完成", "x": 700, "y": 115},
            {"text": "看视频", "x": 100, "y": 400},
            {"text": "0/10分", "x": 300, "y": 410},
            {"text": "未完成", "x": 700, "y": 415},
            {"text": "去分享", "x": 100, "y": 700},
            {"text": "2/12分", "x": 300, "y": 710},
            {"text": "未完成", "x": 700, "y": 715},
        ]

        statuses = points._parse_task_statuses_from_nodes(nodes)

        self.assertTrue(statuses["听新闻"]["completed"])
        self.assertEqual(statuses["听新闻"]["progress"], 20)
        self.assertFalse(statuses["看视频"]["completed"])
        self.assertEqual(statuses["去分享"]["progress"], 2)

    def test_attach_task_status_metrics_uses_integration_page_as_source(self):
        video_result = TaskResult(
            name="看视频",
            status=RunStatus.SUCCESS,
            metrics={"watched": 10, "watch_target": 10, "shared": 12, "share_target": 12},
        )
        listen_result = TaskResult(
            name="听新闻",
            status=RunStatus.PARTIAL,
            metrics={"minutes": 66, "target": 60},
            error="旧错误",
        )
        statuses = {
            "听新闻": {"progress": 20, "max": 20, "status": "已完成", "completed": True, "raw_progress": "20/20分"},
            "看视频": {"progress": 0, "max": 10, "status": "未完成", "completed": False, "raw_progress": "0/10分"},
            "去分享": {"progress": 2, "max": 12, "status": "未完成", "completed": False, "raw_progress": "2/12分"},
        }

        with patch.object(points.logger, "warning") as warning:
            points.attach_task_status_metrics(
                [video_result, listen_result],
                statuses,
            )

        self.assertEqual(video_result.status, RunStatus.PARTIAL)
        self.assertEqual(video_result.metrics["points_earned"], 2)
        self.assertEqual(video_result.metrics["points_expected"], 22)
        self.assertEqual(listen_result.status, RunStatus.SUCCESS)
        self.assertEqual(listen_result.metrics["points_earned"], 20)
        self.assertEqual(listen_result.error, "")
        self.assertTrue(warning.called)


if __name__ == "__main__":
    unittest.main()



