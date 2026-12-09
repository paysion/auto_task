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


# ------------------------------
# 大江新闻控件 resource-id（uiautomator2 定位用，完整清单见 dump_ui/UI_LOCATABILITY.md）
# 这些 id 比坐标和模板图稳定得多，涉及 UI 的改动优先用它们定位
# ------------------------------
_ID = DJ_NEWS_PACKAGE + ":id/"

ID_BOTTOM_TAB_TEXT = _ID + "rtv_TabText"        # 底部导航文字：新闻/大江号/视频/活动/我的
ID_SUB_TAB = _ID + "tv_tab"                     # 页内子 tab：视频页=直播/热点/拍客/精选，新闻页=推荐/24小时/时政…
ID_VIDEO_CARD = _ID + "ll_videoLayout"          # 视频卡片（可点击，点击即内嵌播放）
ID_VIDEO_TITLE = _ID + "tv_title"               # 视频/新闻标题（新闻列表条目也用这个 id，按页面上下文区分）
ID_PLAYER_VIEW = _ID + "pv_playerView"          # 内嵌播放器容器（再点一次它 = 进全屏）
ID_PLAYER_PROGRESS = _ID + "exo_bottom_progress"  # 内嵌播放进度，当前播放位置挂在 content-desc（如 00:53）
# 坑：卡片内的 rtv_video_time 是被 RecyclerView 回收复用的，滚动后不刷新，
# 会读到上一个视频的时长，因此看视频任务不采信它（详见 dump_ui/UI_LOCATABILITY.md）
ID_VIDEO_DURATION = _ID + "rtv_video_time"

# 全屏竖屏播放器（fl_VerticalContent → vvp_video 竖向 ViewPager）
ID_FULLSCREEN_PLAYER = _ID + "vvp_video"        # 全屏播放器容器（判断是否已在全屏）
ID_FULLSCREEN_BACK = _ID + "img_back"           # 全屏页左上角返回
ID_SHARE = _ID + "civ_share"                    # 全屏页右侧「分享」按钮
ID_SHARE_ITEM = _ID + "rtv_itemLayout_title"    # 分享面板条目文字：复制链接/举报
ID_SHARE_CANCEL = _ID + "tv_cancel"             # 分享面板「取消」

# 听新闻播放页（新闻页底部条点开后是 dialog_root 弹层）
ID_LISTEN_DIALOG = _ID + "dialog_root"          # 弹层根（判断是否已打开）
ID_LISTEN_PLAYTIME = _ID + "playtime"           # '已听 X 分钟'（原生 TextView，不再需要 OCR）
ID_LISTEN_TOGGLE = _ID + "stop"                 # 播放/暂停大按钮，状态见 stop_txt
ID_LISTEN_TOGGLE_TEXT = _ID + "stop_txt"        # '播放'=暂停态 / '暂停'=播放中
ID_LISTEN_CLOSE = _ID + "close"                 # 弹层左上角关闭（注意：直播页关闭键也是这个 id）
ID_LISTEN_BAR = _ID + "bg"                      # 新闻页底部「听新闻」整条（clickable）

# 直播（视频页「直播」子 tab）
ID_LIVE_TAG = _ID + "newstagtext"               # 卡片角标：直播预告/正在直播/直播回顾
ID_LIVE_PLAY = _ID + "civ_playButton"           # 卡片上的播放按钮（与角标同序）
ID_LIVE_PLAYER = _ID + "videoPlayer"            # 直播播放器容器（判断是否已进入）
ID_LIVE_TITLE = _ID + "liveTitle"               # 直播标题
# 直播页关闭键 id 同 ID_LISTEN_CLOSE（'close'）

# 新闻列表 / 详情页
ID_NEWS_ITEM_TITLE = _ID + "title"              # 「24小时」子 tab 的条目标题（日期列「18日」也用此 id，需过滤）
ID_NEWS_BACK = _ID + "imb_left_one"             # 详情页左上角返回
ID_COMMENT_BOX = _ID + "rtv_bottom_comment"     # 详情页底栏「发表评论」
ID_COMMENT_INPUT = _ID + "et_content"           # 评论输入框（EditText）
ID_COMMENT_SEND = _ID + "rtv_submit"            # 评论「发送」

# 我的页 / 个人页 / 登录
ID_NICKNAME = _ID + "rtv_nickName"              # 昵称；未登录时 text='Hi, 请登录'（clickable，点它进登录页）
ID_BTN_LOGOUT = _ID + "btn_logout"              # 个人页「退出登录」按钮（点头像/昵称进入）
ID_DIALOG_CONFIRM = _ID + "tv_right"            # 通用确认弹窗「确定」（取消是 tv_left）
ID_LOGIN_CLOSE = _ID + "imgClose"               # 登录面板左上角关闭
ID_PWD_LOGIN_TOGGLE = _ID + "tv_password_login" # 登录页「密码登录」切换（默认是验证码登录）
ID_LOGIN_PHONE = _ID + "et_phonenum"            # 手机号输入框（验证码登录页，用于探测面板是否打开）
ID_LOGIN_NAME = _ID + "et_name"                 # 手机号输入框（密码登录页）
ID_LOGIN_PWD = _ID + "et_pwd"                   # 密码输入框
ID_LOGIN_BTN = _ID + "btn_login"                # 「登录」按钮
ID_LOGIN_AGREE = _ID + "cb_agree"               # 用户协议勾选框（不勾登录会被拦）
