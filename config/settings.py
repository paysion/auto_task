import os
import json
from config.selectors import (
    DJ_NEWS_PACKAGE,
    DJ_NEWS_ACTIVITY,
    ID_BOTTOM_TAB_TEXT,
    ID_SUB_TAB,
    ID_VIDEO_CARD,
    ID_VIDEO_TITLE,
    ID_PLAYER_VIEW,
    ID_PLAYER_PROGRESS,
    ID_VIDEO_DURATION,
    ID_FULLSCREEN_PLAYER,
    ID_FULLSCREEN_BACK,
    ID_SHARE,
    ID_SHARE_ITEM,
    ID_SHARE_CANCEL,
    ID_LISTEN_DIALOG,
    ID_LISTEN_PLAYTIME,
    ID_LISTEN_TOGGLE,
    ID_LISTEN_TOGGLE_TEXT,
    ID_LISTEN_CLOSE,
    ID_LISTEN_BAR,
    ID_LIVE_TAG,
    ID_LIVE_PLAY,
    ID_LIVE_PLAYER,
    ID_LIVE_TITLE,
    ID_NEWS_ITEM_TITLE,
    ID_NEWS_BACK,
    ID_COMMENT_BOX,
    ID_COMMENT_INPUT,
    ID_COMMENT_SEND,
    ID_NICKNAME,
    ID_BTN_LOGOUT,
    ID_DIALOG_CONFIRM,
    ID_LOGIN_CLOSE,
    ID_PWD_LOGIN_TOGGLE,
    ID_LOGIN_PHONE,
    ID_LOGIN_NAME,
    ID_LOGIN_PWD,
    ID_LOGIN_BTN,
    ID_LOGIN_AGREE,
)


# ------------------------------
# 百度 OCR 配置（从环境变量读取，多个账号请求失败时自动切换）
# ------------------------------
def _load_json_env(name, default):
    """从环境变量读取 JSON 值，非法 JSON 或为空时返回默认值"""
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        return json.loads(raw)
    except json.JSONDecodeError as e:
        raise RuntimeError(f"环境变量 {name} 不是合法 JSON: {e}") from e


def _load_csv_env(name, default):
    """从环境变量读取逗号分隔的列表，自动去重并保留顺序。"""
    raw = os.getenv(name, "").strip() or default
    values = []
    for item in raw.split(","):
        value = item.strip()
        if value and value not in values:
            values.append(value)
    return tuple(values)


OCR_ACCOUNTS = _load_json_env("OCR_ACCOUNTS", [])


ADB_EXECUTABLE = os.getenv("ADB_EXECUTABLE", "adb").strip() or "adb"
ADB_DEVICES = _load_csv_env(
    "ADB_DEVICES",
    "127.0.0.1:16384,127.0.0.1:5555",
)
if not ADB_DEVICES:
    raise RuntimeError("环境变量 ADB_DEVICES 至少需要包含一个设备地址")

# 当前选中的设备。MuMu 管理流程启动后会根据实际就绪情况更新此值。
DEVICE = ADB_DEVICES[0]

SCREENSHOT_DIR = "templates/screenshots/"
BUTTON_DIR = "templates/buttons/"

DEEPSEEK_API = os.getenv("DEEPSEEK_API", "https://api.deepseek.com")
DEEPSEEK_API_KEY = os.getenv("DEEPSEEK_API_KEY", "")


# 正在直播和直播回顾的按钮
LIVING_VIDEO_BTN_PATH = "templates/buttons/living_video_btn.png"
LIVE_VIDEO_BTN_PATH = "templates/buttons/live_video_btn.png"
VIDEO_BTN_PATH = "templates/buttons/video_btn.png"
NEWS_BTN_PATH = "templates/buttons/news_btn.png"
NEWS_BTN_02_PATH = "templates/buttons/news_btn_02.png"
NEWS_BTN_03_PATH = "templates/buttons/news_btn_03.png"
MINE_BTN_PATH = "templates/buttons/mine_btn.png"
MINE_BTN_02_PATH = "templates/buttons/mine_btn_02.png"
MINE_BTN_03_PATH = "templates/buttons/mine_btn_03.png"
MINE_BTN_04_PATH = "templates/buttons/mine_btn_04.png"
LOGIN_PWD_BTN_PATH = "templates/buttons/login_pwd_btn.png"
LOGOUT_BTN_PATH = "templates/buttons/logout_btn.png"
LISTEN_PLAY_BTN_PATH = "templates/buttons/listen_play_btn.png"



# ------------------------------
# 通知与调度配置（非敏感）
# ------------------------------
def _load_bool_env(name, default):
    raw = os.getenv(name, "").strip().lower()
    if not raw:
        return default
    return raw not in {"0", "false", "no", "off"}


def _load_int_env(name, default):
    raw = os.getenv(name, "").strip()
    if not raw:
        return default
    try:
        return int(raw)
    except ValueError:
        raise RuntimeError(f"环境变量 {name} 必须是整数") from None


FEISHU_NOTIFY_ENABLED = _load_bool_env("FEISHU_NOTIFY_ENABLED", True)
FEISHU_WEBHOOK = os.getenv("FEISHU_WEBHOOK", "").strip()
FEISHU_SECRET = os.getenv("FEISHU_SECRET", "").strip()
FEISHU_TIMEOUT = _load_int_env("FEISHU_TIMEOUT", 8)
FEISHU_MAX_ATTEMPTS = _load_int_env("FEISHU_MAX_ATTEMPTS", 3)

DAILY_RUN_TIME = os.getenv("DAILY_RUN_TIME", "01:00").strip() or "01:00"
WEEKLY_REPORT_ENABLED = _load_bool_env("WEEKLY_REPORT_ENABLED", True)
WEEKLY_REPORT_WEEKDAY = 0  # 周一
WEEKLY_REPORT_TIME = os.getenv("WEEKLY_REPORT_TIME", "09:00").strip() or "09:00"

MUMU_MANAGER_PATH = os.getenv(
    "MUMU_MANAGER_PATH",
    r"D:\MySoftware\MuMuPlayer\nx_main\MuMuManager.exe",
).strip()
MUMU_INSTANCE_INDEX = _load_int_env("MUMU_INSTANCE_INDEX", 0)
MUMU_INITIAL_READY_TIMEOUT = _load_int_env("MUMU_INITIAL_READY_TIMEOUT", 10)
MUMU_BOOT_TIMEOUT = _load_int_env("MUMU_BOOT_TIMEOUT", 180)
MUMU_SHUTDOWN_TIMEOUT = _load_int_env("MUMU_SHUTDOWN_TIMEOUT", 60)
MUMU_POLL_INTERVAL = _load_int_env("MUMU_POLL_INTERVAL", 5)
MUMU_COMMAND_TIMEOUT = _load_int_env("MUMU_COMMAND_TIMEOUT", 60)
MUMU_SHUTDOWN_POLICY = (
    os.getenv("MUMU_SHUTDOWN_POLICY", "always").strip().lower() or "always"
)
if MUMU_SHUTDOWN_POLICY not in {"always", "if_launched"}:
    raise RuntimeError(
        "环境变量 MUMU_SHUTDOWN_POLICY 必须是 always 或 if_launched"
    )

RUN_HISTORY_PATH = "logs/run_history.jsonl"
NOTIFICATION_STATE_PATH = "logs/notification_state.json"
