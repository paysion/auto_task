"""探索工具：执行一步动作(点击/滑动/等待)后 dump 当前 UI 层次。

用法：
    python step.py <label> text <text>           # 点 text，等待后 dump
    python step.py <label> idtext <rid> <text>   # 点 resourceId+text
    python step.py <label> xy <x> <y>            # 点坐标
    python step.py <label> swipe <x1> <y1> <x2> <y2>
    python step.py <label> wait <text>           # 等 text 出现后 dump
    python step.py <label> relax                 # 只 dump 当前页

输出 dump_ui/<label>.xml + .locatable（UTF-8）。
"""
import os
import sys
import time
import xml.etree.ElementTree as ET

import uiautomator2 as u2

DEVICE = "127.0.0.1:5555"
OUT = os.path.join(os.path.dirname(__file__), "dump_ui")


def dump(d, label):
    """将当前 UI 层次保存为 XML 和可定位控件摘要。"""
    os.makedirs(OUT, exist_ok=True)
    xml = d.dump_hierarchy()
    with open(os.path.join(OUT, f"{label}.xml"), "w", encoding="utf-8") as f:
        f.write(xml)
    root = ET.fromstring(xml)
    nodes = list(root.iter("node"))
    loc = []
    for n in nodes:
        rid = n.get("resource-id", "")
        text = n.get("text", "")
        desc = n.get("content-desc", "")
        if rid or text or desc:
            loc.append((n.get("class", ""), n.get("bounds", ""), n.get("clickable", ""),
                        rid, text, desc))
    with open(os.path.join(OUT, f"{label}.locatable"), "w", encoding="utf-8") as f:
        f.write(f"# {label} total={len(nodes)} locatable={len(loc)}\n")
        for cls, b, clk, rid, text, desc in loc:
            anchors = []
            if rid:
                anchors.append(f"id={rid}")
            if text:
                anchors.append(f"text={text!r}")
            if desc:
                anchors.append(f"desc={desc!r}")
            f.write(f"{cls:<40} {b:<24} clickable={clk:<5} {'  '.join(anchors)}\n")
    print(f"[{label}] total={len(nodes)} locatable={len(loc)}")


def main():
    """执行命令行指定动作，等待界面稳定后导出 UI。"""
    if len(sys.argv) < 2:
        print("usage: python step.py LABEL [action ...]")
        return
    d = u2.connect(DEVICE)
    label = sys.argv[1]
    action = sys.argv[2] if len(sys.argv) > 2 else "relax"

    if action == "text":
        d(text=sys.argv[3]).click()
    elif action == "idtext":
        d(resourceId=sys.argv[3], text=sys.argv[4]).click()
    elif action == "xy":
        d.click(int(sys.argv[3]), int(sys.argv[4]))
    elif action == "swipe":
        d.swipe(*map(int, sys.argv[3:7]))
    elif action == "wait":
        d(text=sys.argv[3]).wait(timeout=10)
    elif action == "back":
        d.press("back")

    time.sleep(1.5)
    dump(d, label)


if __name__ == "__main__":
    main()
