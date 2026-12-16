import requests
import base64
import time
import logging
import utils.text_utils as text_utils
from config.settings import OCR_ACCOUNTS
import utils.image_utils as image_utils
import core.adb as adb

logger = logging.getLogger(__name__)

# 每个账号独立缓存 token：(api_key, secret_key) -> (token, expire)
_token_cache = {}
# 当前使用的账号索引，0 为默认
_current_account = 0

def _get_token(account_index: int) -> "str | None":
    """获取账号 access_token，失败返回 None"""
    global _token_cache

    account = OCR_ACCOUNTS[account_index]
    cache_key = (account["api_key"], account["secret_key"])

    token, expire = _token_cache.get(cache_key, (None, 0))
    if token and time.time() < expire:
        return token

    url = "https://aip.baidubce.com/oauth/2.0/token"
    params = {
        "grant_type": "client_credentials",
        "client_id": account["api_key"],
        "client_secret": account["secret_key"],
    }

    try:
        res = requests.get(url, params=params, timeout=10).json()
        token = res["access_token"]
        _token_cache[cache_key] = (token, time.time() + res["expires_in"] - 60)
        return token
    except Exception as e:
        logger.error("获取 OCR token 失败 (账号 %s): %s", account_index, e)
        return None

def _is_quota_exhausted(res) -> bool:
    """每天请求限额用完"""
    return res.get("error_code") == 17

def _is_success(res) -> bool:
    """判断百度 OCR 响应是否包含有效识别结果。"""
    return "words_result" in res

def ocr_image(image_bytes: bytes) -> str:
    """按账号顺序轮换调用百度 OCR，返回清洗后的识别文本。"""
    global _current_account

    img_b64 = base64.b64encode(image_bytes)
    headers = {"content-type": "application/x-www-form-urlencoded"}
    data = {"image": img_b64}

    for offset in range(len(OCR_ACCOUNTS)):
        idx = (_current_account + offset) % len(OCR_ACCOUNTS)
        token = _get_token(idx)
        if token is None:
            logger.warning("账号 %s 获取 token 失败，切换下一个", idx)
            continue
        url = f"https://aip.baidubce.com/rest/2.0/ocr/v1/general_basic?access_token={token}"

        try:
            res = requests.post(url, data=data, headers=headers, timeout=15).json()
        except Exception as e:
            logger.warning("账号 %s OCR 请求异常: %s，切换下一个", idx, e)
            continue

        if _is_success(res):
            _current_account = idx
            return text_utils.clean_ocr_text(res)

        if _is_quota_exhausted(res):
            logger.warning("账号 %s 今日额度用完，切换下一个", idx)
            continue
        else:
            # 非额度错误（如识别失败），也尝试下一个账号
            logger.warning("账号 %s 识别失败: %s，切换下一个", idx, res.get('error_msg', '未知错误'))
            continue

    logger.error("所有OCR账号均不可用")
    return ""

# 识别听新闻的分钟数
def ocr_minutes():
    """识别听新闻进度，返回状态、剩余分钟和已听分钟。"""
    image = adb.screencap()
    image_bytes = image_utils.encode_png(image)
    res_ocr = ocr_image(image_bytes)
    res = text_utils.match_listened_minutes(res_ocr)
    if res == -1:
        logger.warning("未识别到听新闻分钟数！")
        return "unknown", None
    logger.info("已听 %s 分钟", res)
    # 将res转为数字，如果res >= 60,则打印听新闻完成，否则打印任务未完成
    if res >= 60:
        logger.success("听新闻任务完成！")
        return "done", None
    else:
        # 计算剩余时间
        remain = 60 - res
        logger.info("听新闻任务正在进行中……")
        return "ing", remain

# 裁剪右下角区域，匹配”分享”字样来判断是否在视频界面
def ocr_watching_video():
    """通过右下角区域是否出现“分享”判断当前是否位于视频页。"""
    image = adb.screencap()
    cropped = image_utils.crop(image, 800, 1200, 900, 1550)
    image_bytes = image_utils.encode_png(cropped)
    res_ocr = ocr_image(image_bytes)
    logger.info("识别结果: %s", res_ocr)
    return "分享" in res_ocr

# 识别弹出的未登录弹窗
def ocr_unlogin_popup():
    """识别当前页面是否出现未登录积分提示弹窗。"""
    image = adb.screencap()
    image_bytes = image_utils.encode_png(image)
    res_ocr = ocr_image(image_bytes)
    logger.info("识别结果：%s", res_ocr)
    # 匹配是否有“登录后才可获得任务积分奖励”
    if "登录后才可获得积分任务奖励" in res_ocr:
        return True
    else:
        return False


if __name__ == "__main__":
    # ocr_minutes()
    ocr_watching_video()
