import logging
import core.adb as adb
import core.template_match as template_match
import core.ocr as ocr
from config.accounts import ACCOUNTS, CURRENT_INDEX
import config.settings as settings

logger = logging.getLogger(__name__)


def logout():
    """退出当前账号"""
    logger.info("正在退出账号…")
    mine_btn_paths = [settings.MINE_BTN_PATH, settings.MINE_BTN_02_PATH, settings.MINE_BTN_03_PATH, settings.MINE_BTN_04_PATH]
    x, y, score, path = template_match.find_best_template(adb.screencap(), mine_btn_paths)
    if x is not None:
        logger.info("匹配度最高的[我的]按钮：%s，score=%.2f", path, score)
    else:
        logger.error("未找到我的按钮，请检查是否在首页")
        return False

    # 打开 “我的”
    mine_success = adb.wait_and_tap("打开我的", 800, 1525, x, y)
    if not mine_success:
        logger.error("打开[我的]失败")
        return False
    # 打开设置
    logger.info("点击顶部设置按钮, 330 220")
    adb.tap(330, 220)

    # 点击 “退出登录”
    logger.info("点击退出登录按钮, 450 1500")
    logout_btn_paths = [settings.LOGOUT_BTN_PATH]
    x1, y1, score1, path1 = template_match.find_best_template(adb.screencap(), logout_btn_paths)
    if x1 is not None:
        logger.info("匹配度最高的[退出登录]按钮：%s，score=%.2f", path1, score1)
    else:
        logger.error("未找到[退出登录]按钮，请检查是否在设置页面")
    logout_success = adb.wait_and_tap("退出登录", 450, 1500, x1, y1)
    if not logout_success:
        logger.error("退出登录失败")
        return False

    # 确认
    logger.info("点击确认按钮, 605 900")
    adb.tap(605, 900)

    logger.success("退出成功！")
    return True


def login(username, password):
    """登录账号"""
    logger.info("准备登录账号：%s", username)
    template_paths = [settings.MINE_BTN_PATH, settings.MINE_BTN_02_PATH, settings.MINE_BTN_03_PATH, settings.MINE_BTN_04_PATH]
    x, y, score, path = template_match.find_best_template(adb.screencap(), template_paths)
    if x is not None:
        logger.info("匹配度最高的[我的]按钮：%s，score=%.2f", path, score)
        target_x, target_y = x, y
    else:
        logger.error("未找到我的按钮，请检查是否在首页")
        return False

    # 打开 “我的”
    mine_success = adb.wait_and_tap("打开我的", 800, 1525, target_x, target_y)
    if not mine_success:
        logger.error("登录失败：打开[我的]失败")
        return False
    # 点击登录
    logger.info("点击登录按钮, 330 220")
    adb.tap(330, 220)
    # 切换账号密码登录
    template_paths_pwd = [settings.LOGIN_PWD_BTN_PATH]
    x, y, score, path = template_match.find_best_template(adb.screencap(), template_paths_pwd)
    if x is not None:
        logger.info("匹配度最高的[密码登录]按钮：%s，score=%.2f", path, score)
        target_x, target_y = x, y
    else:
        logger.error("未找到[密码登录]按钮，请检查是否在登录页面")
        return False
    logger.info("切换账号密码登录按钮, 100 490")
    pwd_success = adb.wait_and_tap("切换密码登录", 100, 490, target_x, target_y)
    if not pwd_success:
        logger.error("登录失败：切换密码登录失败")
        return False

    # 输入账号
    adb.tap(100, 360)
    adb.input_text(username)

    # 输入密码
    adb.tap(100, 520)
    adb.input_text(password)

    # 点击登录
    adb.tap(450, 650)
    # 点击同意并登录
    logger.info("点击同意并登录按钮, 605 900")
    adb.tap(605, 900)

    logger.success("账号 %s 登录成功！", username)
    return True

def switch_to_next_account():
    """从账号列表自动切换到下一个账号"""

    global CURRENT_INDEX

    next_index = (CURRENT_INDEX + 1) % len(ACCOUNTS)
    account = ACCOUNTS[next_index]

    logger.info("切换账号：%s → %s", CURRENT_INDEX, next_index)

    # 退出
    safe_run(logout, "退出")

    # 登录
    safe_run(lambda: login(account["username"], account["password"]), "登录")

    # 更新索引
    CURRENT_INDEX = next_index

    logger.info("当前账号已切换为：%s", account['username'])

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
