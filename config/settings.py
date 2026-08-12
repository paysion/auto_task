import os
import json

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


OCR_ACCOUNTS = _load_json_env("OCR_ACCOUNTS", [])


DEVICE = "127.0.0.1:5555"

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

# DJ 新闻包名和启动Activity
DJ_NEWS_PACKAGE = "com.jxnews.jxttn"
DJ_NEWS_ACTIVITY = "com.zjonline.xsb_main.MainAliasActivity.MainAliasActivityDefault"
