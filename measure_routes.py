"""Run with KiCad Python after release.py on the same board revision."""
import csv
import json
from collections import defaultdict
from pathlib import Path
import math
import pcbnew as pcb

ROOT = Path(__file__).resolve().parent
BOARD = ROOT / "Hub.kicad_pcb"
DRC = ROOT / "review-NOT-FOR-PRODUCTION/drc.json"
DOCS = ROOT / "docs"


def point_distance(p, a, b):
    dx, dy = b.x - a.x, b.y - a.y
    square = dx * dx + dy * dy
    t = ((p.x - a.x) * dx + (p.y - a.y) * dy) / square if square else 0
    t = min(1, max(0, t))
    return math.hypot(p.x - a.x - t * dx, p.y - a.y - t * dy)


def gap(left, right):
    closest = math.inf
    for s in left:
        a, b = s.GetStart(), s.GetEnd()
        for t in right:
            if t.GetLayer() != s.GetLayer():
                continue
            c, d = t.GetStart(), t.GetEnd()
            separation = min(point_distance(a, c, d), point_distance(b, c, d),
                             point_distance(c, a, b), point_distance(d, a, b))
            closest = min(closest, separation - (s.GetWidth() + t.GetWidth()) / 2)
    return f"{closest / 1e6:.4f}" if math.isfinite(closest) else "—"


def main():
    if DRC.stat().st_mtime < BOARD.stat().st_mtime:
        raise ValueError("请先对当前 PCB 运行 release.py")
    board = pcb.LoadBoard(str(BOARD))
    pads = defaultdict(list)
    traces = defaultdict(list)
    vias = defaultdict(list)
    for fp in board.GetFootprints():
        for p in fp.Pads():
            if p.GetNetname():
                pads[p.GetNetname()].append(f"{fp.GetReference()}.{p.GetNumber()}")
    for t in board.GetTracks():
        (vias if isinstance(t, pcb.PCB_VIA) else traces)[t.GetNetname()].append(t)
    drc = json.loads(DRC.read_bytes())
    missing = defaultdict(int)
    for issue in drc["unconnected_items"]:
        descriptions = [item["description"] for item in issue["items"]]
        affected = {n for n in pads if any(f"[{n}]" in text for text in descriptions)}
        if not affected:
            raise ValueError(f"无法定位断线所属网络 {descriptions}")
        for n in affected:
            missing[n] += 1
    lengths = {}
    ranges = {}
    status = {}
    with (DOCS / "routes.csv").open("w", newline="", encoding="utf-8-sig") as file:
        out = csv.writer(file)
        out.writerow(["网络", "DRC未连接项", "焊盘", "线段数", "过孔数", "F.Cu长度mm", "B.Cu长度mm",
                      "In2.Cu长度mm", "总长度mm", "最窄mm", "最宽mm", "最窄段总长mm"])
        for n in sorted(pads):
            tracks = traces[n]
            widths = [t.GetWidth() for t in tracks]
            lengths[n] = sum(t.GetLength() for t in tracks) / 1e6
            ranges[n] = [f"{w/1e6:.3f}" for w in (min(widths), max(widths))] if tracks else ["—", "—"]
            status[n] = f"断线 {missing[n]}" if missing[n] else ("单焊盘" if len(pads[n]) == 1 else "未报断线")
            sides = [sum(t.GetLength() for t in tracks if t.GetLayer() == side) / 1e6
                     for side in (pcb.F_Cu, pcb.B_Cu, pcb.In2_Cu)]
            narrow = sum(t.GetLength() for t in tracks if t.GetWidth() == min(widths)) / 1e6
            out.writerow([n, missing[n], " ".join(sorted(pads[n])), len(tracks), len(vias[n]),
                          *(f"{v:.4f}" for v in [*sides, lengths[n]]), *ranges[n], f"{narrow:.4f}"])
    report = ["# 实际布线测量", "",
              f"KiCad DRC 报告 {len(drc['unconnected_items'])} 项未连接，涉及 {sum(v>0 for v in missing.values())} 个网络。"
              "全部网络、各层长度和最窄线段累计长度见 [routes.csv](routes.csv)。",
              "", "裸露接地焊盘和引脚处使用盘中孔，设计孔径 0.20 mm，焊盘直径 "
              + "、".join(f"{d/1e6:.2f}" for d in sorted({v.GetWidth() for group in vias.values() for v in group})) + " mm。"
              "需采用树脂填孔、磨平和电镀铜盖帽（POFV），普通盖油无法防止焊锡流失。"
              "下单前按 [嘉立创填孔说明](https://jlcpcb.com/blog/bga-design-rules) 核对工艺与叠层兼容性。",
              "", "## 差分网络", "",
              "长度单位均为 mm。按单网累加外层线段中心线，含分支，不计焊盘、器件和过孔内部。"
              "过孔数分别列出。差值只对两线均有铜迹、非单焊盘且 DRC 未报断线的网络给出。"
              "最小间隙取同层两线段端点到对侧线段的最近铜边距离，交叉短路以 DRC 为准。"
              "局部最小值不能证明全程耦合、阻抗或端到端时差。", "",
              "|网络前缀|P 长|N 长|绝对差|P/N 过孔|最小间隙|P/N 最窄线宽|P / N 连通性|",
              "|---|---:|---:|---:|---:|---:|---:|---|"]
    for p in sorted(pads):
        if not p.endswith("_P") or p[:-1]+"N" not in pads:
            continue
        n = p[:-1]+"N"
        ok = all(status[k] == "未报断线" and traces[k] for k in (n, p))
        skew = f"{abs(lengths[p]-lengths[n]):.4f}" if ok else "—"
        report.append(f"|{p[:-2]}|{lengths[p]:.4f}|{lengths[n]:.4f}|{skew}|"
                      f"{len(vias[p])}/{len(vias[n])}|{gap(traces[p], traces[n])}|"
                      f"{ranges[p][0]}/{ranges[n][0]}|{status[p]} / {status[n]}|")
    report += ["", "## 电源与开关网络", "",
               "表中线宽仅计线段。线宽、过孔个数和连接状态不能单独证明载流能力、压降或温升。", "",
               "|网络|最窄 mm|最宽 mm|过孔|连通性|", "|---|---:|---:|---:|---|"]
    for n in sorted(pads):
        if n.startswith(("+", "DC_")) or any(k in n for k in ("VIN", "VBUS", "_IN", "_OUT", "FUSED", "SW", "VCC", "24V", "GND")):
            report.append(f"|{n}|{ranges[n][0]}|{ranges[n][1]}|{len(vias[n])}|{status[n]}|")
    (DOCS / "routes.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    print("\n".join(report))


if __name__ == "__main__":
    main()
