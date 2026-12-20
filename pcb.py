"""使用 KiCad 10 自带的 Python 生成 Hub 四层板。"""
import argparse
import importlib
import json
import math
import os
from pathlib import Path
import sys
import xml.etree.ElementTree as ET
from uuid import NAMESPACE_URL, uuid5

import pcbnew as pcb

ROOT = Path(__file__).resolve().parent
SHARE = Path(sys.executable).parents[1] / "share/kicad"
LIBS = Path(os.environ.get("KICAD10_FOOTPRINT_DIR", SHARE / "footprints"))
mm = pcb.FromMM
OUTLINE = [(0, 0), (100, 0), (100, 80), (0, 80)]


def point(x, y):
    return pcb.VECTOR2I(mm(x), mm(y))


def project(nets):
    path = ROOT / "Hub.kicad_pro"
    template = SHARE / "template/kicad.kicad_pro"
    data = json.loads((path if path.exists() else template).read_text(encoding="utf-8"))
    data["meta"]["filename"] = path.name
    design = data["board"]["design_settings"]
    design["meta"] = {"version": 2}
    design["rules"].update(min_clearance=.1, min_copper_edge_clearance=.3,
                           min_hole_clearance=.1, min_hole_to_hole=.2,
                           min_track_width=.1, min_via_annular_width=.075,
                           min_via_diameter=.35, min_through_hole_diameter=.2,
                           min_text_height=.8, min_text_thickness=.15)
    widths = dict(Default=.1, USB90=.21, Input=3, System=2.5, Port=1.5, Logic=.6)
    classes = [dict(name=name, track_width=width, clearance=.1, via_diameter=.35,
                    via_drill=.2, diff_pair_width=.21, diff_pair_gap=.127,
                    diff_pair_via_gap=.2, priority=i if i else 2147483647)
               for i, (name, width) in enumerate(widths.items())]
    patterns = []
    for name in sorted(nets):
        group = {"VIN24": "Input", "+5V": "System", "+3V3": "Logic", "+1V2": "Logic"}.get(name)
        if name.endswith("_VBUS") and name != "HOST_VBUS":
            group = "Port"
        if name.endswith(("_P", "_N")) and name[:-1]+"P" in nets and name[:-1]+"N" in nets:
            group = "USB90"
        if group:
            patterns.append(dict(pattern=name, netclass=group))
    data["net_settings"] = dict(meta={"version": 5}, classes=classes, netclass_patterns=patterns)
    path.write_text(json.dumps(data, ensure_ascii=False, indent=2)+"\n", encoding="utf-8")


def mechanical(board, add):
    for start, end in zip(OUTLINE, OUTLINE[1:]+OUTLINE[:1]):
        line = pcb.PCB_SHAPE(board)
        line.SetShape(pcb.SHAPE_T_SEGMENT)
        line.SetStart(point(*start))
        line.SetEnd(point(*end))
        line.SetLayer(pcb.Edge_Cuts)
        line.SetWidth(mm(.05))
        board.Add(line)
    for i, (x, y) in enumerate([(4, 4), (96, 4), (96, 76), (4, 76)], 1):
        add(f"H{i}", "", "", "", "M3", "MountingHole:MountingHole_3.2mm_M3",
            x, y, 0, {})
        zone = pcb.ZONE(board)
        zone.SetIsRuleArea(True)
        zone.SetLayerSet(pcb.LSET.AllCuMask(4))
        zone.SetDoNotAllowTracks(True)
        zone.SetDoNotAllowVias(True)
        zone.SetDoNotAllowPads(True)
        zone.SetDoNotAllowZoneFills(True)
        zone.SetDoNotAllowFootprints(False)
        # 只在螺钉头部周边禁布，中心给 Ø3.2 mm 的 NPTH 本体留空。
        for radius in (3.51, 1.65):
            hole = -1 if radius == 3.51 else zone.Outline().NewHole()
            for k in range(64):
                theta = math.tau*k/64
                zone.AppendCorner(point(x+radius*math.cos(theta), y+radius*math.sin(theta)), hole)
        board.Add(zone)


def sync_schematic(board):
    tree = ET.parse(ROOT / "reports/Hub.xml")
    parts = {fp.GetReference(): fp for fp in board.GetFootprints()}
    for symbol in tree.findall("./components/comp"):
        part = parts[symbol.get("ref")]
        for field in symbol.findall("./fields/field"):
            key = field.get("name")
            if key in {"MPN", "Manufacturer", "LCSC"}:
                part.SetField(key, field.text or "")
                part.GetField(key).SetVisible(False)
    for net in tree.findall("./nets/net"):
        name = net.get("name")
        if not name.startswith("unconnected-"):
            continue
        node, = net.findall("node")
        # XML 使用显示名，PCB 对引脚名中的斜线转义。复合焊盘可能有多块铜。
        encoded = name.replace("/", "{slash}")
        nc = board.FindNet(encoded) or board.FindNet(name)
        if nc:
            nc.SetNetname(encoded)
        else:
            nc = pcb.NETINFO_ITEM(board, encoded)
            board.Add(nc)
        for pad in parts[node.get("ref")].Pads():
            if pad.GetNumber() == node.get("pin"):
                if pad.GetNetname() and pad.GetNetname() != encoded:
                    raise ValueError(f"{name} already connected to {pad.GetNetname()}")
                pad.SetNet(nc)
                pad.SetPinType(node.get("pintype"))
                pad.SetPinFunction(node.get("pinfunction", ""))


def make_board(placement_only):
    board = pcb.BOARD()
    board.SetCopperLayerCount(4)
    settings = board.GetDesignSettings()
    settings.m_CopperEdgeClearance = mm(.3)
    # 离线填充器没有加载工程的内层规则，NPTH 必须显式留出孔铜间距。
    settings.m_HoleClearance = mm(.3)
    settings.m_MinClearance = mm(.1)
    nets = {}
    refs = set()
    sheet = None

    def add(ref, mpn, manufacturer, lcsc, value, footprint, x, y, rotation, pins):
        if ref in refs:
            raise ValueError(f"duplicate reference {ref}")
        refs.add(ref)
        lib, name = footprint.split(":")
        folder = ROOT / "libs" if lib == "Custom" else LIBS
        part = pcb.FootprintLoad(str(folder / (lib+".pretty")), name)
        if not part:
            raise FileNotFoundError(f"{ref} {footprint}")
        part.SetFPID(pcb.LIB_ID(lib, name))
        part.SetReference(ref)
        part.SetValue(value)
        part.Reference().SetLayer(pcb.F_Fab)
        part.Reference().SetVisible(False)
        if sheet:
            part.SetPath(pcb.KIID_PATH(f"/{sheet}/{uuid5(NAMESPACE_URL, 'Hub/part/'+ref)}"))
        else:
            part.SetBoardOnly(True)
            part.SetExcludedFromPosFiles(True)
            part.SetLocked(True)
        part.SetPosition(point(x, y))
        part.SetOrientationDegrees(rotation)
        board.Add(part)
        pads = {p.GetNumber() for p in part.Pads() if p.GetNumber()}
        if pads != set(pins):
            raise ValueError(f"{ref} {footprint}: missing {pads-set(pins)}, extra {set(pins)-pads}")
        for pad in part.Pads():
            net = pins.get(pad.GetNumber())
            if net is not None:
                if net not in nets:
                    nets[net] = pcb.NETINFO_ITEM(board, net)
                    board.Add(nets[net])
                pad.SetNet(nets[net])

    mechanical(board, add)
    for module in sorted((ROOT / "modules").glob("*.py")):
        if module.stem.startswith("_"):
            continue
        sheet = uuid5(NAMESPACE_URL, "Hub/sheet/"+module.stem)
        importlib.import_module("modules."+module.stem).build(add)
    project(nets)
    for layer in (pcb.In1_Cu, pcb.In2_Cu):
        plane = pcb.ZONE(board)
        plane.SetLayer(layer)
        plane.SetNet(nets["GND"])
        plane.SetLocalClearance(mm(.3))
        plane.SetMinThickness(mm(.15))
        plane.SetPadConnection(pcb.ZONE_CONNECTION_FULL)
        for corner in OUTLINE:
            plane.AppendCorner(point(*corner), -1)
        board.Add(plane)
    print(f"{len(refs)} footprints, {len(nets)} nets", flush=True)
    import placement
    placement.place(board)
    if not placement_only:
        import router
        import tune
        import pdn
        router.route(board)
        tune.tune(board)
        pdn.reinforce(board)
    sync_schematic(board)
    board.BuildConnectivity()
    pcb.ZONE_FILLER(board).Fill(board.Zones())
    path = ROOT / "Hub.kicad_pcb"
    if not pcb.SaveBoard(str(path), board, True):
        raise OSError(path)
    # KiCad 10 SWIG 只暴露了叠层指针，直接写入原生叠层记录。
    raw = path.read_text(encoding="utf-8")
    head, setup, body = raw.partition("(setup\n")
    if not setup or "(stackup" in body:
        raise ValueError("unexpected KiCad stackup format")
    path.write_text(head+setup+STACKUP+body, encoding="utf-8")


STACKUP = """        (stackup
            (layer "F.SilkS" (type "Top Silk Screen"))
            (layer "F.Paste" (type "Top Solder Paste"))
            (layer "F.Mask" (type "Top Solder Mask") (thickness 0.01524) (epsilon_r 3.8))
            (layer "F.Cu" (type "copper") (thickness 0.035))
            (layer "dielectric 1" (type "prepreg") (thickness 0.2104) (material "7628") (epsilon_r 4.6))
            (layer "In1.Cu" (type "copper") (thickness 0.0152))
            (layer "dielectric 2" (type "core") (thickness 1.065) (material "FR4") (epsilon_r 4.6))
            (layer "In2.Cu" (type "copper") (thickness 0.0152))
            (layer "dielectric 3" (type "prepreg") (thickness 0.2104) (material "7628") (epsilon_r 4.6))
            (layer "B.Cu" (type "copper") (thickness 0.035))
            (layer "B.Mask" (type "Bottom Solder Mask") (thickness 0.01524) (epsilon_r 3.8))
            (layer "B.Paste" (type "Bottom Solder Paste"))
            (layer "B.SilkS" (type "Bottom Silk Screen"))
            (dielectric_constraints yes)
        )
"""


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--placement-only", action="store_true")
    make_board(parser.parse_args().placement_only)
