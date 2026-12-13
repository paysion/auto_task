"""任务模块兼容入口。

实际实现已拆分到 listen_news.py / video.py / live.py / news.py / points.py，
保留本文件是为了兼容旧调用和旧脚本。
"""
from config.requirements import (
    LISTEN_POINTS_TARGET,
    LISTEN_TARGET_MINUTES,
    VIDEO_MAX_ATTEMPTS,
    VIDEO_SHARE_POINTS,
    VIDEO_SHARE_TARGET,
    VIDEO_WATCH_POINTS,
    VIDEO_WATCH_SECONDS,
    VIDEO_WATCH_TARGET,
)
from tasks.listen_news import (
    _listen_partial_outcome,
    _listen_status,
    _read_listen_status_with_retry,
    _recover_listen_playback,
    _wait_for_listen_completion,
    task_listen_news,
)
from tasks.live import _tap_live_card, task_watch_living_video
from tasks.navigation import goto_bottom_tab as _goto_bottom_tab
from tasks.navigation import goto_sub_tab as _goto_sub_tab
from tasks.news import _comment_current_news, _pick_news_item, task_watch_news
from tasks.points import (
    attach_task_status_metrics as _attach_task_status_metrics,
    read_daily_task_statuses as _read_daily_task_statuses,
)
from tasks.runner import run_tasks
from tasks.video import (
    _clipboard_candidates,
    _ensure_fullscreen_playing,
    _ensure_playing,
    _enter_fullscreen,
    _goto_hot_videos,
    _pick_card,
    _share_current_video,
    _video_outcome,
    task_watch_video,
)
