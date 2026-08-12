import time
import logging
import core.adb as adb
import core.ocr as ocr
import core.comment as comment
import core.template_match as template_match
import utils.image_utils as image_utils
import config.settings as settings
import random
import utils.account_switcher as account_switcher
from config.accounts import ACCOUNTS, CURRENT_INDEX

logger = logging.getLogger(__name__)

# ------------------------------
# 听新闻
# ------------------------------
def task_listen_news(task_seconds=3660):
    """
    听新闻任务主流程
    """
    logger.info("开始执行【听新闻】任务，检查是否在新闻页面")

    # 1️⃣ 查找新闻按钮
    news_btn_paths = [
        settings.NEWS_BTN_PATH,
        settings.NEWS_BTN_02_PATH,
        settings.NEWS_BTN_03_PATH,
    ]

    x, y, _, _ = template_match.find_best_template_robust(adb.screencap(), news_btn_paths)

    if x is None:
        logger.error("未找到[新闻]按钮，请检查是否在首页")
        return False

    # 2️⃣ 进入新闻页面
    if not adb.wait_and_tap("听新闻", 90, 1550, x, y):
        logger.error("不在新闻页面，请检查是否在看新闻页面")
        return False

    # 3️⃣ 点击「听新闻」
    logger.info("点击听新闻按钮 (70, 1440)")
    adb.tap(70, 1440)

    # 4️⃣ 点击播放
    logger.info("点击播放按钮 (450, 700)")
    adb.tap(450, 700)

    # 5️⃣ 首次检查任务状态
    status, remain = ocr.ocr_minutes()

    if status == "done":
        logger.success("听新闻任务已完成，返回主界面")
        adb.back()
        return True

    if status == "unknown":
        logger.error("未识别到听新闻分钟数！")
        return False

    if status == "ing":
        logger.info("听新闻任务进行中")
        # 以 OCR 剩余时间为准
        task_seconds = max(remain * 60 + 5, 10)

    # 6️⃣ 等待任务播放完成
    logger.info("等待 %s 秒", task_seconds)
    time.sleep(task_seconds)

    # 7️⃣ 再次检查状态
    return _confirm_listen_done()

def _confirm_listen_done(retry_times=3):
    """
    多次确认听新闻是否完成
    """
    for i in range(retry_times):
        logger.info("第 %s 次确认听新闻状态", i + 1)
        status, remain = ocr.ocr_minutes()

        if status == "done":
            logger.success("听新闻任务确认完成，返回主界面")
            adb.back()
            return True

        if status == "unknown":
            logger.warning("OCR 识别失败，5 秒后重试")
            time.sleep(5)
            continue

        # ing 状态
        sleep_seconds = max(remain * 60 + 5, 10)
        logger.info("任务未完成，继续等待 %s 秒", sleep_seconds)
        time.sleep(sleep_seconds)

    logger.error("多次确认后仍未完成听新闻任务")
    return False

# ------------------------------
# 自动化任务：看直播
# ------------------------------
def task_watch_living_video():
    logger.info("开始执行看直播任务，检查是否在视频页面")
    x, y, _ = template_match.find_template_robust(adb.screencap(), settings.VIDEO_BTN_PATH)
    if x is None or y is None:
        logger.error("未找到视频按钮，请检查是否在首页")
        return False
    success = adb.wait_and_tap("看视频", 450, 1550, x, y)
    if not success:
        logger.error("不在视频页面，请检查是否在看视频页面")
        return False

    logger.info("点击 310 85 直播按钮")
    adb.tap(310, 85)
    # 模板匹配正在直播或者直播回顾的按钮
    success = find_and_tap_live_button()
    if success:
        # 观看30分钟
        time.sleep(1860)
        logger.info("点击 857 98 退出直播")
        adb.tap(857, 98)
        logger.success("看直播任务结束")
        return True
    else:
        logger.error("看直播任务失败")
        return False


def find_and_tap_live_button(max_attempts=3):
    """
    尝试在屏幕上匹配 live 按钮（包括正在直播和直播回顾），找到则点击。
    匹配失败会下滑重试，最多重试 max_attempts 次。
    """
    for attempt in range(1, max_attempts + 1):
        logger.info("第 %s 次尝试匹配按钮...", attempt)

        # 截图一次以提高效率
        screen = adb.screencap()

        # 匹配两个模板（鲁棒策略：灰度→边缘降级）
        x1, y1, _ = template_match.find_template_robust(screen, settings.LIVING_VIDEO_BTN_PATH)
        x2, y2, _ = template_match.find_template_robust(screen, settings.LIVE_VIDEO_BTN_PATH)

        # 模板1匹配成功
        if x1 is not None and y1 is not None:
            logger.info("匹配到 LIVING_VIDEO_BTN，位置: (%s, %s)", x1, y1)
            adb.tap(x1, y1)
            return True

        # 模板2匹配成功
        if x2 is not None and y2 is not None:
            logger.info("匹配到 LIVE_VIDEO_BTN，位置: (%s, %s)", x2, y2)
            adb.tap(x2, y2)
            return True

        # 两个模板都没匹配成功 → 下滑继续找
        if attempt < max_attempts:
            logger.warning("未找到按钮，下滑重新尝试...")
            adb.swipe(450, 1225, 450, 500, 300)
        else:
            logger.error("连续尝试均失败，未找到任何直播按钮！")
            return False

# ------------------------------
# 看视频
# ------------------------------
def task_watch_video():
    logger.info("开始看视频，检查是否在视频页面")
    x, y, _ = template_match.find_template_robust(adb.screencap(), settings.VIDEO_BTN_PATH)
    if x is None or y is None:
        logger.error("未找到视频按钮，请检查是否在首页")
        return False
    success = adb.wait_and_tap("看视频", 450, 1550, x, y)
    if not success:
        logger.error("不在视频页面，请检查是否在看视频页面")
        return False
    logger.info("点击 400 85 切换热点视频")
    adb.tap(400, 85)
    # 播放视频
    adb.tap(450, 450)
    time.sleep(random.uniform(2, 3))
    adb.tap(450, 450)

    # todo 怎么确定每个视频的时间长短，目前是固定每过60秒滑一个
    for i in range(12):
        logger.info("正在滑动第 %s/12 个视频", i + 1)
        adb.swipe(450, 800, 450, 500, 300)

        logger.info("点击 840 1350 分享按钮")
        adb.tap(850, 1450)
        logger.info("点击 100 1380 复制链接")
        adb.tap(100, 1380)

        url = adb.get_clipboard()
        logger.info("打开分享链接 %s", url)
        if not url.startswith("https://dj.jxnews.com.cn/"):
            logger.error("分享链接无效")
            adb.back()
            continue
        adb.open_url(url)
        adb.back()

        time.sleep(random.uniform(30, 40))

    logger.success("看视频任务结束……")
    return True

# ------------------------------
# 自动化任务：看新闻
# ------------------------------
def task_watch_news():
    logger.info("开始看新闻，检查是否在新闻页面")
    news_btn_paths = [settings.NEWS_BTN_02_PATH, settings.NEWS_BTN_PATH]
    x, y, score, path = template_match.find_best_template_robust(adb.screencap(), news_btn_paths)
    if x is not None:
        logger.info("匹配度最高的新闻按钮：%s，score=%.2f", path, score)
    else:
        logger.error("未找到新闻按钮，请检查是否在新闻页面")
        return False

    success = adb.wait_and_tap("看新闻", 90, 1550, x, y)
    if not success:
        logger.error("不在新闻页面，请检查是否在看新闻页面")
        return False

    logger.info("点击 380 175 看热榜")
    adb.tap(380, 175)

    for i in range(7):
        # 7个新闻，每次y轴加99像素看下一个
        logger.info("新闻坐标 (%s, %s)", 450, 410 + i * 99)
        adb.tap(450, 410 + i * 99 + 99)
        logger.info("正在观看第 %s/7 个新闻", i + 1)

        # 生成评论
        image = adb.screencap()
        image_bytes = image_utils.encode_png(image)
        res_ocr = ocr.ocr_image(image_bytes)
        res_comment = comment.gen_comment(res_ocr)
        if res_comment == "unknown":
            logger.error("调用deepseek评论生成失败")
            return False
        time.sleep(5)

        # 滑动观看新闻
        for _ in range(4):
            adb.human_swipe()
        logger.info("点击 100 1560添加评论")
        adb.tap(100, 1560)
        adb.input_text(res_comment)
        logger.info("点击 820 1490发送")
        adb.tap(820, 1490)

        adb.back()

    logger.success("看新闻任务结束……")
    return True


def safe_run(task_fn, name, retries=3):
    for i in range(retries):
        try:
            logger.info("执行 %s（第 %s 次）", name, i + 1)
            success = task_fn()
            if success:
                logger.success("%s 执行成功", name)
                return True
            logger.error("%s 执行失败，重启 App 后重试", name)
            adb.close_app(settings.DJ_NEWS_PACKAGE)
            adb.open_app(f"{settings.DJ_NEWS_PACKAGE}/{settings.DJ_NEWS_ACTIVITY}")
        except Exception as e:
            logger.error("执行 %s 异常：%s", name, e)
            adb.close_app(settings.DJ_NEWS_PACKAGE)
            adb.open_app(f"{settings.DJ_NEWS_PACKAGE}/{settings.DJ_NEWS_ACTIVITY}")
    logger.error("执行 %s 最终失败，跳过", name)
    return False


# ------------------------------
# 主流程
# ------------------------------
def run_tasks():
    global CURRENT_INDEX
    account = ACCOUNTS[CURRENT_INDEX]

    logger.info("开始执行每日积分任务，当前账号为 %s", account['username'])

    logger.info("正在检查是否登录")
    # 用百度ocr识别文字“登录后才可获得任务积分奖励”
    ocr_result = ocr.ocr_unlogin_popup()
    if ocr_result:
        # 关闭弹窗
        adb.tap(450, 1000)
        # 登录当前账号
        account_switcher.login(account['username'], account['password'])

    # 看视频
    safe_run(task_watch_video, "看视频")
    time.sleep(10)

    # 看新闻
    safe_run(task_watch_news, "看新闻")
    time.sleep(10)

    # 听新闻
    safe_run(task_listen_news, "听新闻")
    time.sleep(10)

    # 看直播
    safe_run(task_watch_living_video, "看直播")
    time.sleep(10)

    logger.info("积分任务执行结束")
