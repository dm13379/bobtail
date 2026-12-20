"""Transfer Bobtail's tscircuit design and routed geometry to KiCad 10.

Run 'bun run parts', prepare build/routes.json, then run 'python tools/pcb.py'.
Add --fabricate for the post-DRC Gerbers and drills. All coordinates in mm.
"""
import argparse
from collections import Counter
from itertools import pairwise
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess
import tempfile
import zipfile

from pcb_silk import silk

ROOT = Path(__file__).resolve().parents[1]
BUILD = ROOT / "build"
PROJECT = ROOT / "hardware"
LAYERS = ["F.Cu", "In1.Cu", "In2.Cu", "B.Cu"]
MOUNTS = [(4, 4), (96, 4), (96, 76), (4, 76)]
KICAD = (os.environ.get("KICAD_CLI") or shutil.which("kicad-cli") or
         r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe")


def quote(s):
    return json.dumps(str(s), ensure_ascii=False)


def xy(x, y):
    return f"{x:.6f} {y:.6f}"


def apertures(pad, y_sign, angle, side):
    # Separate stencil windows leave webs over the thermal land, ~64% area.
    nx, ny = (math.ceil(pad[d] / 1.5) for d in ("w", "h"))
    dx, dy = pad["w"] / nx, pad["h"] / ny
    for i in range(nx):
        x = pad["x"] + (i + 0.5 - nx / 2) * dx
        for j in range(ny):
            y = pad["y"] + (j + 0.5 - ny / 2) * dy
            yield (f'(pad "" smd rect (at {xy(x, y * y_sign)} {angle}) '
                   f'(size {xy(dx * 0.8, dy * 0.8)}) (layers "{side}.Paste"))')


def reference_row(part, size):
    """Keep the assembly reference legible across through-hole connectors."""
    w, h = part["body"]
    spans = sorted((p["y"] - p["h"] / 2, p["y"] + p["h"] / 2)
                   for p in part["pads"] if p.get("drill") and abs(p["x"]) <= (p["w"] + w) / 2)
    if not any(a < size * 0.7 and b > -size * 0.7 for a, b in spans):
        return 0
    lower = -h / 2
    rows = []
    for a, b in [*spans, (h / 2, h / 2)]:
        if a - lower >= size * 1.4:
            rows.append((a + lower) / 2)
        lower = max(lower, b)
    return min(rows, key=abs, default=0)


def footprint(part, name, nets=None):
    """Without nets, emit the same geometry in the library's front view."""
    library = nets is None
    side = "F" if library else part.get("side", "F")
    back = side == "B"
    y_sign = -1 if back else 1
    # A local y-reflection and 180 degrees in KiCad implement the model's x-flip.
    angle = 0 if library else (180 if back else 0) - part.get("rot", 0)
    if library:
        yield f'(footprint "{name}" (version 20250513) (generator "bobtail") (layer "F.Cu")'
    else:
        yield (f'(footprint "Bobtail:{name}" (layer "{side}.Cu") '
               f'(at {xy(part["x"], part["y"])} {angle})')

    w, h = part["body"]
    mounting = name == "M3"
    properties = {"Reference": "REF**", "Value": name} if library else {
        "Reference": part["ref"], "Value": part["value"],
        "MPN": part.get("mpn"), "LCSC": part.get("lcsc"),
    }
    for key, value in properties.items():
        if not value:
            continue
        ref = key == "Reference"
        size = min(1, h * 0.65, w * 0.9 / len(value)) if ref else 1
        y = y_sign * reference_row(part, size) if ref else 0
        mirror = "(justify mirror)" if back else ""
        hide = "" if ref and not mounting else "(hide yes)"
        yield (f'(property "{key}" {quote(value)} (at 0 {y:.6f} 0) (layer "{side}.Fab") {hide} '
               f'(effects (font (size {xy(size, size)}) (thickness {size * 0.16:.6f})) {mirror}))')
    if mounting:
        yield "(attr through_hole exclude_from_pos_files exclude_from_bom)"
    else:
        tht = any(p.get("drill") and p["id"] for p in part["pads"])
        yield "(attr through_hole)" if tht else "(attr smd)"
        yield (f'(fp_rect (start {xy(-w/2, -h/2)}) (end {xy(w/2, h/2)}) '
               f'(stroke (width 0.05) (type default)) (fill no) (layer "{side}.Fab"))')

    for p in part["pads"]:
        drill = p.get("drill")
        shape = p.get("shape", "rect")
        params = []
        if drill:
            kind = "thru_hole" if p["id"] else "np_thru_hole"
            layers = '"*.Cu" "*.Mask"'
            if p.get("slot"):
                slot = (p["slot"], drill) if p["w"] > p["h"] else (drill, p["slot"])
                params.append(f'(drill oval {xy(*slot)})')
            else:
                params.append(f'(drill {drill})')
        else:
            kind = "smd"
            layers = f'"{side}.Cu" "{side}.Mask"'
            if (part["ref"].startswith(("U", "Q")) and
                    (p.get("label", "").split("/")[-1] in ("EP", "PAD", "DAP", "EPAD") or
                     min(p["w"], p["h"]) >= 1.3 and p["x"] == p["y"] == 0)):
                yield from apertures(p, y_sign, angle, side)
            else:
                layers += f' "{side}.Paste"'
        if shape == "roundrect":
            params.append("(roundrect_rratio 0.2)")
        if not library:
            if p.get("net"):
                params.append(f'(net {nets[p["net"]]} {quote(p["net"])})')
            if p.get("label"):
                params.append(f'(pinfunction {quote(p["label"])})')
        yield (f'(pad {quote(p["id"])} {kind} {shape} (at {xy(p["x"], p["y"] * y_sign)} {angle}) '
               f'(size {xy(p["w"], p["h"])}) (layers {layers}) {" ".join(params)})')
    yield ")"


def components(parts, nets, library):
    """Resolve names by actual geometry, so (for example) R0402 != C0402."""
    library.mkdir(exist_ok=True)
    geometries = {}
    for part in parts:
        base = re.sub(r'[^\w+.-]', '_', part["footprint"]).strip('_')
        name = base
        n = 1
        while True:
            geometry = "\n".join(footprint(part, name)) + "\n"
            if name not in geometries:
                geometries[name] = geometry
                (library / f"{name}.kicad_mod").write_text(geometry, encoding="utf-8")
                break
            if geometries[name] == geometry:
                break
            n += 1
            name = f"{base}_{n}"
        yield from footprint(part, name, nets)


def polygon(points):
    return "(polygon (pts " + " ".join(f"(xy {xy(x, y)})" for x, y in points) + "))"


def keepouts(parts):
    for x, y in MOUNTS:
        for side in "FB":
            yield (f'(gr_circle (center {x} {y}) (end {x + 3.2} {y}) '
                   f'(stroke (width 0.15) (type default)) (fill no) (layer "{side}.SilkS"))')
        points = [(x + 3.3 * math.cos(a * math.pi / 32), y + 3.3 * math.sin(a * math.pi / 32))
                  for a in range(64)]
        yield ('(zone (net 0) (net_name "") (layers "*.Cu") (hatch edge 0.5) '
               '(connect_pads (clearance 0.1)) (min_thickness 0.1) '
               '(keepout (tracks not_allowed) (vias not_allowed) (pads allowed) '
               f'(copperpour not_allowed) (footprints allowed)) {polygon(points)})')
    # 105450-0101-SD: no top copper under the front of the receptacle.
    for p in parts:
        if p["mpn"] == "1054500101":
            x = p["x"]
            top, bottom = (0, 5.65) if p["rot"] == 180 else (74.35, 80)
            points = [(x - 3.5, top), (x + 3.5, top), (x + 3.5, bottom), (x - 3.5, bottom)]
            yield ('(zone (net 0) (net_name "") (layer "F.Cu") (hatch edge 0.5) '
                   '(connect_pads (clearance 0.1)) (min_thickness 0.1) '
                   '(keepout (tracks not_allowed) (vias not_allowed) (pads not_allowed) '
                   f'(copperpour not_allowed) (footprints allowed)) {polygon(points)})')


def copper(routes, nets):
    for track in routes["tracks"]:
        for a, b in pairwise(track["points"]):
            yield (f'(segment (start {xy(*a)}) (end {xy(*b)}) (width {track["width"]}) '
                   f'(layer "{LAYERS[track["layer"]]}") (net {nets[track["net"]]}))')
    for via in routes["vias"]:
        yield (f'(via (at {xy(via["x"], via["y"])}) (size {via["size"]}) (drill {via["drill"]}) '
               f'(layers "F.Cu" "B.Cu") (net {nets[via["net"]]}))')
    planes = [{
        "net": "GND", "layer": i, "priority": 0, "clearance": 0.5 if i in (0, 3) else 0.15,
        "points": [(0.35, 0.35), (99.65, 0.35), (99.65, 79.65), (0.35, 79.65)]
    } for i in range(4)]
    for z in planes + routes.get("zones", []):
        yield (f'(zone (net {nets[z["net"]]}) (net_name {quote(z["net"])}) '
               f'(layer "{LAYERS[z["layer"]]}") (hatch edge 0.5) (priority {z["priority"]}) '
               f'(connect_pads yes (clearance {z.get("clearance", 0.15)})) (min_thickness 0.1) '
               '(fill yes (thermal_gap 0.25) (thermal_bridge_width 0.25) (island_removal_mode 0)) '
               f'{polygon(z["points"])})')


def board(parts, routes, library):
    yield Path(__file__).with_name("pcb_header.kicad").read_text(encoding="utf-8")
    net_names = {p["net"] for part in parts for p in part["pads"] if p["net"]}
    nets = {n: i for i, n in enumerate(sorted(net_names), 1)}
    yield '(net 0 "")'
    for net, index in nets.items():
        yield f"(net {index} {quote(net)})"
    holes = [{
        "ref": f"H{i}", "value": "M3", "x": x, "y": y, "body": [6.6, 6.6], "footprint": "M3",
        "pads": [{"id": "", "x": 0, "y": 0, "w": 3.2, "h": 3.2, "drill": 3.2, "shape": "circle"}]
    } for i, (x, y) in enumerate(MOUNTS, 1)]
    yield from components(parts + holes, nets, library)
    yield from keepouts(parts)
    yield silk(parts)
    yield from copper(routes, nets)
    yield ")"


def cli(directory, *args):
    subprocess.run([KICAD, "pcb", *args, directory / "Bobtail.kicad_pcb"], check=True)


def fabricate(directory):
    layers = LAYERS + ["F.Mask", "B.Mask", "F.Paste", "B.Paste", "F.SilkS", "B.SilkS", "Edge.Cuts"]
    cli(directory, "export", "pos", "--format", "csv", "--units", "mm", "--use-drill-file-origin",
        "-o", directory / "Bobtail-pos.csv")
    with tempfile.TemporaryDirectory(dir=BUILD) as folder:
        cli(directory, "export", "gerbers", "--layers", ",".join(layers), "--subtract-soldermask",
            "--use-drill-file-origin", "-o", folder)
        cli(directory, "export", "drill", "--drill-origin", "plot", "--excellon-oval-format", "route",
            "--excellon-separate-th", "-o", folder)
        plots = sorted(Path(folder).iterdir())
        with zipfile.ZipFile(directory / "Bobtail-fab.zip", "w", zipfile.ZIP_DEFLATED) as archive:
            for path in plots:
                archive.write(path, path.name)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fabricate", action="store_true")
    parser.add_argument("--out", type=Path, default=PROJECT)
    parser.add_argument("--parts", type=Path, default=BUILD / "parts.json")
    parser.add_argument("--routes", type=Path, default=BUILD / "routes.json")
    args = parser.parse_args()
    directory = args.out.resolve()
    if directory != PROJECT:
        directory.mkdir(parents=True, exist_ok=True)
        for file in ("Bobtail.kicad_pro", "Bobtail.kicad_dru", "fp-lib-table"):
            shutil.copyfile(PROJECT / file, directory / file)
    parts = json.loads(args.parts.read_text(encoding="utf-8"))
    if args.routes.exists():
        routes = json.loads(args.routes.read_text(encoding="utf-8"))
    elif args.fabricate:
        parser.error("Fabrication requires a routed board")
    else:
        print("Placement only, no route data")
        routes = {"tracks": [], "vias": []}
    pcb = directory / "Bobtail.kicad_pcb"
    drc = directory / "drc.json"
    pcb.write_text("\n".join(board(parts, routes, directory / "Bobtail.pretty")) + "\n", encoding="utf-8")
    cli(directory, "drc", "--refill-zones", "--save-board", "--all-track-errors", "--format", "json", "-o", drc)
    report = json.loads(drc.read_text(encoding="utf-8"))
    print(Counter((v["severity"], v["type"]) for v in report["violations"]))
    errors = sum(v["severity"] == "error" for v in report["violations"])
    opens = len(report["unconnected_items"])
    print(f"{errors} DRC errors, {opens} unconnected")
    if errors or opens:
        raise SystemExit(1)
    if args.fabricate:
        fabricate(directory)


if __name__ == "__main__":
    main()
