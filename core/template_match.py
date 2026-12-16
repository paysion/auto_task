import cv2
import numpy as np
import os
import logging
from typing import Optional, Tuple, List

logger = logging.getLogger(__name__)


def find_template(screen: "np.ndarray", template_path: str,
                  threshold: float = 0.8) -> Tuple[Optional[int], Optional[int], Optional[float]]:
    """使用灰度模板匹配定位图片中心，低于阈值时返回空结果。"""
    if not os.path.exists(template_path):
        raise FileNotFoundError(f"模板文件不存在: {template_path}")

    tpl = cv2.imread(template_path)
    if tpl is None:
        raise ValueError(f"无法加载模板图片: {template_path}")

    h, w = tpl.shape[:2]
    # 截图与模板都转换为灰度
    screen = cv2.cvtColor(screen, cv2.COLOR_BGR2GRAY)
    tpl = cv2.cvtColor(tpl, cv2.COLOR_BGR2GRAY)

    # 使用TM_CCOEFF_NORMED
    result = cv2.matchTemplate(screen, tpl, cv2.TM_CCOEFF_NORMED)
    if result is None:
        return None, None, None

    _, max_val, _, max_loc = cv2.minMaxLoc(result)

    logger.info("匹配度: %.4f", max_val)

    if max_val < threshold:
        return None, None, None

    x = max_loc[0] + w // 2
    y = max_loc[1] + h // 2
    return x, y, max_val


def find_template_edge(screen: "np.ndarray", template_path: str,
                       threshold: float = 0.5) -> Tuple[Optional[int], Optional[int], Optional[float]]:
    """
    基于边缘的模板匹配（背景颜色随意变化也能匹配稳定）

    参数:
        screen        - 截图 (BGR格式的numpy数组)
        template_path - 模板路径
        threshold     - 匹配阈值（值越大越严格，0.4~0.6常用）

    返回:
        (x, y, score) 或 (None, None, None)
    """
    if not os.path.exists(template_path):
        raise FileNotFoundError(f"模板文件不存在: {template_path}")

    tpl = cv2.imread(template_path)
    if tpl is None:
        raise ValueError(f"无法加载模板图片: {template_path}")

    h, w = tpl.shape[:2]

    # ---- 灰度化 ----
    screen_gray = cv2.cvtColor(screen, cv2.COLOR_BGR2GRAY)
    tpl_gray = cv2.cvtColor(tpl, cv2.COLOR_BGR2GRAY)

    # ---- Canny提取边缘（重点）----
    screen_edge = cv2.Canny(screen_gray, 50, 150)
    tpl_edge = cv2.Canny(tpl_gray, 50, 150)

    # ---- 模板匹配 ----
    result = cv2.matchTemplate(screen_edge, tpl_edge, cv2.TM_CCOEFF_NORMED)
    if result is None:
        return None, None, None

    min_val, max_val, min_loc, max_loc = cv2.minMaxLoc(result)

    logger.info("[Edge匹配] 匹配度: %.4f", max_val)

    if max_val < threshold:
        return None, None, None

    # 中心坐标
    x = max_loc[0] + w // 2
    y = max_loc[1] + h // 2
    return x, y, max_val


def find_template_hu(screen: "np.ndarray", template_path: str,
                     threshold: float = 0.3) -> Tuple[Optional[int], Optional[int], Optional[float]]:
    """
    使用 Hu 矩（形状匹配）来定位模板位置。
    优点：不在意颜色、亮度、背景，只看轮廓形状。

    参数：
        screen        - 截图（BGR numpy array）
        template_path - 模板路径
        threshold     - 形状匹配阈值（值越小越相似，0.1~0.5 之间常用）

    返回：
        (x, y, score) 或 (None, None, None)
    """

    if not os.path.exists(template_path):
        raise FileNotFoundError(f"模板文件不存在: {template_path}")

    tpl = cv2.imread(template_path)
    if tpl is None:
        raise ValueError(f"无法加载模板图片: {template_path}")

    # ---- 灰度 + 二值化（用于提取轮廓） ----
    gray_tpl = cv2.cvtColor(tpl, cv2.COLOR_BGR2GRAY)
    gray_screen = cv2.cvtColor(screen, cv2.COLOR_BGR2GRAY)

    _, th_tpl = cv2.threshold(gray_tpl, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)
    _, th_screen = cv2.threshold(gray_screen, 0, 255, cv2.THRESH_BINARY + cv2.THRESH_OTSU)

    # ---- 找模板的主轮廓 ----
    contours_tpl, _ = cv2.findContours(th_tpl, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
    if len(contours_tpl) == 0:
        return None, None, None
    cnt_tpl = max(contours_tpl, key=cv2.contourArea)

    h, w = gray_tpl.shape[:2]

    best_score = 999
    best_loc = None

    # ---- 滑窗遍历屏幕（类似模板匹配，但只比较形状） ----
    for y in range(0, screen.shape[0] - h, max(2, h // 10)):
        for x in range(0, screen.shape[1] - w, max(2, w // 10)):

            roi = th_screen[y:y+h, x:x+w]

            contours_roi, _ = cv2.findContours(roi, cv2.RETR_EXTERNAL, cv2.CHAIN_APPROX_SIMPLE)
            if len(contours_roi) == 0:
                continue

            cnt_roi = max(contours_roi, key=cv2.contourArea)

            # Hu 矩形状匹配（越小越相似）
            score = cv2.matchShapes(cnt_tpl, cnt_roi, cv2.CONTOURS_MATCH_I1, 0)

            if score < best_score:
                best_score = score
                best_loc = (x, y)

    # ---- 阈值判断 ----
    logger.info("[Hu匹配] 形状相似度: %.4f", best_score)

    if best_loc is None or best_score > threshold:
        return None, None, None

    x, y = best_loc
    center_x = x + w // 2
    center_y = y + h // 2

    return center_x, center_y, best_score


def find_template_robust(screen: "np.ndarray", template_path: str,
                         gray_threshold: float = 0.8, edge_threshold: float = 0.5
                         ) -> Tuple[Optional[int], Optional[int], Optional[float]]:
    """
    鲁棒的模板匹配：先尝试普通灰度匹配，失败后降级到边缘匹配。

    策略：
      1. 灰度匹配（TM_CCOEFF_NORMED）：精确度高，但对颜色/亮度敏感
      2. 边缘匹配（Canny）：对颜色变化不敏感，适应不同主题/亮度

    :param screen:         截图（BGR numpy array）
    :param template_path:  模板图片路径
    :param gray_threshold: 灰度匹配阈值，默认 0.8
    :param edge_threshold: 边缘匹配阈值，默认 0.5
    :return: (x, y, score) 或 (None, None, None)
    """
    # 1️⃣ 先尝试普通灰度匹配
    x, y, score = find_template(screen, template_path, gray_threshold)
    if x is not None:
        logger.info("灰度匹配成功，score=%.4f", score)
        return x, y, score

    # 2️⃣ 降级到边缘匹配（对颜色变化不敏感）
    logger.warning("灰度匹配失败，降级到边缘匹配（灰度score=%.2f）", score if score else 0)
    x, y, score = find_template_edge(screen, template_path, edge_threshold)
    if x is not None:
        logger.info("边缘匹配成功，score=%.4f", score)
        return x, y, score

    logger.error("灰度+边缘匹配均失败: %s", template_path)
    return None, None, None


def find_best_template(screenshot: "np.ndarray", template_paths: List[str], min_score: float = 0.0
                       ) -> Tuple[Optional[int], Optional[int], Optional[float], Optional[str]]:
    """
    在多个模板中选择匹配度最高的一个（灰度匹配）

    :param screenshot: 当前截图（adb.screencap() 的返回值）
    :param template_paths: 模板图片路径列表
    :param min_score: 最低可接受匹配度
    :return: (best_x, best_y, best_score, best_template_path) 或 (None, None, None, None)
    """
    best_result = (None, None, None, None)
    best_score = min_score

    for path in template_paths:
        x, y, score = find_template(screenshot, path)

        # 未匹配到直接跳过
        if x is None or y is None or score is None:
            continue

        # 选择匹配度更高的
        if score > best_score:
            best_score = score
            best_result = (x, y, score, path)

    return best_result


def find_best_template_robust(screenshot: "np.ndarray", template_paths: List[str],
                               gray_threshold: float = 0.8, edge_threshold: float = 0.5,
                               min_score: float = 0.0
                               ) -> Tuple[Optional[int], Optional[int], Optional[float], Optional[str]]:
    """
    在多个模板中选择匹配度最高的一个（鲁棒策略：灰度 → 边缘降级）

    策略：
      1. 先用灰度匹配遍历所有模板，取最高分
      2. 如果灰度全部失败，换边缘匹配遍历所有模板
      3. 返回全局最优结果

    :param screenshot:      当前截图
    :param template_paths:  模板路径列表
    :param gray_threshold:  灰度匹配阈值
    :param edge_threshold:  边缘匹配阈值
    :param min_score:       最低可接受匹配度
    :return: (best_x, best_y, best_score, best_template_path)
    """
    best_result = (None, None, None, None)
    best_score = min_score

    # 1️⃣ 先尝试所有模板的灰度匹配
    logger.info("第一轮：灰度匹配...")
    for path in template_paths:
        x, y, score = find_template(screenshot, path, gray_threshold)
        if x is not None and score is not None and score > best_score:
            best_score = score
            best_result = (x, y, score, path)
            logger.info("%s 灰度匹配成功，score=%.4f", path, score)

    if best_result[0] is not None:
        logger.info("灰度匹配最优: %s, score=%.4f", best_result[3], best_score)
        return best_result

    # 2️⃣ 灰度全部失败 → 降级到边缘匹配
    logger.warning("灰度匹配全部失败，降级到边缘匹配...")
    for path in template_paths:
        x, y, score = find_template_edge(screenshot, path, edge_threshold)
        if x is not None and score is not None and score > best_score:
            best_score = score
            best_result = (x, y, score, path)
            logger.info("%s 边缘匹配成功，score=%.4f", path, score)

    if best_result[0] is not None:
        logger.info("边缘匹配最优: %s, score=%.4f", best_result[3], best_score)
    else:
        logger.error("灰度+边缘匹配全部失败！")

    return best_result


def find_button(desc: str, screenshot: "np.ndarray", template_paths: List[str],
                min_score: float = 0.6) -> Optional[Tuple[int, int]]:
    """
    查找匹配度最高的按钮，找不到直接失败

    :return: (x, y) 或 None
    """
    x, y, score, path = find_best_template(
        screenshot, template_paths, min_score=min_score
    )

    if x is None:
        logger.error("未找到【%s】按钮", desc)
        return None

    logger.info("匹配度最高的【%s】按钮：%s，score=%.2f", desc, path, score)
    return x, y


if __name__ == "__main__":
    # 尝试不同的路径
    screen = cv2.imread("../templates/screenshots/living_video.png")
    print(f"屏幕截图尺寸: {screen.shape}")

    # 尝试不同的模板路径
    template_path = "../templates/buttons/living_video_btn.png"

    # 添加debug=True参数
    result = find_template(screen, template_path, threshold=0.8)

    if result is None:
        print("模板未找到，可能原因:")
        print("1. 图片分辨率/缩放不同")
        print("2. 颜色/亮度不同")
        print("3. 模板不存在于屏幕中")
        print("4. 需要调整阈值")

        # 尝试多种匹配方法
        methods = ['cv2.TM_CCOEFF_NORMED', 'cv2.TM_CCORR_NORMED', 'cv2.TM_SQDIFF_NORMED']

        tpl = cv2.imread(template_path)
        print(f"\n测试不同匹配方法:")
        for method_name in methods:
            method = eval(method_name)
            result = cv2.matchTemplate(screen, tpl, method)
            _, max_val, _, max_loc = cv2.minMaxLoc(result)
            print(f"{method_name}: {max_val:.4f}")
    else:
        print(f"找到模板: {result}")
