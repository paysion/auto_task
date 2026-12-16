import logging
import time
from dataclasses import dataclass

import core.uia as uia
from config.accounts import ACCOUNTS, CURRENT_INDEX
import config.settings as settings
from utils.common import NonRetryableError, safe_run_result
from utils.run_result import mask_account

logger = logging.getLogger(__name__)

_CREDENTIAL_ERROR_MARKERS = (
    "账号或密码错误",
    "手机号或密码错误",
    "用户名或密码错误",
    "账号不存在",
    "用户不存在",
    "密码错误",
)
_LOGIN_LIMIT_MARKERS = (
    "账号已被锁定",
    "账号被锁定",
    "账号已冻结",
    "操作频繁",
    "尝试次数过多",
    "请稍后再试",
)


class LoginCredentialError(NonRetryableError):
    """账号凭据无效，重复尝试只会增加风控风险。"""


@dataclass(frozen=True)
class AccountSwitchResult:
    """账号切换结果，可通过布尔判断是否切换成功。"""

    success: bool
    error: str = ""

    def __bool__(self) -> bool:
        """成功时返回 True，便于兼容原有布尔调用。"""
        return self.success


def _non_retryable_login_error(toast: str) -> str:
    """识别凭据错误和登录限流提示，返回不可重试原因。"""
    message = str(toast or "").strip()
    if not message:
        return ""
    if any(marker in message for marker in _CREDENTIAL_ERROR_MARKERS):
        return (
            "手机号或密码错误，请检查 config/.env 中的 username 和 "
            f"password；App 提示：{message}"
        )
    if any(marker in message for marker in _LOGIN_LIMIT_MARKERS):
        return f"登录被限制，请稍后手动处理；App 提示：{message}"
    return ""


def _goto_mine() -> bool:
    """切到底部「我的」tab"""
    uia.dismiss_unlogin_prompt()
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
    masked_username = mask_account(username)
    logger.info("准备登录账号：%s", masked_username)

    _close_login_panel_if_open()
    if not _goto_mine():
        return False

    if _is_logged_in():
        logger.error("当前已有账号登录，请先退出后再登录目标账号")
        return False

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

    uia.clear_toast()
    if not uia.tap("「登录」按钮", rid=settings.ID_LOGIN_BTN):
        return False

    toast = uia.toast_text(wait_timeout=3)
    login_error = _non_retryable_login_error(toast)
    if login_error:
        logger.error("账号 %s 登录失败：%s", masked_username, login_error)
        raise LoginCredentialError(login_error)
    if toast:
        logger.warning("登录后收到 App 提示：%s", toast)

    # 验证登录结果：登录面板应关闭，我的页昵称不再是「请登录」
    uia.tap("底部「我的」tab", rid=settings.ID_BOTTOM_TAB_TEXT, text="我的")
    time.sleep(2)
    if not _is_logged_in():
        logger.error("账号 %s 登录失败（我的页仍显示未登录）", masked_username)
        return False

    logger.success("账号 %s 登录成功！", masked_username)
    return True


def ensure_logged_in(username, password):
    """确保账号处于登录状态。

    当前 App 无法可靠读取登录手机号，因此已有登录态时不能确认它属于
    目标账号。调用方应先使用 switch_to_account 显式退出再登录。
    """
    logger.info("检查登录状态…")
    if _goto_mine() and _is_logged_in():
        logger.warning("当前已有账号登录，无法确认目标账号；请先退出")
        return False
    return login(username, password)


def switch_to_account(account) -> AccountSwitchResult:
    """退出当前账号并登录指定账号。

    当前 App 无法可靠读取登录手机号，因此必须先退出，
    避免把任务统计到设备上残留的另一个账号名下。
    """
    masked_username = mask_account(account.get("username", ""))
    logger.info("切换并登录账号：%s", masked_username)

    logout_result = safe_run_result(logout, "退出")
    if not logout_result.is_success:
        error = f"退出账号失败：{logout_result.error or '请检查当前页面'}"
        logger.error(error)
        return AccountSwitchResult(False, error)

    login_fn = lambda: login(account["username"], account["password"])
    login_result = safe_run_result(login_fn, "登录")
    if not login_result.is_success:
        error = login_result.error or "登录失败，请检查账号配置或设备状态"
        logger.error("登录目标账号失败：%s；%s", masked_username, error)
        return AccountSwitchResult(False, error)

    logger.success("目标账号登录成功：%s", masked_username)
    return AccountSwitchResult(True)


def switch_to_next_account() -> bool:
    """兼容旧调用：从账号列表切换到下一个账号。"""
    global CURRENT_INDEX

    next_index = (CURRENT_INDEX + 1) % len(ACCOUNTS)
    account = ACCOUNTS[next_index]

    logger.info("切换账号索引：%s → %s", CURRENT_INDEX, next_index)
    if not switch_to_account(account):
        return False

    CURRENT_INDEX = next_index
    return True
