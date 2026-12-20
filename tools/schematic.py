"""Publish the all-pin PDF from the same parts as index.circuit.tsx.

Run bun run parts, then python tools/schematic.py. Requires ReportLab
and the DengXian and Consolas fonts shipped with Windows.
"""
import json
import math
import os
import re
from collections import Counter, defaultdict
from pathlib import Path

from reportlab.lib.colors import HexColor
from reportlab.lib.pagesizes import A3, landscape
from reportlab.pdfbase.pdfmetrics import registerFont, stringWidth
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.pdfgen.canvas import Canvas

ROOT = Path(__file__).resolve().parents[1]
W, H = landscape(A3)
LEFT, TOP, END = 33, 99, H - 56
GAP = 28
COL = (W - 2 * LEFT - 2 * GAP) / 3
INK, MUTED, RULE = "#162C40", "#475F72", "#AEBFC6"
WIRE, RAIL, FILL = "#00665F", "#A74612", "#F2F7F9"
MONO, BOLD, SANS, HEAVY = "Consolas", "ConsolasBold", "DengXian", "DengXianBold"
SUPPLIES = {"VIN24", "V1V2", "V3V3", "V5", "JACK24"}


def pads(part):
    return [pin for pin in part["pads"] if pin["id"]]


def prefix(part):
    return re.match(r"[A-Za-z]+", part["ref"])[0]


def supply(net):
    return net in SUPPLIES or net.endswith(("_RAW", "_VBUS", "_VOUT", "_VDD12", "_VDD33", "_VCC"))


def sheets(parts):
    """Keep the repeated channels and their component banks on parallel sheets."""
    pages = []
    values = {p["ref"]: p["value"] for p in parts}

    def buck(top, rail, load):
        upper, lower = (float(values[f"R{i}"].split("k")[0]) for i in [top, top + 1])
        target = 0.8 * (1 + upper / lower)
        return f"{rail}    /    {load}    /    标称 {target:.4f} V"

    def page(name, group, left, center, right):
        cols = []
        for title, refs in (left, center):
            col = [p for p in group if re.fullmatch(refs, p["ref"])]
            group = [p for p in group if p not in col]
            cols.append((title, col))
        cols.append((right, group))
        pages.append((name, cols))

    page("24 V 输入、保护与上电时序",
         [p for p in parts if p["section"] in {"DC input", "Rail sequencing"}],
         ("电源插座与反接保护    /    中心正极", "J450|Q45[01]|D450|C45[012]"),
         ("电子保险丝、限流与分压", "U450|R45[0-5]|C453"),
         "稳压器使能与电源指示")
    page("板载稳压电源", [p for p in parts if p["section"].startswith("Buck ")],
         (buck(461, "V5", "下行供电与偏置"), "U451|L451|[RC]46[0-9]"),
         (buck(471, "V1V2", "集线器内核"), "U452|L452|[RC]47[0-9]"),
         buck(481, "V3V3", "主控与接口逻辑"))
    page("电脑侧 USB-C    /    数据上行", [p for p in parts if p["section"] == "Host"],
         ("连接器与静电保护", "J150|D15[0-3]"),
         ("方向识别、通道选择与交流耦合", "U150|R15[45]|C15[0-3]"),
         "VBUS 检测、连接指示与去耦")

    for i, title in enumerate(["上游与 USB-C 分支", "级联与 USB-A、SD 分支"], 1):
        group = [p for p in parts if p["section"].startswith(f"U{i} ")]
        page(f"USB5744    /    {title}", group,
             ("集线器与参考时钟", r"U\d+|Y\d+|C[15][67]"),
             ("发送端交流耦合与复位", r"C(1[589]|5[589]|6\d)|R(1|11)"),
             "电源去耦与端口配置")

    page("USB-A 下行    /    BC1.2 CDP", [p for p in parts if p["section"].startswith("USB-A ")],
         ("A1 供电、检测与连接指示", "(J|U|R|C|LED)20[02468]"),
         ("数据与电源保护", "D20[0-7]"),
         "A2 供电、检测与连接指示")

    page("全尺寸 SD    /    读卡器与卡座", [p for p in parts if p["section"] == "SD reader"],
         ("读卡器、晶振与上行接口", "U100|C10[0-3]|Y100|R100"),
         ("卡座、静电保护与电源开关", "J100|D10[01]|U102|C11[23467]"),
         "外部 Flash 与读卡器去耦")

    for i, block in [(1, "35"), (2, "40")]:
        group = [p for p in parts if p["section"] == f"C{i} · TPS55289"]
        page(f"USB-C {i}    /    可调升降压电源", group,
             ("调节器、自举与电感", f"U{block}0|L{block}0|C{block}[234]|R{block}[123]"),
             ("电流采样、环路补偿与模拟地", f"R{block}[04567]|C{block}[567]"),
             "输入与输出电容")

        def refs(pattern):
            base = 250 if i == 1 else 300
            return "|".join(f"{r[0]}{base + int(r[1:])}" for r in pattern.split())

        conn = refs("J0 D0 D1 D2 R4 R5 C2 C3 R19 R20")
        mux = refs("U1 C4 R6 C5 C6 C7 C8")
        data = f'{conn}|{mux}|{refs("D3 D4 D5 D6 D7 U4 C9")}'
        group = [p for p in parts if p["section"] == f"USB-C PD {i}"]
        page(f"USB-C {i}    /    数据、指示与端口检测",
             [p for p in group if re.fullmatch(data, p["ref"])],
             ("插座、状态灯与 VBUS 检测", conn),
             ("高速通道选择与交流耦合", mux),
             "静电保护与 CC 切换")
        page(f"USB-C {i}    /    VBUS 开关与 VCONN",
             [p for p in group if not re.fullmatch(data, p["ref"])],
             ("端口保护与背靠背 MOSFET", refs("U0 C0 C1 R1 R2 R3 Q0 Q1 R0")),
             ("CC1    /    VCONN 供电与放电", refs("U2 C10 R7 R9 D10 R11 R13 R15 D12 R17 C12 C14")),
             "CC2    /    VCONN 供电与放电")

    page("PD 主控、调试与故障指示", [p for p in parts if p["section"] == "MCU & SWD"],
         ("主控引脚分配", "U550"), ("SWD、复位与总线上拉", "J550|R55[0-3]|C554"),
         "故障指示与主控去耦")
    return pages


class Drawing:
    def __init__(self, path, pages):
        font_dir = Path(os.environ["WINDIR"]) / "Fonts"
        for face, filename in [(MONO, "consola"), (BOLD, "consolab"),
                               (SANS, "Deng"), (HEAVY, "Dengb")]:
            registerFont(TTFont(face, font_dir / (filename + ".ttf")))
        self.c = Canvas(str(path), pagesize=(W, H), pageCompression=1, invariant=1)
        self.c.setTitle("Bobtail   /   双路 USB-C PD 集线器   /   电气原理图")
        self.c.setAuthor("Bobtail")
        self.pages = pages
        self.sheets = defaultdict(set)
        self.drawn = Counter()
        for page, (_, cols) in enumerate(pages, 2):
            for _, parts in cols:
                for part in parts:
                    for pin in pads(part):
                        if pin["net"]:
                            self.sheets[pin["net"]].add(page)

    def line(self, *pts, color=INK, width=1, fill=None):
        path = self.c.beginPath()
        path.moveTo(pts[0], H - pts[1])
        for x, y in zip(pts[2::2], pts[3::2]):
            path.lineTo(x, H - y)
        self.c.setStrokeColor(HexColor(color))
        self.c.setLineWidth(width)
        if fill:
            path.close()
            self.c.setFillColor(HexColor(fill))
        self.c.drawPath(path, stroke=1, fill=bool(fill))

    def box(self, x, y, w, h, color=INK, fill=None, width=1):
        self.line(x, y, x + w, y, x + w, y + h, x, y + h, x, y,
                  color=color, fill=fill, width=width)

    def dot(self, x, y, r=1.5, color=WIRE):
        self.c.setFillColor(HexColor(color))
        self.c.circle(x, H - y, r, stroke=0, fill=1)

    def text(self, x, y, value, size=9, face=MONO, color=INK, align=0, limit=None):
        value = str(value)
        length = stringWidth(value, face, size)
        if limit and length > limit:
            size *= limit / length
            length = limit
        if size < 6:
            raise ValueError(f"Sheet {self.page} has an illegible label {value!r} ({size:.1f} pt)")
        self.c.setFont(face, size)
        self.c.setFillColor(HexColor(color))
        self.c.drawString(x - length * align, H - y, value)

    def link(self, x, y, w, h, target):
        self.c.linkRect("", f"s{target}", (x, H - y - h, x + w, H - y), thickness=0)

    def frame(self, page, title):
        self.page = page
        count = len(self.pages) + 1
        self.c.bookmarkPage(f"s{page}")
        self.c.addOutlineEntry(f"{page:02d}    {title}", f"s{page}")
        self.c.setLineJoin(1)
        self.c.setLineCap(1)
        self.box(18, 18, W - 36, H - 36, INK, width=1.25)
        self.text(LEFT, 46, "BOBTAIL", 17, BOLD, WIRE)
        self.text(LEFT, 62, "USB-C  /  PD HUB", 9.5, BOLD, MUTED)
        self.line(145, 30, 145, 62, color=RULE)
        self.text(165, 54, title, 22, HEAVY)
        self.text(W - 206, 44, "电气原理图    /    A3", 11.5, HEAVY, MUTED, 1)
        self.text(W - 206, 60, "tscircuit   •   100 × 80 mm   •   4L", 9.5, MONO, MUTED, 1)
        self.line(W - 186, 30, W - 186, 62, color=RULE)
        self.text(W - 162, 51, "目录", 11, HEAVY, WIRE)
        self.link(W - 166, 33, 35, 23, 1)
        self.text(W - LEFT, 53, f"{page:02d} / {count:02d}", 18, BOLD, INK, 1)
        self.line(18, 77, W - 18, 77, width=1.15)
        self.line(18, H - 45, W - 18, H - 45, color=RULE)
        self.text(LEFT, H - 28, "同名网络跨页相连。网标旁的页码可跳转至另一张图纸。", 9.5, SANS)
        self.text(390, H - 28, "×   未连接", 9.5, HEAVY, MUTED)
        self.text(490, H - 28, "V5   电源", 9.5, HEAVY, RAIL)
        self.text(590, H - 28, "GND   公共地", 9.5, HEAVY, MUTED)
        self.text(710, H - 28, "D_P   信号", 9.5, HEAVY, WIRE)
        self.text(W - LEFT, H - 28, "JLC04161H-7628    /    USB 5 Gb/s  +  USB 2.0", 9.5, MONO, MUTED, 1)

    def label(self, pin, x, y, sign, space):
        net = pin["net"]
        if not net:
            self.line(x - 2.7, y - 2.7, x + 2.7, y + 2.7, color=MUTED)
            self.line(x - 2.7, y + 2.7, x + 2.7, y - 2.7, color=MUTED)
            return
        self.dot(x, y, 1.15)
        color = MUTED if net == "GND" else RAIL if supply(net) else WIRE
        other = sorted(self.sheets[net] - {self.page})
        if other and net not in SUPPLIES | {"GND"}:
            dest = next((p for p in other if p > self.page), other[0])
            label_width = stringWidth(net, BOLD, 9.5)
            end = x + min(space, label_width + 23) * sign
            self.text(end, y + 2.6, f"[{dest:02d}]", 7, BOLD, MUTED, int(sign == 1))
            self.link(min(x, end), y - 5, abs(x - end), 10, dest)
            space -= 18
        self.text(x + sign * 4, y + 3, net, 9.5, BOLD, color, int(sign == -1), space - 4)

    def chip(self, x, y, w, h, part):
        pins = pads(part)
        ref, value, mpn = part["ref"], part["value"], part["mpn"]
        self.text(x, y + 11, ref, 13, BOLD, INK)
        self.text(x + 52, y + 11, value, 11.5, HEAVY, INK, limit=w - 52)
        if mpn and mpn != value:
            self.text(x + 52, y + 24, mpn, 9, MONO, MUTED, limit=w - 52)
        y += 33
        h -= 39
        mid = x + w / 2
        half = w * 0.188
        self.box(mid - half, y, 2 * half, h, INK, FILL, 1.12)
        n = math.ceil(len(pins) / 2)
        for side, row in [(-1, pins[:n]), (1, pins[n:][::-1])]:
            for i, pin in enumerate(row):
                px = mid + side * half
                py = y + (i + 0.5) * (h - 8) / n + 4
                tx = px + side * 22
                self.line(px, py, tx, py, color=WIRE, width=0.85)
                self.text(px + side * 10.5, py - 1.9, pin["id"], 7.6, MONO, MUTED, 0.5, 19)
                if pin.get("label"):
                    self.text(px - side * 5, py + 2.8, pin["label"], 8.9, MONO, INK,
                              int(side == 1), half - 7)
                self.label(pin, tx, py, side, w / 2 - half - 22)
        self.drawn[ref] += 1

    def symbol(self, part, x, y, vertical, first):
        """Local axis runs from the first displayed pin to the other pin."""
        kind = prefix(part)
        dx, dy = int(not vertical), int(vertical)

        def line(*points, fill=None):
            pts = []
            for a, b in zip(points[::2], points[1::2]):
                pts.extend([x + a * dx - b * dy, y + b * dx + a * dy])
            self.line(*pts, width=1.2, fill=fill)

        if kind == "C":
            line(-11, 0, -2, 0)
            line(-2, -7, -2, 7)
            line(2, -7, 2, 7)
            line(2, 0, 11, 0)
            if any(q.get("label") == "+" for q in pads(part)):
                pos = -6 if first.get("label") == "+" else 6
                line(pos, 4, pos, 8)
                line(pos - 2, 6, pos + 2, 6)
        elif kind in ("L", "FB"):
            for n in range(4):
                arc = []
                for j in range(13):
                    a = j * math.pi / 12
                    arc.extend([-8.25 + 5.5 * n - 2.75 * math.cos(a), -4 * math.sin(a)])
                line(*arc)
        elif kind in ("LED", "D"):
            if "bidir" in part["value"].lower():
                line(-11, 0, 11, 0)
                for d in (-8, 8):
                    line(d, -5, d, 5, 0, 0, d, -5, fill=INK)
                line(-3, -8, 0, -6, 0, 6, 3, 8)
                self.drawn[part["ref"]] += 1
                return
            k = -1 if first.get("label", first["id"]) in {"K", "1"} else 1
            line(-11, 0, 11, 0)
            line(-k * 5, -6, -k * 5, 6, k * 5, 0, -k * 5, -6, fill=INK)
            if kind == "LED" or "LED" in part["value"].upper() or any(
                (pin["net"] or "").startswith("LED_") for pin in pads(part)
            ):
                line(k * 5, -6, k * 5, 6)
                for a in [-4, 1]:
                    line(a, -6, a + 5, -12, a + 4.5, -9)
                    line(a + 5, -12, a + 2, -11)
            elif "TVS" in part["value"] or "ESD" in part["value"]:
                line(k * 8, -8, k * 5, -6, k * 5, 6, k * 2, 8)
            else:
                line(k * 5, -6, k * 5, 6)
        elif kind in ("Y", "X"):
            line(-11, 0, -5, 0)
            line(-5, -6, -5, 6)
            line(-2.5, -7, 2.5, -7, 2.5, 7, -2.5, 7, -2.5, -7)
            line(5, -6, 5, 6)
            line(5, 0, 11, 0)
        elif kind in ("R", "F"):
            line(-11, -3.5, 11, -3.5, 11, 3.5, -11, 3.5, -11, -3.5)
            if kind == "F":
                line(-11, 0, 11, 0)
        else:
            raise ValueError(f"Unknown symbol {part['ref']}")
        self.drawn[part["ref"]] += 1

    def series(self, x, y, w, h, part):
        cx, cy = x + w / 2, y + h * 0.55
        pins = pads(part)
        self.text(cx, cy - 16, part["ref"], 10.5, BOLD, INK, 0.5)
        self.text(cx, cy + 16, part["value"], 9.5, SANS, INK, 0.5, w - 24)
        self.symbol(part, cx, cy, False, pins[0])
        for sign, pin in zip([-1, 1], pins):
            tx = cx + sign * 46
            self.line(cx + sign * 11, cy, tx, cy, color=WIRE)
            self.text(cx + sign * 22, cy - 2.5, pin["id"], 7.5, MONO, MUTED, 0.5, 17)
            self.label(pin, tx, cy, sign, w / 2 - 46)

    def chain(self, x, y, w, h, pair):
        a, b, common = pair
        cy = y + h * 0.55
        for part, sign in [(a, -1), (b, 1)]:
            cx = x + w / 2 + sign * 72
            outer, inner = sorted(pads(part), key=lambda pin: pin["net"] == common)
            self.text(cx, cy - 16, part["ref"], 10.5, BOLD, INK, 0.5)
            self.text(cx, cy + 17, part["value"], 9.5, SANS, INK, 0.5, 135)
            self.symbol(part, cx, cy, False, outer if sign < 0 else inner)
            self.line(cx - sign * 11, cy, x + w / 2, cy, color=WIRE)
            self.line(cx + sign * 11, cy, cx + sign * 31, cy, color=WIRE)
            for dx, pin in [(sign, outer), (-sign, inner)]:
                self.text(cx + dx * 20, cy - 3, pin["id"], 7.5, MONO, MUTED, 0.5, 17)
            self.label(outer, cx + sign * 31, cy, sign, w / 2 - 103)
        self.dot(x + w / 2, cy)
        self.text(x + w / 2, cy - 4, common, 9.5, BOLD, WIRE, 0.5, 86)

    def sense(self, x, y, w, h, network):
        shunt, cap, *arms = network
        upper, lower = y + 36, y + h - 36
        for pos, part in [(upper, shunt), (lower, cap)]:
            cx = x + w / 2
            first, second = pads(part)
            self.symbol(part, cx, pos, False, first)
            self.text(cx, pos - 15, part["ref"], 10.5, BOLD, align=0.5)
            self.text(cx, pos + 18, part["value"], 9.5, SANS, align=0.5)
            for sign, pin in zip([-1, 1], (first, second)):
                self.line(cx + sign * 11, pos, cx + sign * 98, pos, color=WIRE)
                self.text(cx + sign * 23, pos - 3, pin["id"], 7.5, MONO, MUTED, 0.5)
                self.label(pin, cx + sign * 98, pos, sign, w / 2 - 98)
        for sign, a, b in zip([-1, 1], pads(shunt), pads(cap)):
            arm = next(p for p in arms if {q["net"] for q in pads(p)} == {a["net"], b["net"]})
            v, i = sorted(pads(arm), key=lambda q: q["net"] == b["net"])
            sx, cy = cx + sign * 70, (upper + lower) / 2
            self.dot(sx, upper)
            self.line(sx, upper, sx, cy - 11, color=WIRE)
            self.symbol(arm, sx, cy, True, v)
            self.line(sx, cy + 11, sx, lower, color=WIRE)
            self.dot(sx, lower)
            self.text(sx - 5, cy - 13, v["id"], 7.5, MONO, MUTED, 1)
            self.text(sx - 5, cy + 18, i["id"], 7.5, MONO, MUTED, 1)
            self.text(sx + 12, cy - 2, arm["ref"], 10.5, BOLD)
            self.text(sx + 12, cy + 10, arm["value"], 9.5, SANS)

    def mos_pair(self, x, y, w, h, devices):
        first, second, bias = devices
        columns = [{name: [q for q in pads(fet) if q["label"] == name]
                    for name in "DSG"} for fet in (first, second)]
        for pins in columns:
            for terminal in pins.values():
                if len({q["net"] for q in terminal}) != 1:
                    raise ValueError(f"{first['ref']} MOSFET pad mismatch")
        src, gate = columns[0]["S"][0], columns[0]["G"][0]
        if (src["net"] != columns[1]["S"][0]["net"] or
                gate["net"] != columns[1]["G"][0]["net"] or
                {q["net"] for q in pads(bias)} != {src["net"], gate["net"]}):
            raise ValueError(f"{first['ref']} no longer has a common-source connection")
        cx, top, bottom = x + w / 2, y + 80, y + h - 24
        for sign, fet, pins in zip([-1, 1], (first, second), columns):
            fx = cx + sign * 73
            self.text(fx, y + 14, f"{fet['ref']}   {fet['value']}", 11, HEAVY, align=0.5)
            self.text(fx, y + 28, fet["mpn"], 9.5, MONO, MUTED, 0.5)
            drain = fx + sign * 18
            source = fx - sign * 18
            self.line(fx + sign * 36, top, drain, top, color=WIRE)
            self.label(pins["D"][0], fx + sign * 36, top, sign, w / 2 - 109)
            self.line(source, top, cx, top, color=WIRE)
            self.line(fx, top + 23, fx, bottom, cx, bottom, color=WIRE)
            for name, pos, ty in [("D", fx + sign * 53, top + 17),
                                  ("S", fx - sign * 41, top + 17),
                                  ("G", fx + sign * 13, top + 42)]:
                nums = ",".join(q["id"] for q in pins[name])
                self.text(pos, ty, name + " " + nums, 7.6, MONO, MUTED, 0.5)
            # Each intrinsic diode has its cathode at the outer drain.
            self.line(source, top + 14, source, top - 19, drain, top - 19, drain, top + 14)
            self.line(fx - sign * 5, top - 25, fx - sign * 5, top - 13,
                      fx + sign * 5, top - 19, fill=INK)
            self.line(fx + sign * 5, top - 25, fx + sign * 5, top - 13)
            self.line(fx, top + 14, fx, top, source, top)
            self.line(fx - 3, top + 7, fx + 3, top + 7, fx, top + 13, fill=INK)
            for dx in (-18, 0, 18):
                self.line(fx + dx - 5, top + 14, fx + dx + 5, top + 14, width=1.5)
            self.line(fx - 20, top + 23, fx + 20, top + 23, width=1.5)
            self.dot(source, top, color=INK)
            self.dot(drain, top, color=INK)
            self.drawn[fet["ref"]] += 1
        self.text(cx, top - 6, src["net"], 9.5, BOLD, WIRE, 0.5)
        self.text(cx, bottom + 13, gate["net"], 9.5, BOLD, WIRE, 0.5)
        a, b = sorted(pads(bias), key=lambda q: q["net"] == gate["net"])
        cy = (top + bottom) / 2
        self.dot(cx, top)
        self.line(cx, top, cx, cy - 11, color=WIRE)
        self.symbol(bias, cx, cy, True, a)
        self.line(cx, cy + 11, cx, bottom, color=WIRE)
        self.dot(cx, bottom)
        self.text(cx - 5, cy - 12, a["id"], 7.5, MONO, MUTED, 1)
        self.text(cx - 5, cy + 17, b["id"], 7.5, MONO, MUTED, 1)
        self.text(cx + 10, cy - 2, bias["ref"], 10.5, BOLD)
        self.text(cx + 10, cy + 11, bias["value"], 9.5, SANS)

    def crystal(self, x, y, w, h, block):
        crystal, caps = block
        cx, cy = x + w / 2, y + 49
        self.text(x, y + 12, crystal["ref"], 12, BOLD)
        self.text(x + 52, y + 12, crystal["value"], 11, HEAVY)
        self.text(x + w, y + 12, crystal["mpn"], 9.5, MONO, MUTED, 1, w / 2)
        terminals = [pin for pin in pads(crystal) if pin["net"] != "GND"]
        shield = [pin for pin in pads(crystal) if pin["net"] == "GND"]
        self.symbol(crystal, cx, cy, False, terminals[0])
        for sign, pin in zip([-1, 1], shield):
            sy = cy + sign * 11
            self.line(cx - 8, sy, cx + 8, sy)
            self.line(cx, sy, cx, sy + sign * 12, color=WIRE)
            self.text(cx - 5, cy + sign * 18 + 2, pin["id"], 7.5, MONO, MUTED, 1)
            self.label(pin, cx, sy + sign * 12, 1, 45)
        bottom = y + h - 15
        for sign, pin in zip([-1, 1], terminals):
            sx = cx + sign * 62
            self.line(cx + sign * 11, cy, sx + sign * 27, cy, color=WIRE)
            self.text(cx + sign * 22, cy - 3, pin["id"], 7.5, MONO, MUTED, 0.5)
            self.label(pin, sx + sign * 27, cy, sign, w / 2 - 89)
            cap = next(p for p in caps if any(q["net"] == pin["net"] for q in pads(p)))
            top, base = sorted(pads(cap), key=lambda q: q["net"] == "GND")
            dy = (cy + bottom) / 2
            self.line(sx, cy, sx, dy - 11, color=WIRE)
            self.dot(sx, cy)
            self.symbol(cap, sx, dy, True, top)
            self.line(sx, dy + 11, sx, bottom, cx, bottom, color=WIRE)
            self.text(sx - 5, dy - 7, top["id"], 7.5, MONO, MUTED, 1)
            self.text(sx - 5, dy + 13, base["id"], 7.5, MONO, MUTED, 1)
            self.text(sx + 13, dy - 1, cap["ref"], 10, BOLD)
            self.text(sx + 13, dy + 10, cap["value"], 9, SANS, limit=44)
        self.line(cx, bottom, cx, bottom + 8, color=WIRE)
        self.dot(cx, bottom)
        self.label(base, cx, bottom + 8, 1, 55)

    def shunts(self, x, y, w, h, parts):
        # A continuous rail represents only identical net names.
        n = len(parts)
        top, bottom = y + 16, y + h - 17
        cy = (top + bottom) / 2
        px = [x + w * (i + 0.20) / n for i in range(n)]
        for i, p in enumerate(parts):
            a, b = pads(p)
            if a["net"] == "GND":
                a, b = b, a
            sx = px[i]
            self.line(sx, top, sx, cy - 11, color=WIRE)
            self.line(sx, cy + 11, sx, bottom, color=WIRE)
            self.symbol(p, sx, cy, True, a)
            self.text(sx - 5, cy - 9, a["id"], 7.5, MONO, MUTED, 1, 10)
            self.text(sx - 5, cy + 14, b["id"], 7.5, MONO, MUTED, 1, 10)
            self.text(sx + 12, cy - 2, p["ref"], 10.5, BOLD)
            self.text(sx + 12, cy + 10, p["value"], 9, SANS, INK, 0, w / n - 23)
            net = a["net"]
            if i and any(pin["net"] == net for pin in pads(parts[i - 1])):
                self.line(px[i - 1], top, sx, top, color=WIRE)
            else:
                self.text(sx - 8, top - 4, net, 9, BOLD, RAIL if supply(net) else WIRE,
                          limit=w / n - 6)
            self.dot(sx, top)
            self.dot(sx, bottom)
        gx = (px[0] + px[-1]) / 2
        self.line(px[0], bottom, px[-1], bottom, color=WIRE)
        self.line(gx, bottom, gx, bottom + 5, color=WIRE)
        self.dot(gx, bottom)
        for j in range(3):
            self.line(gx - 6 + 2*j, bottom + 5 + 2.5*j, gx + 6 - 2*j,
                      bottom + 5 + 2.5*j, color=WIRE)
        self.text(gx + 11, bottom + 10, "GND", 8.5, BOLD, MUTED)

    def heading(self, x, y, w, text):
        self.text(x, y, text, 12, HEAVY, WIRE)
        self.line(x, y + 8, x + w, y + 8, color=RULE, width=0.9)
        self.line(x, y + 8, x + 24, y + 8, color=WIRE, width=2)

    def indicators(self, x, y, w):
        labels = {
            "PWR_A": "5 V 电源", "LED_FAULT": "故障", "LED_HOST": "电脑连接",
            "LED_C1": "USB-C 1 连接", "LED_PD1": "USB-C 1 PD 合同",
            "LED_C2": "USB-C 2 连接", "LED_PD2": "USB-C 2 PD 合同",
            "LED_A1": "USB-A 1 连接", "LED_A2": "USB-A 2 连接",
        }
        leds = {}
        for page, (_, cols) in enumerate(self.pages, 2):
            for _, group in cols:
                for p in group:
                    if prefix(p) not in {"D", "LED"}:
                        continue
                    for pin in pads(p):
                        if pin["net"] in labels:
                            leds[pin["net"]] = p["ref"], page
        self.heading(x, y, w, "状态指示灯索引")
        for dx, name in [(0, "指示状态"), (126, "位号"), (188, "网络"), (w - 24, "图页")]:
            self.text(x + dx, y + 29, name, 10.5, HEAVY, MUTED)
        for i, (net, caption) in enumerate(labels.items()):
            row = y + 57 + i * 27
            ref, page = leds[net]
            self.line(x, row - 17, x + w, row - 17, color=RULE, width=0.5)
            self.text(x, row, caption, 10.5, SANS)
            self.text(x + 126, row, ref, 10.5, BOLD)
            self.text(x + 188, row, net, 10.5, MONO, WIRE)
            self.text(x + w - 24, row, f"{page:02d}", 10.5, BOLD, WIRE)
            self.link(x, row - 17, w, 26, page)

    def overview(self):
        self.frame(1, "双路 USB-C PD 集线器   /   系统连接")
        self.heading(LEFT, 106, 724, "数据路径    /    USB 2.0 与 5 Gb/s 并行接入，高速差分阻抗目标为 90 Ω")
        self.heading(LEFT, 515, 724, "供电路径    /    额定输入与各路输出目标")
        self.heading(806, 106, W - LEFT - 806, "图纸索引")

        def block(x, cy, title, caption, color=INK):
            self.box(x, cy - 25, 192, 50, color, FILL)
            self.text(x + 96, cy - 3, title, 12.5, HEAVY, color, 0.5, 177)
            self.text(x + 96, cy + 14, caption, 10.5, SANS, MUTED, 0.5, 177)

        def branch(ax, bx, y, dest, color):
            mx = (ax + bx) / 2
            self.line(ax, y, mx, y, color=color, width=1.5)
            self.line(mx, dest[0], mx, dest[-1], color=color, width=1.5)
            for cy in dest:
                self.line(mx, cy, bx, cy, color=color, width=1.5)
                if color == RAIL:
                    self.line(bx - 6, cy + 3, bx, cy, bx - 6, cy - 3, color=color, fill=color)

        block(33, 187, "电脑侧 USB-C", "HD3SS3220   /   UFP")
        block(299, 187, "主集线器", "USB5744   /   U1", WIRE)
        block(299, 397, "级联集线器", "USB5744   /   U2", WIRE)
        block(565, 152, "USB-C 1", "HD3SS3212   /   PD")
        block(565, 222, "USB-C 2", "HD3SS3212   /   PD")
        block(565, 327, "USB-A 1", "BC1.2   /   CDP")
        block(565, 397, "USB-A 2", "BC1.2   /   CDP")
        block(565, 467, "全尺寸 SD 卡座", "GL3224-OIY04")
        self.line(225, 187, 299, 187, color=WIRE, width=1.5)
        self.line(395, 212, 395, 372, color=WIRE, width=1.5)
        self.text(407, 295, "H12", 10.5, BOLD, WIRE)
        branch(491, 565, 187, [152, 222], WIRE)
        branch(491, 565, 397, [327, 397, 467], WIRE)
        self.text(33, 246, "主机接口", 12, HEAVY)
        self.text(33, 267, "上行口仅传输数据。", 11, SANS, MUTED)
        self.text(33, 285, "主机 VBUS 用于检测连接状态，", 11, SANS, MUTED)
        self.text(33, 303, "与下行供电分离。", 11, SANS, MUTED)
        self.text(33, 360, "协议与状态", 12, HEAVY)
        self.text(33, 381, "STM32G0B1CBT6 控制两路 PD，", 11, SANS, MUTED)
        self.text(33, 399, "管理接口、合同与故障指示。", 11, SANS, MUTED)
        self.text(33, 417, "通过 SWD 连接调试器。", 11, SANS, MUTED)

        block(33, 625, "直流输入", "24 V   /   6 A", RAIL)
        block(299, 565, "TPS55289  ×  2", "独立可调变换器")
        block(299, 685, "LMR51450", "V5 母线")
        block(565, 565, "USB-C 1 / 2    各 45 W", "5、9、15 V / 3 A     20 V / 2.25 A", RAIL)
        block(565, 685, "USB-A 1 / 2    各 7.5 W", "5 V   /   1.5 A", RAIL)
        branch(225, 299, 625, [565, 685], RAIL)
        branch(491, 565, 565, [565], RAIL)
        branch(491, 565, 685, [685], RAIL)
        self.text(33, 750, "四口额定输出合计 105 W。板内 V5、V1V2 和 V3V3 的标称设定值见第 3 页。", 11, SANS)

        row = min(43, 624 / len(self.pages))
        for i, (name, _) in enumerate(self.pages, 2):
            y = 124 + (i - 2) * row
            self.text(806, y + row * 0.63, f"{i:02d}", 12.5, BOLD, WIRE)
            self.text(854, y + row * 0.63, name, 12.5, HEAVY, INK, limit=W - LEFT - 854)
            self.line(806, y + row, W - LEFT, y + row, color=RULE, width=0.55)
            self.link(806, y, W - LEFT - 806, row, i)
        self.c.showPage()

    def column(self, x, title, parts):
        self.heading(x, TOP + 9, COL, title)
        chip, series, shunts, crystals, pairs, items = [], [], [], [], [], []
        todo = parts.copy()
        refs = {p["ref"]: p for p in parts}
        for bank in ["35", "40"]:
            group = [f"R{bank}0", f"C{bank}7", f"R{bank}6", f"R{bank}7"]
            if set(group) <= refs.keys():
                items.append((self.sense, 202, [refs[ref] for ref in group]))
                todo = [p for p in todo if p["ref"] not in group]
        for bank in ["25", "30"]:
            group = [f"Q{bank}0", f"Q{bank}1", f"R{bank}3"]
            if set(group) <= refs.keys():
                items.append((self.mos_pair, 207, [refs[ref] for ref in group]))
                todo = [p for p in todo if p["ref"] not in group]
        for part in parts:
            if prefix(part) not in {"Y", "X"} or len(pads(part)) != 4:
                continue
            nets = [q["net"] for q in pads(part) if q["net"] != "GND"]
            caps = [p for p in todo if prefix(p) == "C" and {q["net"] for q in pads(p)}
                    in [{"GND", net} for net in nets]]
            if len(nets) == len(caps) == 2:
                crystals.append((part, caps))
                todo = [p for p in todo if p != part and p not in caps]
        for r in todo.copy():
            if r not in todo or prefix(r) != "R" or len(pads(r)) != 2:
                continue
            nets = [q["net"] for q in pads(r)]
            if sum(supply(n) for n in nets) != 1 or "GND" in nets:
                continue
            shared = next(n for n in nets if not supply(n))
            branch = [p for p in todo if len(pads(p)) == 2 and
                      (prefix(p) in {"LED", "D"} or
                       prefix(p) in {"R", "C"} and any(q["net"] == "GND" for q in pads(p)))
                      and any(q["net"] == shared for q in pads(p))]
            if len(branch) == 1:
                pairs.append((r, branch[0], shared))
                todo.remove(r)
                todo.remove(branch[0])
        for p in todo:
            pins = pads(p)
            if len(pins) != 2 or prefix(p) not in {"C", "R", "L", "F", "D", "X", "Y", "FB", "LED"}:
                chip.append(p)
            elif prefix(p) in {"C", "R"} and "GND" in {a["net"] for a in pins}:
                shunts.append(p)
            else:
                series.append(p)
        items += [(self.chip, 49 + math.ceil(len(pads(p)) / 2) * 15, p) for p in chip]
        items += [(self.crystal, 136, group) for group in crystals]
        items += [(self.chain, 55, pair) for pair in pairs]
        series.sort(key=lambda p: pads(p)[0]["net"] or "")
        items += [(self.series, 48, p) for p in series]
        shunts.sort(key=lambda p: sorted(pin["net"] for pin in pads(p)))
        if shunts:
            cols = math.ceil(len(shunts) / math.ceil(len(shunts) / 4))
            for i in range(0, len(shunts), cols):
                items.append((self.shunts, 91, shunts[i:i + cols]))
        y = TOP + 30
        preferred = sum(item[1] for item in items)
        scale = min(1.15, (END - y) / preferred)
        if scale < 0.83:
            raise ValueError(f"{title} needs more room ({preferred} vs {END-y:.0f} pt)")
        for draw, height, block in items:
            draw(x, y, COL, height * scale, block)
            y += height * scale
        if "D550" in refs:
            self.indicators(x, y + 42, COL)
        if "U151" in refs:
            self.heading(x, y + 32, COL, "D150、D151、D152 直通焊盘")
            self.text(x, y + 62, "NC 表示芯片内部悬空。电路板上的铜线连接以下引脚。", 10.5, SANS)
            self.text(x, y + 84, "1 与 10        2 与 9        4 与 7        5 与 6", 11, HEAVY, WIRE)

    def publish(self, parts):
        self.overview()
        for page, (title, cols) in enumerate(self.pages, 2):
            self.frame(page, title)
            for i, (name, col) in enumerate(cols):
                self.column(LEFT + i * (COL + GAP), name, col)
            self.c.showPage()
        target = Counter(p["ref"] for p in parts)
        if self.drawn != target:
            raise ValueError(f"Missing {target - self.drawn}, duplicated {self.drawn - target}")
        self.c.save()
        print(f"{len(self.pages)+1} pages, {len(parts)} parts, "
              f"{sum(len(pads(p)) for p in parts)} pins, {len(self.sheets)} nets")


if __name__ == "__main__":
    source = json.loads((ROOT / "build" / "parts.json").read_text(encoding="utf-8"))
    out = ROOT / "hardware" / "schematic.pdf"
    out.parent.mkdir(exist_ok=True)
    Drawing(out, sheets(source)).publish(source)
