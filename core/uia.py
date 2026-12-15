"""uiautomator2 封装：按 resource-id / text 定位控件。

与 core/adb.py 的分工：adb.py 走「坐标 + 模板匹配 + OCR」，本模块走「控件定位」。
大江新闻的原生页面控件基本都带稳定的 resource-id，能用控件定位的场合优先用本模块。
页面控件清单见 dump_ui/UI_LOCATABILITY.md。
"""
import logging
import random
import time

import uiautomator2 as u2

import config.settings as settings

logger = logging.getLogger(__name__)

_d = None


def device():
    """获取设备连接（全局复用，避免每次调用重新握手）"""
    global _d
    if _d is None:
        _d = u2.connect(settings.DEVICE)
        logger.info("[uia] 已连接设备 %s", settings.DEVICE)
    return _d


def reconnect() -> None:
    """丢弃当前连接，下次调用时重新建立"""
    global _d
    _d = None
    logger.info("[uia] 已重置设备连接")


def _obj(rid=None, text=None):
    """构造控件选择器，rid 与 text 同时给出时为「且」关系"""
    if not rid and not text:
        raise ValueError("必须提供 rid 或 text 之一")
    kwargs = {}
    if rid:
        kwargs["resourceId"] = rid
    if text:
        kwargs["text"] = text
    return device()(**kwargs)


def exists(rid=None, text=None, timeout=0.0) -> bool:
    """控件是否存在；timeout>0 时轮询等待出现"""
    try:
        obj = _obj(rid, text)
        return bool(obj.wait(timeout=timeout)) if timeout else obj.exists
    except Exception as e:
        logger.warning("[uia] 查找失败 id=%s text=%s: %s", rid, text, e)
        return False


def dismiss_unlogin_prompt(timeout=1.0) -> bool:
    """关闭启动时可能出现的未登录引导弹窗。

    弹窗会拦住底部导航，因此选择「稍后再说」，由账号切换流程继续执行
    密码登录，而不是在这里点「立即登录」。
    """
    later_text = settings.TEXT_UNLOGIN_LATER
    if not exists(text=later_text, timeout=timeout):
        return False

    logger.info("[uia] 检测到未登录引导弹窗，选择「稍后再说」")
    for attempt in range(2):
        if tap(
            "未登录引导「稍后再说」",
            text=later_text,
            timeout=1,
        ):
            time.sleep(0.8)
            if not exists(text=later_text, timeout=0.3):
                logger.info("[uia] 未登录引导弹窗已关闭")
                return True
        logger.warning(
            "[uia] 未登录引导弹窗关闭失败（第 %s 次）",
            attempt + 1,
        )
    return False


def tap(desc: str, rid=None, text=None, timeout=5.0, index=0) -> bool:
    """定位并点击控件。

    注意：很多控件（底部 tab、子 tab、宫格项）clickable=false，但 u2 的 click()
    会按 bounds 中心点下 tap，仍然有效，无需因此改用坐标。
    """
    try:
        obj = _obj(rid, text)
        if timeout and not obj.wait(timeout=timeout):
            logger.error("[uia] 未找到 %s (id=%s text=%s)", desc, rid, text)
            return False
        if index:
            obj = obj[index]
        if not obj.exists:
            logger.error("[uia] 未找到 %s (id=%s text=%s)", desc, rid, text)
            return False
        obj.click()
        logger.info("[uia] 点击 %s", desc)
        return True
    except Exception as e:
        logger.error("[uia] 点击 %s 失败: %s", desc, e)
        return False


def tap_ratio(desc: str, rid, x_ratio=0.2, y_ratio=0.75, timeout=5.0) -> bool:
    """按控件 bounds 的相对位置点击，避开控件中心的浮层。"""
    try:
        obj = _obj(rid=rid)
        if timeout and not obj.wait(timeout=timeout):
            logger.error("[uia] 未找到 %s (id=%s)", desc, rid)
            return False
        bounds = obj.info.get("bounds") or {}
        left = bounds.get("left", 0)
        top = bounds.get("top", 0)
        right = bounds.get("right", 0)
        bottom = bounds.get("bottom", 0)
        if right <= left or bottom <= top:
            return False
        x = int(left + (right - left) * x_ratio)
        y = int(top + (bottom - top) * y_ratio)
        device().click(x, y)
        logger.info("[uia] 相对点击 %s (%s, %s)", desc, x, y)
        return True
    except Exception as exc:
        logger.error("[uia] 相对点击 %s 失败: %s", desc, exc)
        return False


def tap_element(element, desc: str = "元素") -> bool:
    """点击已定位到的控件对象（避免再次按 id 取到列表里的第一个）"""
    try:
        element.click()
        logger.info("[uia] 点击 %s", desc)
        return True
    except Exception as e:
        logger.error("[uia] 点击 %s 失败: %s", desc, e)
        return False


def text_of(rid, index=0, default="") -> str:
    """读取控件文本"""
    try:
        obj = _obj(rid=rid)
        if index:
            obj = obj[index]
        return obj.get_text() or default
    except Exception:
        return default


def clear_toast() -> None:
    """清除 App 上一条 Toast，避免把旧提示误判成当前操作结果。"""
    try:
        device().clear_toast()
    except Exception as exc:
        logger.warning("[uia] 清除 Toast 失败: %s", exc)


def toast_text(wait_timeout=0.0) -> str:
    """读取 App 最近一条 Toast；没有提示时返回空字符串。"""
    try:
        return (
            device().toast.get_message(
                wait_timeout=wait_timeout,
                default="",
            )
            or ""
        )
    except Exception as exc:
        logger.warning("[uia] 读取 Toast 失败: %s", exc)
        return ""


def set_text(rid, text, desc="输入框") -> bool:
    """向输入框写入文本。

    走无障碍 ACTION_SET_TEXT，不依赖输入法（AdbKeyboard 在本环境装不上，
    adb.input_text 也发不了中文），中文输入用这个。
    """
    try:
        obj = _obj(rid=rid)
        if not obj.wait(timeout=5):
            logger.error("[uia] 未找到 %s (id=%s)", desc, rid)
            return False
        obj.clear_text()
        obj.set_text(text)
        logger.info("[uia] 输入文本到 %s（%s 字）", desc, len(text))
        return True
    except Exception as e:
        logger.error("[uia] 输入文本到 %s 失败: %s", desc, e)
        return False


def is_checked(rid) -> bool:
    """读取勾选框（CheckBox）状态"""
    try:
        return bool(_obj(rid=rid).info.get("checked"))
    except Exception:
        return False


def texts_of(rid) -> list:
    """读取同 id 所有控件的文本"""
    try:
        return [(o.get_text() or "") for o in list(_obj(rid=rid))]
    except Exception:
        return []


def attr_of(rid, name, index=0, default="") -> str:
    """读取控件属性，如 contentDescription（播放进度就挂在 desc 上）"""
    try:
        obj = _obj(rid=rid)
        if index:
            obj = obj[index]
        return obj.info.get(name) or default
    except Exception:
        return default


def list_items(container_rid, fields, timeout=5.0, min_height=0) -> list:
    """遍历容器控件，抽取每个容器内子控件的文本。

    :param container_rid: 容器（如视频卡片 ll_videoLayout）的 resource-id
    :param fields: {"键名": 子控件 resource-id}，如 {"title": ID_VIDEO_TITLE}
    :param min_height: 过滤掉高度不足的容器。列表滚动后顶部常残留一个被裁掉的
        窄条（同一 item 的重复节点），它取到的子控件文本会串位，必须剔除
    :return: [{"title": ..., "duration": ..., "height": ..., "element": <控件对象>}, ...]
    """
    try:
        containers = _obj(rid=container_rid)
        if timeout and not containers.wait(timeout=timeout):
            return []
        items = []
        for c in containers:
            bounds = c.info.get("bounds") or {}
            height = bounds.get("bottom", 0) - bounds.get("top", 0)
            if min_height and height < min_height:
                continue
            item = {"element": c, "height": height}
            for key, child_rid in fields.items():
                try:
                    item[key] = c.child(resourceId=child_rid).get_text() or ""
                except Exception:
                    item[key] = ""
            items.append(item)
        return items
    except Exception as e:
        logger.warning("[uia] 遍历 %s 失败: %s", container_rid, e)
        return []


def parse_duration(text: str) -> int:
    """把 '00:08' / '01:02:03' 解析为秒数，解析失败返回 0"""
    if not text:
        return 0
    try:
        parts = [int(p) for p in text.strip().split(":")]
    except ValueError:
        return 0
    seconds = 0
    for n in parts:
        seconds = seconds * 60 + n
    return seconds


def _human_vertical_swipe(
    start_ratio,
    end_ratio,
    duration_range=(0.16, 0.24),
) -> None:
    """按屏幕比例生成带轻微抖动的竖滑，避免每次手势完全一致。"""
    d = device()
    width = d.info["displayWidth"]
    height = d.info["displayHeight"]
    center_x = width // 2
    start_x = center_x + random.randint(-max(1, width // 40), max(1, width // 40))
    start_y = int(height * random.uniform(*start_ratio))
    end_x = start_x + random.randint(-max(1, width // 80), max(1, width // 80))
    end_y = int(height * random.uniform(*end_ratio))
    duration = random.uniform(*duration_range)

    d.swipe(start_x, start_y, end_x, end_y, duration)
    logger.info(
        "[uia] 竖滑 (%s, %s) -> (%s, %s)，用时 %.2f 秒",
        start_x,
        start_y,
        end_x,
        end_y,
        duration,
    )


def swipe_up() -> None:
    """屏幕中线向上滑（翻到下一个）。

    注意距离要够大：全屏播放器的竖向 ViewPager 实测 300px 的短滑翻不了页，
    需要约 900px 才能触发吸附。"""
    _human_vertical_swipe((0.84, 0.89), (0.18, 0.23))


def swipe_down() -> None:
    """屏幕中线向下滑，用于短视频切换到下一个。"""
    _human_vertical_swipe((0.18, 0.23), (0.84, 0.89))


def press_back() -> None:
    """返回键"""
    device().press("back")
    logger.info("[uia] 返回")


def current_package() -> str:
    """当前前台应用包名"""
    try:
        return device().app_current().get("package", "")
    except Exception as e:
        logger.warning("[uia] 获取前台应用失败: %s", e)
        return ""
