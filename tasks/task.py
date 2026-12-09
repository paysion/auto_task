import time
import re
import logging
import core.adb as adb
import core.ocr as ocr
import core.comment as comment
import core.uia as uia
import utils.image_utils as image_utils
import config.settings as settings
import random
import utils.account_switcher as account_switcher
from config.accounts import ACCOUNTS, CURRENT_INDEX
from utils.common import safe_run

logger = logging.getLogger(__name__)

# ------------------------------
# 公共导航
# ------------------------------
def _goto_bottom_tab(text: str) -> bool:
    """切到底部指定 tab。

    若找不到底部导航（比如上一轮残留的全屏播放器/弹层没有底栏），先按返回键退出，
    再不行就重启 App。
    """
    for attempt in range(3):
        if uia.tap(f"底部「{text}」tab", rid=settings.ID_BOTTOM_TAB_TEXT, text=text):
            time.sleep(1.5)
            return True
        # 残留页面可能叠加多层（输入法/输入层/详情页…），逐层按返回退出
        logger.info("找不到底部导航，按返回键后重试（第 %s 次）", attempt + 1)
        uia.press_back()
        time.sleep(2)
    logger.warning("仍找不到底部导航，重启 App")
    uia.device().app_start(settings.DJ_NEWS_PACKAGE)
    time.sleep(8)
    if not uia.tap(f"底部「{text}」tab", rid=settings.ID_BOTTOM_TAB_TEXT, text=text):
        return False
    time.sleep(1.5)
    return True


def _goto_sub_tab(text: str) -> bool:
    """切到当前页的子 tab（视频页=直播/热点/…，新闻页=推荐/24小时/…）"""
    if not uia.tap(f"「{text}」子 tab", rid=settings.ID_SUB_TAB, text=text):
        return False
    time.sleep(1.5)
    return True


# ------------------------------
# 听新闻
# ------------------------------
def _listen_status():
    """读取播放页的 '已听 X 分钟'，返回 (status, remain)。

    语义与原 OCR 版本一致：X >= 60 视为完成，否则剩余 (60 - X) 分钟。
    分钟数是原生 TextView（playtime），不再需要截图 + 百度 OCR。
    """
    text = uia.text_of(settings.ID_LISTEN_PLAYTIME)
    match = re.search(r"已听\s*(\d+)\s*分钟", text or "")
    if not match:
        return "unknown", None
    minutes = int(match.group(1))
    logger.info("已听 %s 分钟", minutes)
    if minutes >= 60:
        return "done", None
    return "ing", 60 - minutes


def _confirm_listen_done(retry_times=3):
    """多次确认听新闻是否完成"""
    for i in range(retry_times):
        logger.info("第 %s 次确认听新闻状态", i + 1)
        status, remain = _listen_status()

        if status == "done":
            logger.success("听新闻任务确认完成，返回主界面")
            uia.tap("关闭听新闻弹层", rid=settings.ID_LISTEN_CLOSE)
            return True

        if status == "unknown":
            logger.warning("未识别到听新闻分钟数，5 秒后重试")
            time.sleep(5)
            continue

        sleep_seconds = max(remain * 60 + 5, 10)
        logger.info("任务未完成，继续等待 %s 秒", sleep_seconds)
        time.sleep(sleep_seconds)

    logger.error("多次确认后仍未完成听新闻任务")
    return False


def task_listen_news():
    """听新闻任务：新闻页底部「听新闻」条 → 播放弹层，等待听满 60 分钟。

    定位全部走 resource-id / text，进度直接读 playtime 控件文本，
    替代原来的模板匹配 + 百度 OCR。
    """
    logger.info("开始执行【听新闻】任务")

    if not _goto_bottom_tab("新闻"):
        logger.error("无法进入新闻页面")
        return False

    # 点底部「听新闻」条打开播放弹层
    if not uia.exists(rid=settings.ID_LISTEN_BAR):
        logger.error("新闻页没有「听新闻」条，请检查账号状态")
        return False
    if not uia.tap("底部「听新闻」条", rid=settings.ID_LISTEN_BAR):
        return False
    time.sleep(2)
    if not uia.exists(rid=settings.ID_LISTEN_DIALOG):
        logger.error("未能进入听新闻播放页")
        return False

    # 首次检查任务状态
    status, remain = _listen_status()

    if status == "done":
        logger.success("听新闻任务已完成，返回主界面")
        uia.tap("关闭听新闻弹层", rid=settings.ID_LISTEN_CLOSE)
        return True

    if status == "unknown":
        logger.error("未识别到听新闻分钟数！")
        return False

    # 确保真的在播：stop_txt 显示「播放」说明当前是暂停态
    if uia.text_of(settings.ID_LISTEN_TOGGLE_TEXT) == "播放":
        logger.info("当前是暂停态，点击开始播放")
        uia.tap("播放按钮", rid=settings.ID_LISTEN_TOGGLE)

    # 等待任务播放完成
    task_seconds = max(remain * 60 + 5, 10)
    logger.info("听新闻任务进行中，等待 %s 秒", task_seconds)
    time.sleep(task_seconds)

    # 再次检查状态
    return _confirm_listen_done()

# ------------------------------
# 自动化任务：看直播
# ------------------------------
def _tap_live_card(max_attempts=3) -> bool:
    """找到可看的直播卡片点进去：优先「正在直播」，其次「直播回顾」，
    跳过未开播的「直播预告」；当前页没有就上滑再找。"""
    for attempt in range(1, max_attempts + 1):
        logger.info("第 %s 次查找直播卡片...", attempt)
        tags = uia.texts_of(settings.ID_LIVE_TAG)
        candidates = [t for t in tags if t and "预告" not in t]
        if candidates:
            prefer = "正在直播" if "正在直播" in candidates else candidates[0]
            btns = list(uia.device()(resourceId=settings.ID_LIVE_PLAY))
            idx = tags.index(prefer)
            if idx < len(btns):
                return uia.tap_element(btns[idx], prefer)
        if attempt < max_attempts:
            logger.info("当前页没有可看的直播，上滑继续找")
            uia.swipe_up()
    logger.error("连续尝试均失败，未找到任何直播卡片！")
    return False


def task_watch_living_video(watch_seconds=1860):
    """看直播任务：视频页「直播」子 tab → 点可看的直播卡片，观看 30 分钟。

    定位全部走 resource-id / text，替代原来的「视频 tab 模板匹配 +
    (310,85) 直播按钮 + 直播按钮模板匹配 + (857,98) 退出」。
    """
    logger.info("开始执行【看直播】任务")

    if not _goto_bottom_tab("视频"):
        logger.error("无法进入视频页面")
        return False
    if not _goto_sub_tab("直播"):
        logger.error("无法切到「直播」子 tab")
        return False

    if not _tap_live_card():
        return False
    time.sleep(3)
    if not uia.exists(rid=settings.ID_LIVE_PLAYER):
        logger.error("未能进入直播播放页")
        return False

    logger.info("正在观看：%s（%s 秒）", uia.text_of(settings.ID_LIVE_TITLE), watch_seconds)
    time.sleep(watch_seconds)

    uia.tap("退出直播", rid=settings.ID_LISTEN_CLOSE)
    logger.success("看直播任务结束")
    return True

# ------------------------------
# 看视频
# ------------------------------
def _goto_hot_videos() -> bool:
    """切到底部「视频」tab，再切到「热点」子 tab"""
    if not _goto_bottom_tab("视频"):
        return False
    return _goto_sub_tab("热点")


def _pick_card(last_title):
    """挑一张可播的卡片：取基本完整显示、且不是刚播过的那个。

    列表滚动后被回收的节点会残留在顶部（高度明显偏小），其子控件文本还可能
    是上一个条目的，必须按高度剔除，否则会读到时长串位的脏数据。
    """
    cards = uia.list_items(
        settings.ID_VIDEO_CARD,
        {"title": settings.ID_VIDEO_TITLE},
        timeout=5,
    )
    cards = [c for c in cards if c["title"]]
    if not cards:
        return None
    tallest = max(c["height"] for c in cards)
    usable = [c for c in cards if c["height"] >= tallest * 0.6]
    return next((c for c in usable if c["title"] != last_title), usable[0] if usable else None)


def _ensure_playing(timeout=10) -> None:
    """点开卡片后确认内嵌视频真的在播。

    卡片上的点击是「播放/暂停」开关：若点击时已有别的视频在播，这一下可能变成暂停，
    进度 desc 就会冻住。这里发现进度不推进就补点一次播放器。
    """
    first = uia.attr_of(settings.ID_PLAYER_PROGRESS, "contentDescription")
    deadline = time.time() + timeout
    while time.time() < deadline:
        time.sleep(2)
        pos = uia.attr_of(settings.ID_PLAYER_PROGRESS, "contentDescription")
        if pos and pos != first:
            return
    logger.info("进度未推进（停在 %s），补点一次播放器", first)
    uia.tap("内嵌播放器", rid=settings.ID_PLAYER_VIEW)
    time.sleep(3)


def _enter_fullscreen() -> str:
    """从热点列表进入全屏播放器，返回当前视频标题。

    实测路径：点卡片 → 内嵌播放，再点一次内嵌播放器 → 进全屏（vvp_video 出现）。
    """
    card = _pick_card(None)
    if card is None:
        logger.error("热点列表里没找到可播的视频卡片")
        return ""
    if not uia.tap_element(card["element"], card["title"]):
        return ""
    time.sleep(2)
    _ensure_playing()   # 确认内嵌在播，否则下一步点播放器只是恢复播放、进不了全屏
    if not uia.tap("内嵌播放器（进全屏）", rid=settings.ID_PLAYER_VIEW):
        return ""
    time.sleep(2)
    if not uia.exists(rid=settings.ID_FULLSCREEN_PLAYER):
        logger.error("未能进入全屏播放器")
        return ""
    return uia.text_of(settings.ID_VIDEO_TITLE)


def _share_current_video() -> None:
    """在全屏播放器里分享当前视频：分享 → 复制链接 → 打开链接。

    与原实现行为一致。链接无效时不打开，只关闭分享面板。
    """
    if not uia.tap("分享按钮", rid=settings.ID_SHARE):
        return
    time.sleep(1)
    if not uia.tap("复制链接", rid=settings.ID_SHARE_ITEM, text="复制链接"):
        uia.tap("取消分享面板", rid=settings.ID_SHARE_CANCEL)
        return
    time.sleep(1)

    url = adb.get_clipboard()
    logger.info("分享链接 %s", url)
    if not url.startswith("https://dj.jxnews.com.cn/"):
        logger.warning("分享链接无效，跳过打开")
        uia.tap("取消分享面板", rid=settings.ID_SHARE_CANCEL)
        return

    adb.open_url(url)
    uia.press_back()
    time.sleep(2)
    # 从浏览器回来后确认还在 App 里
    if uia.current_package() != settings.DJ_NEWS_PACKAGE:
        logger.warning("打开链接后未回到 App，重新拉起")
        uia.device().app_start(settings.DJ_NEWS_PACKAGE)
        time.sleep(5)


def task_watch_video(count=12):
    """看视频任务：进入「视频 → 热点」→ 全屏播放器，逐个观看并分享。

    定位全部走 resource-id / text（控件清单见 dump_ui/UI_LOCATABILITY.md），
    不再依赖模板匹配和硬编码坐标。全屏页是竖向 ViewPager，上滑即切到下一个视频；
    每个视频固定观看 30~40 秒并分享，与原实现一致。
    """
    logger.info("开始执行【看视频】任务")
    if not _goto_hot_videos():
        logger.error("无法进入视频页「热点」，请检查 App 当前状态")
        return False

    title = _enter_fullscreen()
    if not title:
        logger.error("无法进入全屏播放器")
        return False

    finished = 0
    for i in range(1, count + 1):
        if not uia.exists(rid=settings.ID_FULLSCREEN_PLAYER):
            logger.warning("不在全屏播放器，尝试重新进入")
            title = _enter_fullscreen()
            if not title:
                logger.error("重新进入全屏播放器失败，任务中断")
                break

        logger.info("正在观看第 %s/%s 个视频：%s", i, count, title)

        # 分享视频
        _share_current_video()
        time.sleep(random.uniform(30, 40))
        finished += 1

        uia.swipe_up()
        time.sleep(2)
        title = uia.text_of(settings.ID_VIDEO_TITLE)

    uia.tap("退出全屏", rid=settings.ID_FULLSCREEN_BACK)
    logger.success("看视频任务结束，共观看 %s/%s 个视频", finished, count)
    return finished > 0

# ------------------------------
# 自动化任务：看新闻
# ------------------------------
def _pick_news_item(watched) -> str:
    """从新闻列表挑一条没看过的新闻，点进详情并返回标题。失败返回空串。

    不同子 tab 的条目 id 不同：「推荐」用 tv_title，「24小时」用 title
    （日期列「18日」也是 title，需滤掉）。列表需要滚动加载：可见条目都
    看过就上滑再找。
    """
    for _ in range(3):
        for rid in (settings.ID_VIDEO_TITLE, settings.ID_NEWS_ITEM_TITLE):
            titles = [t for t in uia.texts_of(rid)
                      if t and not re.match(r"^\d+日$", t)]
            fresh = next((t for t in titles if t not in watched), None)
            if fresh is not None:
                if uia.tap(f"新闻「{fresh[:20]}…」", rid=rid, text=fresh):
                    return fresh
        logger.info("当前可见新闻都已看过，上滑加载更多")
        uia.swipe_up()
    return ""


def _comment_current_news(text: str) -> bool:
    """在当前新闻详情页发表评论：发表评论 → 输入 → 发送。

    中文输入走无障碍 set_text（输入法通道在本环境不可用）。
    """
    if not uia.tap("「发表评论」按钮", rid=settings.ID_COMMENT_BOX):
        return False
    time.sleep(2)
    if not uia.set_text(settings.ID_COMMENT_INPUT, text, "评论输入框"):
        return False
    if not uia.tap("「发送」按钮", rid=settings.ID_COMMENT_SEND):
        return False
    time.sleep(1)
    return True


def task_watch_news(count=7, sub_tab="24小时"):
    """看新闻任务：新闻页子 tab → 逐条点开新闻 → 生成并发表评论。

    定位全部走 resource-id / text，替代原来的「新闻 tab 模板匹配 +
    (380,175) 子 tab + y=509+i*99 固定坐标 + (100,1560)/(820,1490) 评论坐标」。
    说明：原 (380,175) 实际落在「赣超」区域，注释写的「热榜」对不上 UI，
    这里默认选「24小时」子 tab，可用 sub_tab 参数调整。
    """
    logger.info("开始执行【看新闻】任务")

    if not _goto_bottom_tab("新闻"):
        logger.error("无法进入新闻页面")
        return False
    if not _goto_sub_tab(sub_tab):
        logger.error("无法切到「%s」子 tab", sub_tab)
        return False

    watched = []
    for i in range(1, count + 1):
        title = _pick_news_item(watched)
        if not title:
            logger.error("第 %s/%s 个：找不到可看的新闻，任务中断", i, count)
            break
        watched.append(title)
        logger.info("正在观看第 %s/%s 个新闻：%s", i, count, title)

        time.sleep(2)
        if not uia.exists(rid=settings.ID_COMMENT_BOX):
            logger.error("未进入新闻详情页，跳过")
            uia.press_back()
            continue

        # 生成评论（正文在 WebView 里，u2 读不到，仍走 OCR + DeepSeek）
        image = adb.screencap()
        image_bytes = image_utils.encode_png(image)
        res_ocr = ocr.ocr_image(image_bytes)
        res_comment = comment.gen_comment(res_ocr)
        if res_comment == "unknown":
            logger.error("调用deepseek评论生成失败")
            uia.tap("详情页返回", rid=settings.ID_NEWS_BACK)
            continue

        # 滑动观看新闻正文
        for _ in range(4):
            adb.human_swipe()

        if not _comment_current_news(res_comment):
            logger.warning("第 %s/%s 个新闻评论失败，跳过", i, count)

        # 回到新闻列表
        uia.tap("详情页返回", rid=settings.ID_NEWS_BACK)
        time.sleep(2)

    logger.success("看新闻任务结束，共观看 %s/%s 个新闻", len(watched), count)
    return len(watched) > 0


# ------------------------------
# 主流程
# ------------------------------
def run_tasks():
    global CURRENT_INDEX
    account = ACCOUNTS[CURRENT_INDEX]

    logger.info("开始执行每日积分任务，当前账号为 %s", account['username'])

    logger.info("正在检查是否登录")
    # 直接到我的页读昵称控件判断登录态（未登录时显示“Hi, 请登录”），未登录则登录
    if not account_switcher.ensure_logged_in(account['username'], account['password']):
        logger.error("登录失败，本次任务中止")
        return

    # 看视频
    safe_run(task_watch_video, "看视频")
    time.sleep(10)

    # 看新闻
    # safe_run(task_watch_news, "看新闻")
    # time.sleep(10)

    # 听新闻
    safe_run(task_listen_news, "听新闻")
    time.sleep(10)

    # 看直播
    # safe_run(task_watch_living_video, "看直播")
    # time.sleep(10)

    logger.info("积分任务执行结束")
