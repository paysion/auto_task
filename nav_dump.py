"""探索工具：依次导航到各 tab 并 dump UI 层次，分析控件可定位性。

用法：
    python nav_dump.py

产出：dump_ui/<label>.xml + dump_ui/<label>.locatable
控制台只输出 ASCII 摘要（避免 Windows GBK 乱码）；中文仅在 UTF-8 文件中。
"""
import os
import time
import sys
import xml.etree.ElementTree as ET

import uiautomator2 as u2

DEVICE = "127.0.0.1:5555"
OUT_DIR = os.path.join(os.path.dirname(__file__), "dump_ui")


def dump(d, label):
    """导出当前页面 XML，并生成可按控件属性定位的摘要文件。"""
    os.makedirs(OUT_DIR, exist_ok=True)
    xml = d.dump_hierarchy()
    with open(os.path.join(OUT_DIR, f"{label}.xml"), "w", encoding="utf-8") as f:
        f.write(xml)

    root = ET.fromstring(xml)
    nodes = list(root.iter("node"))
    total = len(nodes)
    locatable = []
    for n in nodes:
        rid = n.get("resource-id", "")
        text = n.get("text", "")
        desc = n.get("content-desc", "")
        cls = n.get("class", "")
        bounds = n.get("bounds", "")
        clickable = n.get("clickable", "")
        if rid or text or desc:
            locatable.append((rid, text, desc, cls, bounds, clickable))

    with open(os.path.join(OUT_DIR, f"{label}.locatable"), "w", encoding="utf-8") as f:
        f.write(f"# {label} — total nodes={total} locatable={len(locatable)}\n")
        for rid, text, desc, cls, bounds, clickable in locatable:
            anchors = []
            if rid:
                anchors.append(f"id={rid}")
            if text:
                anchors.append(f"text={text!r}")
            if desc:
                anchors.append(f"desc={desc!r}")
            f.write(f"{cls:<40} {bounds:<24} clickable={clickable:<5} {'  '.join(anchors)}\n")

    print(f"[{label}] total={total} locatable={len(locatable)} coord-only={total - len(locatable)}")
    return locatable


def main():
    """依次点击底部导航并保存各页面 UI 快照。"""
    d = u2.connect(DEVICE)
    info = d.info
    print(f"device={info.get('productName')} screen={info.get('displayWidth')}x{info.get('displayHeight')} pkg={d.app_current().get('package')}")

    # 底部 tab 的屏幕坐标（来自 dump：news_main_bottom_tab_id 容器，y 1502-1588，每 180px 一个）
    tabs = [
        ("tab_news", 90, 1552),      # 新闻
        ("tab_dajiang", 270, 1552),  # 大江号
        ("tab_video", 450, 1552),    # 视频
        ("tab_activity", 630, 1552), # 活动
        ("tab_mine", 810, 1552),     # 我的
    ]

    for label, x, y in tabs:
        d.click(x, y)
        time.sleep(1.5)
        dump(d, label)

    print("DONE")


if __name__ == "__main__":
    main()
