"""Merge fixed USB + power copper and route the other connections as a forest.

Run after generating flat.json, diff.json and power.json. Requires Python 3.10+,
Shapely 2 and a C++17 compiler. All coordinates in the interchange files are mm.
"""
import argparse
import json
import math
import os
from pathlib import Path
import shutil
import subprocess
from collections import defaultdict

from shapely import LineString, Point, STRtree, box


BUILD = Path("build")


def build_router():
    cpp = Path("tools/router.cpp")
    exe = (BUILD / ("router.exe" if os.name == "nt" else "router")).absolute()
    if not exe.exists() or cpp.stat().st_mtime_ns > exe.stat().st_mtime_ns:
        if os.name == "nt" and not shutil.which("g++"):
            setup = ""
            if not shutil.which("cl"):
                install = Path(os.environ["ProgramFiles"]) / "Microsoft Visual Studio"
                env = max(install.glob("*/*/VC/Auxiliary/Build/vcvars64.bat"))
                setup = f'call "{env}" >nul && '
            subprocess.run(
                f'{setup}cl /nologo /EHsc /O2 /std:c++17 /Fo:build/router.obj /Fe:build/router.exe {cpp}',
                shell=True, check=True,
            )
        else:
            subprocess.run(["g++", "-std=c++17", "-O3", str(cpp), "-o", str(exe)], check=True)
    return exe


def capsule(x, y, w, h):
    a, b = max(w - h, 0) / 2, max(h - w, 0) / 2
    axis = LineString([(x-a, y-b), (x+a, y+b)]) if a or b else Point(x, y)
    return axis.buffer(min(w, h) / 2)


def breakout(pads, copper):
    """Local escapes where the residual channel is narrower than one grid step."""
    terminals = {(p["ref"], str(p["id"])): p for p in pads}
    cc = terminals["J150", "A5"]
    buck_enable = terminals["U450", "16"]
    port_power = terminals["U550", "2"]
    # Between B8 and the RX1 lane, CC1 has a single via landing. Its drill
    # must clear both connector rows and the In2 return under RX1.
    copper["vias"].extend([
        dict(net=cc["net"], x=46.93, y=6.89, size=.40, drill=.20),
        dict(net=buck_enable["net"], x=28.6, y=11.1, size=.40, drill=.20),
    ])
    copper["tracks"].extend([
        dict(net=cc["net"], layer=0, width=.10, points=[
            [cc["x"], cc["y"]], [47, 6.96], [46.93, 6.89],
        ]),
        dict(net=cc["net"], layer=2, width=.10, points=[
            [46.93, 6.89], [46.93, 6.63], [46.6, 6.3],
        ]),
        dict(net=terminals["J150", "B9"]["net"], layer=0, width=.10, points=[
            [47.25, 6.24], [47.25, 6.62], [47.5, 6.87], [47.5, 7.54],
        ]),
        dict(net=buck_enable["net"], layer=3, width=.10, points=[
            [28.6, 11.1], [28.8, 11.1], [29.6, 11.9], [29.69, 11.9],
        ]),
        # The corridor between the MCU leads and its bypass capacitors is
        # 0.39 mm, leaving less than 0.1 mm of freedom for a 0.1 mm trace.
        dict(net=port_power["net"], layer=3, width=.10, points=[
            [port_power["x"], port_power["y"]], [39, 43.8], [38.85, 43.65], [36, 43.65],
        ]),
    ])


def write_input(path, pads, usb, power):
    # Remap F/B/In2 to 0/1/2 internally. In1 is reserved entirely for GND.
    nets = {"GND": 1}
    fixed = defaultdict(list)
    indexed = defaultdict(list)
    type_c = defaultdict(list)
    with path.open("w", encoding="utf-8") as out:
        def line(*fields):
            print(*fields, file=out)

        for pad in pads:
            name, x, y, w, h = (pad[k] for k in ("net", "x", "y", "w", "h"))
            net = nets.setdefault(name, len(nets)+1) if name else -1
            drill = pad.get("drill", 0)
            slot = pad.get("slot", drill)
            rounded = pad.get("shape") in ("circle", "oval")
            layers = 7 if drill else (1 if pad["side"] == "F" else 2)
            line("P", net, layers, x, y, w, h, int(rounded), drill, slot, int(bool(pad["id"])))
            if pad["id"] in {"SH1", "SH2", "SH3", "SH4"} and pad.get("label") == "SHIELD":
                type_c[pad["ref"]].append((x, y))
            if name:
                geom = capsule(x, y, w, h) if rounded else box(x-w/2, y-h/2, x+w/2, y+h/2)
                if pad.get("shape") == "roundrect":
                    radius = .2*min(w, h)
                    geom = geom.buffer(-radius).buffer(radius)
                pin = f'{pad["ref"]}.{pad["id"]}'
                fixed[name].append((geom, layers, pin, [x, y, w, h]))

        # Front copper / drill exclusion under the USB-C receptacle tongue.
        for points in type_c.values():
            cx, cy = (sum(axis)/len(axis) for axis in zip(*points))
            line("K", cx-3.5, 0 if cy<40 else 74.35, cx+3.5, 5.65 if cy<40 else 80)

        for group in (usb, power):
            for via in group["vias"]:
                name, x, y, size, drill = (via[k] for k in ("net", "x", "y", "size", "drill"))
                line("V", nets[name], x, y, size, drill, int(group is usb))
                fixed[name].append((Point(x, y).buffer(size/2), 7, "", [x, y, size, size]))
            for track in group["tracks"]:
                name, width, layer, pts = (track[k] for k in ("net", "width", "layer", "points"))
                mask = {0: 1, 3: 2, 2: 4}[layer]
                for a, b in zip(pts, pts[1:]):
                    pair_class = (2 if "_D_" in name else 1) if group is usb else 0
                    line("T", nets[name], mask, *a, *b, width, pair_class)
                center = LineString(pts)
                fixed[name].append((center.buffer(width/2), mask, "", center))

        # A partial fanout or supply trunk doesn't imply the whole net is done.
        # Merge only physically touching copper on common layers, per net.
        for name, items in fixed.items():
            groups = list(range(len(items)))
            def root(i):
                while groups[i] != i:
                    groups[i] = groups[groups[i]]
                    i = groups[i]
                return i
            geoms = [entry[0] for entry in items]
            row, col = STRtree(geoms).query(geoms, predicate="intersects")
            for i, j in zip(row, col):
                if i < j and items[i][1] & items[j][1]:
                    groups[root(int(j))] = root(int(i))
            for i, item in enumerate(items):
                indexed[name, root(i)].append(item)

        for (name, _), group in indexed.items():
            pins = [pin for _, _, pin, _ in group if pin]
            line("I", nets[name], "+".join(pins) or "_", int(any(t[1] == 7 for t in group)))
            for _, mask, pin, shape in group:
                if isinstance(shape, LineString):
                    count = max(1, math.ceil(shape.length / 0.3))
                    for i in range(count+1):
                        pos = shape.interpolate(i/count, normalized=True)
                        line("A", mask, pos.x, pos.y, 0.1, 0.1)
                else:
                    line("A", mask, *shape)
        for name, net in nets.items():
            line("N", net, name)
    return type_c


def expand_rails(pads, fixed_tracks, fixed_pairs, vias, signals, connectors):
    """Widen each supply branch and GND stub to the space that is actually free."""
    rails = {t["net"] for t in fixed_tracks} | {"GND", "V1V2", "V3V3", "V5", "VIN24", "GL_VBUS"}
    by_layer = {layer: [] for layer in (0, 2, 3)}
    for points in connectors.values():
        cx, cy = (sum(axis)/len(axis) for axis in zip(*points))
        keepout = box(cx-3.5, 0 if cy<40 else 74.35, cx+3.5, 5.65 if cy<40 else 80)
        by_layer[0].append((None, keepout, 0, False))
    for pad in pads:
        net, x, y, w, h = (pad[k] for k in ("net", "x", "y", "w", "h"))
        if pad.get("shape") in ("circle", "oval"):
            copper = capsule(x, y, w, h)
        else:
            copper = box(x-w/2, y-h/2, x+w/2, y+h/2)
        drill = pad.get("drill")
        if drill:
            slot = pad.get("slot", drill)
            hole = capsule(x, y, slot if w>h else drill, drill if w>h else slot)
            for shapes in by_layer.values():
                shapes.append((net, hole, .30 if pad["id"] else .20, False))
                shapes.append((net, copper, .10, False))
        else:
            by_layer[0 if pad["side"] == "F" else 3].append((net, copper, .10, False))
    for v in vias:
        for shapes in by_layer.values():
            shapes.append((v["net"], Point(v["x"], v["y"]), v["size"]/2+.1, False))
    for idx, track in enumerate(fixed_pairs + fixed_tracks + signals):
        net, layer, width, pts = (track[k] for k in ("net", "layer", "width", "points"))
        for start, end in zip(pts, pts[1:]):
            axis = LineString([start, end])
            if idx < len(fixed_pairs):
                # Preserve the return plane on In2 under bottom differential pairs.
                if layer == 3:
                    by_layer[2].append((net, axis, width/2+.5, False))
                by_layer[layer].append((net, axis, width/2+.5, False))
            else:
                by_layer[layer].append((net, axis, width/2+.10, net in rails and width == .10))
    trees = {layer: STRtree([s[1] for s in shapes]) for layer, shapes in by_layer.items()}
    clearance = {layer: max(s[2] for s in shapes) + .255 for layer, shapes in by_layer.items()}
    result = []
    for track in signals:
        net, layer, points = (track[k] for k in ("net", "layer", "points"))
        if net not in rails:
            result.append(track)
            continue
        run = None
        for start, end in zip(points, points[1:]):
            radius = min(.255, *(min(x, y, 100-x, 80-y)-.35 for x, y in (start, end)))
            segment = LineString([start, end])
            x1, y1, x2, y2 = segment.bounds
            margin = clearance[layer]
            for i in trees[layer].query(box(x1-margin, y1-margin, x2+margin, y2+margin)):
                other, geom, allowance, grows = by_layer[layer][i]
                if other == net:
                    continue
                available = segment.distance(geom) - allowance
                # Two variable-width tracks share any extra space equally.
                radius = min(radius, (available+.05)/2 if grows else available)
                if radius < .075:
                    break
            for x in (4, 96):
                for y in (4, 76):
                    radius = min(radius, segment.distance(Point(x, y))-3.3)
            width = max(.1, math.floor(40*(radius-.002)) / 20)
            if run is None or run["width"] != width:
                run = dict(net=net, layer=layer, width=width, points=[start])
                result.append(run)
            run["points"].append(end)
    return result


def snap_branches(traces, trunks):
    """Trim overlapping ends of branch traces back to the trunk centreline."""
    centerlines = defaultdict(list)
    for t in trunks:
        centerlines[t["net"], t["layer"]].append(LineString(t["points"]))
    for trace in traces:
        lines = centerlines[trace["net"], trace["layer"]]
        pts = trace["points"]
        for i, j in ((0, 1), (-1, -2)):
            endpoint = Point(pts[i])
            segment = LineString([pts[i], pts[j]])
            for line in lines:
                if endpoint.distance(line) > .071:
                    continue
                p = segment.intersection(line)
                if p.geom_type == "Point" and not p.is_empty and p.distance(endpoint) < .071:
                    pts[i] = (round(p.x, 6), round(p.y, 6))
                    break


def finish_signal_bends(tracks):
    """Hand-routed corners in the open channels between fixed fanouts."""
    paths = {
        "PD_SDA": ((29.7, 46.7), (28.2, 48.2), (28.2, 49.4)),
        "LED_A1": ((57.1, 69.7), (56.1, 68.7), (56.1, 65.0)),
        "C1_CC2T": ((16.4, 61.6), (15.3, 62.7), (15.3, 63.5), (15.2, 63.6), (15.1, 63.6)),
        "C2_ISO2": ((42.6, 66.4), (44.3, 66.4), (44.8, 66.9)),
    }
    for track in tracks:
        path = paths.get(track["net"])
        if not path:
            continue
        pts = track["points"]
        if path[0] in pts and path[-1] in pts:
            start = pts.index(path[0])
            end = pts.index(path[-1])
            if start < end:
                pts[start:end+1] = path


def split_junctions(tracks, vias):
    """Keep KiCad track vertices at exact tee junctions, without moving copper."""
    points = defaultdict(set)
    for t in tracks:
        points[t["net"], t["layer"]].update(map(tuple, t["points"]))
    for v in vias:
        for layer in (0, 2, 3):
            points[v["net"], layer].add((v["x"], v["y"]))
    for t in tracks:
        nodes = points[t["net"], t["layer"]]
        result = [t["points"][0]]
        for a, b in zip(t["points"], t["points"][1:]):
            x, y = a
            u, v = b[0]-x, b[1]-y
            length = u*u+v*v
            cuts = []
            if length > .01:
                for px, py in nodes:
                    proj = (px-x)*u + (py-y)*v
                    if 1e-8 < proj < length-1e-8 and abs((px-x)*v-(py-y)*u) < 1e-8:
                        cuts.append((proj, px, py))
            result.extend((px, py) for _, px, py in sorted(cuts))
            result.append(b)
        t["points"] = result


def route():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--pads", type=Path, default=BUILD / "flat.json")
    parser.add_argument("--usb", type=Path, default=BUILD / "diff.json")
    parser.add_argument("--power", type=Path, default=BUILD / "power.json")
    parser.add_argument("--out", type=Path, default=BUILD / "routes.json")
    parser.add_argument("--passes", type=int, default=30)
    parser.add_argument("--via-size", type=float, choices=(.4, .45), default=.45)
    args = parser.parse_args()
    exe = build_router()
    pads, usb, power = (json.loads(p.read_text(encoding="utf-8-sig"))
                        for p in (args.pads, args.usb, args.power))
    breakout(pads, power)
    inp = args.out.with_suffix(".in")
    routed = args.out.with_suffix(".txt")
    connectors = write_input(inp, pads, usb, power)
    subprocess.run([exe, inp, routed, str(args.passes), str(args.via_size)], check=True)
    signals = []
    vias = usb["vias"] + power["vias"]
    errors = []
    for line in routed.read_text().splitlines():
        kind, net, *data = line.split()
        if kind == "T":
            layer, width, *pts = map(float, data)
            signals.append(dict(net=net, layer=[0, 3, 2][int(layer)], width=width,
                                points=list(zip(pts[::2], pts[1::2]))))
        elif kind == "V":
            x, y, size, drill = map(float, data)
            vias.append(dict(net=net, x=x, y=y, size=size, drill=drill))
        elif kind == "E":
            errors.append(f"{net} {' '.join(data)}")
        else:
            raise ValueError(f"Unknown record: {line}")
    signals = expand_rails(pads, power["tracks"], usb["tracks"], vias, signals, connectors)
    snap_branches(signals, power["tracks"])
    finish_signal_bends(signals)
    tracks = usb["tracks"] + power["tracks"] + signals
    split_junctions(tracks, vias)
    output = dict(tracks=tracks, vias=vias)
    if "zones" in power:
        output["zones"] = power["zones"]
    args.out.write_text(json.dumps(output, separators=(",", ":")))
    print(f"{len(tracks)} tracks, {len(vias)} vias; {len(errors)} unresolved.")
    if errors:
        raise SystemExit("\n".join(errors))


if __name__ == "__main__":
    route()
