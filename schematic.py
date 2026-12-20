"""Build the hierarchical KiCad schematic and compare its exported nets to the design."""
from dataclasses import dataclass
from importlib import import_module
import json
from pathlib import Path
import re
import shutil
import subprocess
from uuid import NAMESPACE_URL, uuid5
import xml.etree.ElementTree as ET

SECTIONS = {
    "power": "24 V input and system supplies",
    "up": "Host USB-C and orientation",
    "mcu": "Dual UCPD, SWD and indicators",
    "hub": "Cascaded SuperSpeed hubs",
    "sd": "SD card reader",
    "pd": "Programmable PD supplies",
    "ports": "Downstream USB connectors",
}
HEADER = '(version 20231120) (generator "eeschema")'
STROKE = '(stroke (width 0.254) (type default))'
ROOT = str(uuid5(NAMESPACE_URL, "Hub"))


def uid(key):
    return str(uuid5(NAMESPACE_URL, "Hub/" + key))


def q(s):
    return json.dumps(str(s), ensure_ascii=False)


def field(name, value, x, y, hide=False):
    return (f'(property {q(name)} {q(value)} (at {x:g} {y:g} 0) '
            f'(effects (font (size 1.27 1.27)) {"hide" if hide else ""}))')


def line(*points):
    pts = " ".join(f"(xy {x:g} {y:g})" for x, y in points)
    return f'(polyline (pts {pts}) {STROKE} (fill (type none)))'


def box(w, h):
    return f'(rectangle (start {-w:g} {h:g}) (end {w:g} {-h:g}) {STROKE} (fill (type background)))'


def glyph(prefix):
    if prefix == "C":
        return "".join(line((x, -2.54), (x, 2.54)) +
                       line((x, 0), (x * 4, 0)) for x in (-0.635, 0.635))
    if prefix in ("L", "FB"):
        return "".join(f'(arc (start {x:g} 0) (mid {x+0.635:g} 0.635) (end {x+1.27:g} 0) '
                       f'{STROKE} (fill (type none)))' for x in (-2.54, -1.27, 0, 1.27))
    if prefix in ("D", "LED"):
        rays = "".join(line((x, 1.27), (x - 1.27, 2.54), (x - 0.635, 2.54))
                       + line((x - 1.27, 1.905), (x - 1.27, 2.54))
                       for x in (-1.905, -3.175)) if prefix == "LED" else ""
        return (line((-2.54, 0), (2.54, 0)) + line((-1.27, -1.27), (-1.27, 1.27))
                + line((1.27, -1.27), (-1.27, 0), (1.27, 1.27), (1.27, -1.27)) + rays)
    return box(2.54, 1.016)


@dataclass
class Part:
    ref: str
    mpn: str
    manufacturer: str
    lcsc: str
    value: str
    footprint: str
    x: float
    y: float
    rotation: float
    pins: dict

    def prepare(self, info):
        self.prefix = re.match(r"[#A-Za-z]+", self.ref).group()
        self.simple = len(self.pins) == 2 and self.prefix in ("R", "C", "L", "FB", "F", "LED", "D")
        self.info = {str(k): v for k, v in info.items()}
        rows = (len(self.pins) + 1) // 2
        longest = max((len(name) for name, kind in info.values()), default=1)
        self.w = 2.54 if self.simple else 2.54 * max(4, (longest + 2) // 2 + 1)
        self.h = 2.54 if self.simple else (rows + 1) * 1.27
        self.terminals = {}
        for i, pad in enumerate(self.pins):
            side = -1 if i < rows else 1
            self.terminals[pad] = (side * (self.w + 3.81), (i % rows) * 2.54 - (rows - 1) * 1.27)
        key = re.sub(r"[^a-zA-Z0-9._+-]", "_", self.mpn)
        self.name = "PWR_FLAG" if self.prefix == "#FLG" else f"{self.prefix}_{key}"

    def library(self, qualified):
        lib = "HubParts:" if qualified else ""
        prefix = "LED" if self.footprint.startswith("LED_SMD:") else self.prefix
        shape = glyph(prefix) if self.simple else box(self.w, self.h)
        style = '(pin_numbers hide) (pin_names hide)' if self.simple else '(pin_names (offset 0.762))'
        flag = self.prefix == "#FLG"
        if flag:
            shape = line((-self.w, 0), (0, self.h), (self.w, 0), (0, -self.h), (-self.w, 0))
            style = '(power) (pin_numbers hide) (pin_names hide)'
        physical = "no" if flag else "yes"
        out = [f'(symbol "{lib}{self.name}" {style} (in_bom {physical}) (on_board {physical})',
               field("Reference", self.prefix, 0, self.h + 2.54, flag),
               field("Value", self.mpn, 0, -self.h - 2.54),
               field("Footprint", self.footprint, 0, 0, True),
               f'(symbol "{self.name}_0_1" {shape}) (symbol "{self.name}_1_1"']
        for pad, (x, y) in self.terminals.items():
            name, kind = self.info.get(pad, ("~", "passive"))
            out.append(f'(pin {kind} line (at {x:g} {-y:g} {0 if x < 0 else 180}) (length 3.81) '
                       f'(name {q(name)} (effects (font (size 1.016 1.016)))) '
                       f'(number {q(pad)} (effects (font (size 1.016 1.016)))))')
        return "\n".join(out) + "))"

    def place(self, sheet, x, y):
        key = "part/" + self.ref
        flag = self.prefix == "#FLG"
        physical = "no" if flag else "yes"
        out = [f'(symbol (lib_id "HubParts:{self.name}") (at {x:g} {y:g} 0) (unit 1) '
               f'(in_bom {physical}) (on_board {physical}) (dnp no) (uuid "{uid(key)}")',
               field("Reference", self.ref, x, y - self.h - 1.27, flag),
               field("Value", self.value, x, y + self.h + 1.27),
               field("Footprint", self.footprint, x, y, True),
               field("MPN", self.mpn, x, y, True),
               field("Manufacturer", self.manufacturer, x, y, True),
               field("LCSC", self.lcsc, x, y, True)]
        for pad in self.pins:
            out.append(f'(pin {q(pad)} (uuid "{uid(key + "/" + pad)}"))')
        out.append(f'(instances (project "Hub" (path "/{ROOT}/{uid("sheet/" + sheet)}" '
                   f'(reference {q(self.ref)}) (unit 1)))))')
        for pad, (dx, dy) in self.terminals.items():
            net = self.pins[pad]
            a, b = x + dx, y + dy
            ident = key + "/" + pad
            if net is None:
                out.append(f'(no_connect (at {a:g} {b:g}) (uuid "{uid(ident + "/NC")}"))')
                continue
            c = a + (-3.81 if dx < 0 else 3.81)
            out.append(f'(wire (pts (xy {a:g} {b:g}) (xy {c:g} {b:g})) '
                       f'(stroke (width 0) (type default)) (uuid "{uid(ident + "/wire")}"))')
            out.append(f'(global_label {q(net)} (shape passive) (at {c:g} {b:g} {180 if dx < 0 else 0}) '
                       f'(effects (font (size 1.016 1.016)) (justify {"right" if dx < 0 else "left"})) '
                       f'(uuid "{uid(ident + "/label")}"))')
        return "\n".join(out)


def write(name, content):
    Path(name).write_text(content + "\n", encoding="utf-8")


def title(text, x, y, size):
    return (f'(text {q(text)} (at {x:g} {y:g} 0) (effects (font (size {size} {size})) '
            f'(justify left)) (uuid "{uid("text/" + text)}"))')


def render(module, parts):
    # Assign nearby support components to the corresponding IC or connector.
    anchors = [p for p in parts if len(p.pins) >= 6]
    groups = {p.ref: [p] for p in anchors}
    for p in parts:
        if p.prefix == "#FLG":
            groups.setdefault("flags", []).append(p)
        elif len(p.pins) < 6:
            if anchors:
                near = min(anchors, key=lambda a: (p.x-a.x)**2 + (p.y-a.y)**2)
                groups[near.ref].append(p)
            else:
                groups.setdefault(module, []).append(p)
    # Choose the smallest standard landscape sheet that accommodates the columns.
    longest = max(len(net or "") for p in parts for net in p.pins.values())
    pitch = max(76.2, 2 * max(p.w for p in parts) + 2 * (longest * 1.27 + 12.7))
    for paper, width, height in [("A3", 420, 297), ("A2", 594, 420), ("A1", 841, 594), ("A0", 1189, 841)]:
        x, y = 16 + pitch / 2, 28
        body = []
        for ref, group in groups.items():
            for i, p in enumerate(group):
                h = 2 * p.h + 7.62
                if y + h + (6 if i == 0 else 0) > height - 50:
                    x, y = x + pitch, 28
                if i == 0:
                    y += 6
                body.append(p.place(module, round(x/1.27)*1.27, round((y + h/2)/1.27)*1.27))
                y += h
        if x + pitch/2 < width - 10:
            break
    else:
        raise ValueError(f"{module} exceeds A0")
    symbols = "\n".join(p.library(True) for p in {p.name:p for p in parts}.values())
    topic = SECTIONS.get(module, module)
    write(f"Hub-{module}.kicad_sch",
          f'(kicad_sch {HEADER} (uuid "{uid("page/" + module)}") (paper "{paper}") '
          f'(title_block (title {q(topic)})) (lib_symbols {symbols})\n'
          + title(topic, 16, 19, 3) + "\n" + "\n".join(body) + ")")


def generate():
    pages, symbols, pin_info = {}, {}, {}
    flags = 0
    for path in sorted(Path("modules").glob("*.py")):
        if path.stem.startswith("_"):
            continue
        mod = import_module("modules." + path.stem)
        if not hasattr(mod, "build"):
            continue
        parts = pages[path.stem] = []
        mod.build(lambda *args, **kwargs: parts.append(Part(*args, **kwargs)))
        for p in parts:
            p.pins = {str(k): v for k, v in p.pins.items()}
            info = getattr(mod, "PIN_INFO", {}).get(p.ref)
            if info:
                pin_info[p.mpn] = info
        for net in sorted(getattr(mod, "POWER_FLAGS", ())):
            flags += 1
            parts.append(Part(f"#FLG{flags:03}", "PWR_FLAG", "", "", "PWR_FLAG", "",
                              0, 0, 0, {"1": net}))
            pin_info["PWR_FLAG"] = {"1": ("~", "power_out")}
    if not pages:
        raise ValueError("No modules found")
    for parts in pages.values():
        for p in parts:
            info = pin_info.get(p.mpn, {})
            if p.ref.startswith("U") and len(info) != len(p.pins):
                print("Incomplete pin metadata", p.ref, p.mpn)
            p.prepare(info)
            if p.name in symbols:
                first = symbols[p.name]
                if first.pins.keys() != p.pins.keys() or first.footprint != p.footprint:
                    raise ValueError((p.ref, first.ref, p.mpn))
                p.terminals = first.terminals
            symbols[p.name] = p
    Path("libs").mkdir(exist_ok=True)
    write("libs/HubParts.kicad_sym", '(kicad_symbol_lib (version 20231120) (generator "kicad_symbol_editor")\n'
          + "\n".join(p.library(False) for p in symbols.values()) + ")")
    write("sym-lib-table", '(sym_lib_table (version 7)\n  (lib (name "HubParts")(type "KiCad")'
          '(uri "${KIPRJMOD}/libs/HubParts.kicad_sym")(options "")(descr "105 W USB hub")))')
    index = [f'(kicad_sch {HEADER} (uuid "{ROOT}") (paper "A4") '
             '(title_block (title "105 W USB 3.2 Gen 1 Hub")) (lib_symbols)',
             title("105 W   /   USB 3.2 Gen 1 Hub", 24, 27, 4),
             title("24 V input     2 x 45 W USB PD     2 x 7.5 W CDP     SD", 24, 39, 2)]
    for i, module in enumerate(sorted(pages, key=lambda m: list(SECTIONS).index(m) if m in SECTIONS else 99)):
        render(module, pages[module])
        x, y = 25 + i % 2 * 130, 58 + i // 2 * 26
        index.append(f'(sheet (at {x} {y}) (size 108 13) {STROKE} (fill (color 0 0 0 0)) '
                     f'(uuid "{uid("sheet/" + module)}") '
                     + field("Sheetname", SECTIONS.get(module, module), x+54, y+4)
                     + field("Sheetfile", f"Hub-{module}.kicad_sch", x+54, y+9)
                     + f'(instances (project "Hub" (path "/{ROOT}" (page "{i+2}")))))')
    write("Hub.kicad_sch", "\n".join(index) + '(sheet_instances (path "/" (page "1"))))')
    return pages


def verify(pages):
    cli = shutil.which("kicad-cli") or "C:/Program Files/KiCad/10.0/bin/kicad-cli.exe"
    Path("reports").mkdir(exist_ok=True)
    subprocess.run([cli, "sch", "erc", "-o", "reports/pre-erc.rpt", "Hub.kicad_sch"], check=True)
    netlist = "reports/Hub.xml"
    subprocess.run([cli, "sch", "export", "netlist", "--format", "kicadxml", "-o", netlist, "Hub.kicad_sch"], check=True)
    physical = [p for parts in pages.values() for p in parts if p.prefix != "#FLG"]
    expected = {(p.ref, pad): net for p in physical
                for pad, net in p.pins.items() if net is not None}
    actual = {(node.get("ref"), node.get("pin")): net.get("name")
              for net in ET.parse(netlist).findall("./nets/net")
              if not net.get("name").startswith("unconnected-") for node in net.findall("node")}
    mismatch = [(k, expected.get(k), actual.get(k)) for k in expected.keys() | actual.keys()
                if expected.get(k) != actual.get(k)]
    if mismatch:
        raise ValueError(len(mismatch), mismatch[:12])
    print(f"{len(pages)} sheets, {len(physical)} components, {len(expected)} connected pins matched")
    subprocess.run([cli, "sch", "export", "pdf", "-o", "reports/Hub.pdf", "Hub.kicad_sch"], check=True)


if __name__ == "__main__":
    verify(generate())
