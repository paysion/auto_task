import subprocess
import cv2
import numpy as np
import random
import time
import pyperclip
import urllib.parse
import logging
import math
import config.settings as settings

logger = logging.getLogger(__name__)


def _adb_prefix() -> str:
    """返回当前设备对应的 ADB 命令前缀。"""
    return f'"{settings.ADB_EXECUTABLE}" -s {settings.DEVICE}'


def cmd(command: str) -> subprocess.CompletedProcess:
    """执行 ADB 命令，返回码非 0 时记录错误（不抛异常，由上层重试逻辑处理）"""
    result = subprocess.run(
        f"{_adb_prefix()} {command}",
        shell=True,
        capture_output=True,
        text=True,
    )
    if result.returncode != 0:
        logger.error("ADB 命令失败 (exit %s): %s", result.returncode, result.stderr.strip())
    return result


# 点击
def tap(x: int, y: int) -> None:
    """点击屏幕指定坐标，并保留短暂延迟等待界面响应。"""
    cmd(f"shell input tap {x} {y}")
    # 点击后延迟1秒
    logger.info("[adb shell] tap (%s, %s)", x, y)
    time.sleep(random.uniform(3, 4))


# 滑动
def swipe(x1: int, y1: int, x2: int, y2: int, duration: int = 300) -> None:
    """从起点滑动到终点，duration 表示滑动持续时间（毫秒）。"""
    cmd(f"shell input swipe {x1} {y1} {x2} {y2} {duration}")
    # 点击后延迟1秒
    logger.info("[adb shell] swipe (%s, %s) -> (%s, %s)", x1, y1, x2, y2)
    time.sleep(random.uniform(1, 2))


def screencap() -> "np.ndarray":
    """使用 ADB 对设备截图并返回 OpenCV 图像 (BGR)"""
    try:
        p = subprocess.Popen(
            f"{_adb_prefix()} exec-out screencap -p",
            shell=True,
            stdout=subprocess.PIPE
        )
        data = p.stdout.read()

        if not data:
            raise RuntimeError("未读取到截图数据")

        img = cv2.imdecode(np.frombuffer(data, np.uint8), cv2.IMREAD_COLOR)
        return img
    except Exception as e:
        raise RuntimeError(f"[ERROR] 截图失败：{e}")


# 模拟真实人类滑动
def human_swipe() -> None:
    """在当前屏幕执行一次距离和时长略有随机的向上滑动。"""
    start_y = random.randint(1200, 1500)
    end_y = random.randint(300, 500)
    duration = random.randint(250, 380)

    swipe(500, start_y, 500, end_y, duration)
    time.sleep(random.uniform(0.8, 1.4))


# 输入文字
def input_text(text: str) -> None:
    """向安卓设备输入文字"""
    adb_cmd = f'shell input text {text}'
    cmd(adb_cmd)
    time.sleep(random.uniform(2, 3))


# 返回
def back() -> None:
    """返回"""
    cmd(f'shell input keyevent KEYCODE_BACK')
    logger.info("[adb shell] keyevent KEYCODE_BACK")
    time.sleep(random.uniform(1, 2))


# 获取剪切板
def get_clipboard() -> str:
    """读取 PC 剪贴板；失败时由调用方记录并尝试设备端兜底。"""
    return pyperclip.paste()


# 打开分享链接
def open_url(url: str) -> None:
    """使用 ADB 打开链接"""
    encoded = urllib.parse.quote(url, safe=":/?&=")
    adb_cmd = f'shell am start -a android.intent.action.VIEW -d \\"{encoded}\\""'
    cmd(adb_cmd)
    logger.info("[adb shell] %s", adb_cmd)
    time.sleep(5)


# 等待并校验
def wait_and_tap(desc: str, x: int, y: int, x0: int, y0: int,
                 threshold: int = 30, retries: int = 3) -> bool:
    """
    尝试多次并点击
    :param desc: 描述
    :param x: 目标 x 坐标
    :param y: 目标 y 坐标
    :param x0: 实际匹配到的 x 坐标
    :param y0: 实际匹配到的 y 坐标
    :param threshold: 欧几里得距离阈值
    :param retries: 尝试次数（默认 3 次）
    :return: 是否成功
    """
    for i in range(1, retries + 1):
        logger.info("第 %s 次尝试点击 (%s, %s) %s, 校验 (%s, %s)", i, x, y, desc, x0, y0)

        # 计算欧几里得距离
        distance = math.hypot(x - x0, y - y0)
        logger.info("欧几里得距离: %.2f", distance)

        # 距离在阈值内，认为匹配成功
        if distance <= threshold:
            logger.success("%s 成功", desc)
            tap(x, y)
            return True
        # 未成功则等待后继续下一次
        time.sleep(3)

    logger.error("%s 失败（已尝试 %s 次）", desc, retries)
    return False


# 打开应用 adb -s <当前设备> shell am start -n
# com.jxnews.jxttn/com.zjonline.xsb_main.MainAliasActivity.MainAliasActivityDefault
def open_app(package_name: str) -> bool:
    """打开应用，并返回 ADB 启动命令是否成功。"""
    result = cmd(f'shell am start -n {package_name}')
    logger.info("[adb shell] am start -n %s", package_name)
    if result.returncode != 0:
        logger.error(
            "打开应用失败，返回码 %s：%s",
            result.returncode,
            (result.stderr or result.stdout or "").strip(),
        )
        return False
    time.sleep(15)
    return True


# 关闭应用 adb -s <当前设备> shell am force-stop com.jxnews.jxttn
def close_app(package_name: str) -> None:
    """关闭应用"""
    cmd(f'shell am force-stop {package_name}')
    logger.info("[adb shell] am force-stop %s", package_name)
    time.sleep(5)
