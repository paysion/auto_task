import logging
import time
import core.uia as uia
from config.accounts import ACCOUNTS, CURRENT_INDEX
import config.settings as settings
from utils.common import safe_run

logger = logging.getLogger(__name__)


def _goto_mine() -> bool:
    """切到底部「我的」tab"""
    if not uia.tap("底部「我的」tab", rid=settings.ID_BOTTOM_TAB_TEXT, text="我的"):
        return False
    time.sleep(1.5)
    return True


def _is_logged_in() -> bool:
    """判断当前是否已登录：我的页昵称控件未登录时显示 'Hi, 请登录'"""
    text = uia.text_of(settings.ID_NICKNAME)
    return bool(text) and "请登录" not in text


def _close_login_panel_if_open() -> None:
    """若登录面板还开着（比如上次登录中断），先关掉。

    面板有两个 tab：验证码登录（et_phonenum）和密码登录（et_name），两边都要探。
    """
    if uia.exists(rid=settings.ID_LOGIN_PHONE) or uia.exists(rid=settings.ID_LOGIN_NAME):
        logger.info("登录面板仍开着，先关闭")
        uia.tap("关闭登录面板", rid=settings.ID_LOGIN_CLOSE)
        time.sleep(2)


def logout():
    """退出当前账号：我的 tab → 点昵称进个人页 → 退出登录 → 确定"""
    logger.info("正在退出账号…")

    _close_login_panel_if_open()
    if not _goto_mine():
        return False

    if not _is_logged_in():
        logger.info("当前已是未登录状态，无需退出")
        return True

    # 点昵称进个人页（原实现的 (330,220) 坐标就落在这里）
    if not uia.tap("昵称（进个人页）", rid=settings.ID_NICKNAME):
        return False
    time.sleep(2)

    if not uia.tap("「退出登录」按钮", rid=settings.ID_BTN_LOGOUT):
        logger.error("未找到[退出登录]按钮，请检查是否在个人页")
        return False
    time.sleep(1)

    if not uia.tap("确定退出", rid=settings.ID_DIALOG_CONFIRM):
        logger.error("未找到退出确认弹窗的「确定」按钮")
        return False
    time.sleep(2)

    if _is_logged_in():
        logger.error("退出后我的页仍显示已登录")
        return False

    logger.success("退出成功！")
    return True


def login(username, password):
    """登录账号：我的 tab → 请登录入口 → 密码登录 → 填表 → 勾协议 → 登录"""
    logger.info("准备登录账号：%s", username)

    _close_login_panel_if_open()
    if not _goto_mine():
        return False

    if _is_logged_in():
        logger.info("当前已是登录状态（%s），无需重复登录", uia.text_of(settings.ID_NICKNAME))
        return True

    # 未登录时昵称控件变成「Hi, 请登录」入口
    if not uia.tap("「请登录」入口", rid=settings.ID_NICKNAME):
        return False
    time.sleep(2)

    # 登录面板默认是验证码登录，切到密码登录
    if not uia.tap("「密码登录」切换", rid=settings.ID_PWD_LOGIN_TOGGLE):
        logger.error("未找到[密码登录]按钮，请检查是否在登录页面")
        return False
    time.sleep(1)

    if not uia.set_text(settings.ID_LOGIN_NAME, username, "手机号输入框"):
        return False
    if not uia.set_text(settings.ID_LOGIN_PWD, password, "密码输入框"):
        return False

    # 用户协议不勾选时登录会被拦
    if not uia.is_checked(settings.ID_LOGIN_AGREE):
        uia.tap("用户协议勾选框", rid=settings.ID_LOGIN_AGREE)
        time.sleep(0.5)

    if not uia.tap("「登录」按钮", rid=settings.ID_LOGIN_BTN):
        return False
    time.sleep(3)

    # 验证登录结果：登录面板应关闭，我的页昵称不再是「请登录」
    uia.tap("底部「我的」tab", rid=settings.ID_BOTTOM_TAB_TEXT, text="我的")
    time.sleep(2)
    if not _is_logged_in():
        logger.error("账号 %s 登录失败（我的页仍显示未登录）", username)
        return False

    logger.success("账号 %s 登录成功！", username)
    return True


def ensure_logged_in(username, password):
    """确保账号处于登录状态：到我的页检查登录态，未登录则登录。

    替代原 run_tasks 里的「OCR 识别未登录弹窗」方案——直接读昵称控件
    （未登录时 text='Hi, 请登录'）更可靠。
    """
    logger.info("检查登录状态…")
    if _goto_mine() and _is_logged_in():
        logger.info("当前已登录（%s）", uia.text_of(settings.ID_NICKNAME))
        return True
    return login(username, password)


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
