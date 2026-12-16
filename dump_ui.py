"""探索工具：dump 大江新闻当前页面的 UI 层次，分析哪些控件能被 uiautomator2 定位。

用法：
    python dump_ui.py [label]        # label 用于命名输出文件，默认 "current"

产出（写到 templates/screenshots/… 同级的 dump_ui 目录，便于集中查看）：
    <label>.xml       原始 accessibility XML
    <label>.locatable 可定位控件清单（有 resource-id / text / content-desc）与控制台摘要
"""
import sys
import os
import xml.etree.ElementTree as ET

import uiautomator2 as u2

DEVICE = "127.0.0.1:5555"
OUT_DIR = os.path.join(os.path.dirname(__file__), "dump_ui")


def main():
    """连接当前设备，导出 UI 层次和可定位控件清单。"""
    label = sys.argv[1] if len(sys.argv) > 1 else "current"
    os.makedirs(OUT_DIR, exist_ok=True)

    d = u2.connect(DEVICE)
    info = d.info
    print(f"[device] {info.get('productName')}  "
          f"screen={info.get('displayWidth')}x{info.get('displayHeight')}  "
          f"current_pkg={d.app_current().get('package')}")

    xml = d.dump_hierarchy()
    xml_path = os.path.join(OUT_DIR, f"{label}.xml")
    with open(xml_path, "w", encoding="utf-8") as f:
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
        # u2 能用的定位锚点：resource-id / text / content-desc
        if rid or text or desc:
            locatable.append((rid, text, desc, cls, bounds, clickable))

    # 写入可定位清单
    loc_path = os.path.join(OUT_DIR, f"{label}.locatable")
    with open(loc_path, "w", encoding="utf-8") as f:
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

    # 控制台摘要
    print(f"[{label}] total_nodes={total}  u2可定位节点={len(locatable)}  "
          f"纯坐标依赖节点={total - len(locatable)}")
    print(f"详情写入: {loc_path}\n")
    for rid, text, desc, cls, bounds, clickable in locatable:
        anchors = []
        if rid:
            anchors.append(f"id={rid}")
        if text:
            anchors.append(f"text={text!r}")
        if desc:
            anchors.append(f"desc={desc!r}")
        print(f"  {cls.split('.')[-1]:<24} {bounds:<24} {'  '.join(anchors)}")


if __name__ == "__main__":
    main()
