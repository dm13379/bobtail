"""Pre-route power conversion, distribution and thermal vias after the USB pairs.

Run from the repository root with Python 3, numpy, shapely and a C++17 compiler.
The output contains actual track widths and drilled vias, not idealised ratsnests.
"""
import ctypes as ct
from collections import defaultdict
import json
import math
import os
from pathlib import Path
import subprocess

import numpy as np
from shapely.geometry import LineString, Point


def load_search():
    source = Path("tools/pwrroute.cpp")
    binary = Path("build/pwrroute.dll" if os.name == "nt" else "build/pwrroute.so")
    if not binary.exists() or binary.stat().st_mtime < source.stat().st_mtime:
        if os.name == "nt":
            vswhere = Path(os.environ["ProgramFiles(x86)"]) / "Microsoft Visual Studio/Installer/vswhere.exe"
            vs = subprocess.check_output([vswhere, "-latest", "-products", "*", "-requires",
                "Microsoft.VisualStudio.Component.VC.Tools.x86.x64", "-property", "installationPath"],
                text=True).strip()
            vc = Path(vs) / "VC/Auxiliary/Build/vcvars64.bat"
            subprocess.run(f'cmd /d /s /c ""{vc}" >nul && cl /nologo /O2 /EHsc /std:c++17 /LD '
                f'{source} /Fo:build/pwrroute.obj /Fe:{binary}"', check=True)
        else:
            subprocess.run(["c++", "-std=c++17", "-O3", "-fPIC", "-shared", source, "-o", binary],
                           check=True)
    lib = ct.CDLL(str(binary.resolve()))
    lib.paint.argtypes = [ct.c_int] * 2 + [ct.c_float] * 5
    lib.paint.restype = lib.reset.restype = lib.extract.restype = None
    lib.viaSpace.restype = ct.c_float
    lib.solve.argtypes = [ct.c_void_p, ct.c_int, ct.c_int, ct.c_int] + [ct.c_float] * 4
    lib.extract.argtypes = [ct.c_void_p, ct.c_void_p]
    return lib


SCALE = 20
STRIDE = 100 * SCALE + 1
PLANE = STRIDE * (80 * SCALE + 1)
LAYERS = (0, 2, 3)
VIA_RADIUS = .225
MARGIN = .108
# 20 °C bulk copper, in mΩ mm. Via barrels use JLCPCB's nominal average 18 µm.
RHO = .01724
VIA_MOHM = RHO * 1.6 / (math.pi * .20 * .018)
# 0.20 mm filled and capped vias, 0.50 mm pitch. No single-via trunk transitions.
ARRAYS = {
    1: [(0, 0)],
    2: [(-.25, 0), (.25, 0)],
    3: [(-.25, .15), (.25, .15), (0, -.3)],
    4: [(x, y) for x in (-.25, .25) for y in (-.25, .25)],
    5: [(0, 0), (0, -.5), (0, .5), (-.5, 0), (.5, 0)],
    6: [(x, y) for x in (-.5, 0, .5) for y in (-.25, .25)],
}


def idx(x, y):
    return round(x * SCALE) + STRIDE * round(y * SCALE)


def xy(p):
    return (p % STRIDE / SCALE, p % PLANE // STRIDE / SCALE)


def pad_mask(p):
    return 7 if p.get("drill") else 1 if p["side"] == "F" else 4


def pad_seeds(p):
    return [idx(p["x"], p["y"]) + i * PLANE for i in range(3) if pad_mask(p) & (1 << i)]


def pin(p):
    return p["ref"] + "." + p["id"]


def mark_pad(p, net):
    x, y, w, h = (p[k] for k in ("x", "y", "w", "h"))
    other = p["net"] != net
    if other:
        mask = pad_mask(p)
        if p.get("shape") in ("oval", "circle"):
            r = min(w, h) / 2
            lib.paint(mask, 0, x-w/2+r, y-h/2+r, x+w/2-r, y+h/2-r, r+MARGIN)
        else:
            lib.paint(mask, 1, x-w/2, y-h/2, x+w/2, y+h/2, MARGIN)
        if p.get("drill"):
            lib.paint(8, 1, x-w/2, y-h/2, x+w/2, y+h/2, .41-VIA_RADIUS)
    if p.get("drill"):
        d = p["drill"]
        span = (p.get("slot", d) - d) / 2
        dx, dy = (span, 0) if w > h else (0, span)
        if other:
            lib.paint(7, 0, x-dx, y-dy, x+dx, y+dy, d/2 + .308)
        lib.paint(8, 0, x-dx, y-dy, x+dx, y+dy, d/2 + .56 - VIA_RADIUS)


def mark_via(v, net):
    x, y = v["x"], v["y"]
    if v["net"] != net:
        lib.paint(7, 0, x, y, x, y, max(v["size"]/2 + MARGIN, v["drill"]/2 + .208))
    lib.paint(8, 0, x, y, x, y, v["drill"]/2 + .31 - VIA_RADIUS)


def mark_track(t, net, usb=False):
    if t["net"] == net:
        return
    radius = t["width"] / 2
    mask = 8 if t["layer"] == 1 else 1 << LAYERS.index(t["layer"])
    for a, b in zip(t["points"], t["points"][1:]):
        lib.paint(mask, 0, *a, *b, radius + MARGIN)
        if usb and t["layer"] == 3:
            # Keep the underside's reference plane intact under SuperSpeed lines.
            lib.paint(2, 0, *a, *b, radius + .508)


class Routing:
    def __init__(self, pads, usb):
        self.pads = pads
        self.usb = usb
        self.tracks = []
        self.vias = []
        self.summary = []
        self.unrouted = []
        self.edges = defaultdict(dict)
        self.terminals = defaultdict(dict)
        self.net = None

    def select(self, net):
        if net == self.net:
            return
        self.net = net
        lib.reset()
        for x in (4, 96):
            for y in (4, 76):
                lib.paint(7, 0, x, y, x, y, 3.31)
        for p in self.pads:
            mark_pad(p, net)
            # The USB-A enable lands sit directly over the V5 trunk. Keep an
            # escape via free through all layers at these two signal pads.
            if pin(p) in ("U200.4", "U201.4"):
                lib.paint(7, 0, p["x"], p["y"], p["x"], p["y"], .35)
            if pin(p) in ("J250.B5", "J300.B5"):
                lib.paint(7, 0, p["x"], p["y"]+.2, p["x"], p["y"]+.2, .315)
        connectors = {p["ref"] for p in self.pads}
        for ref in ("J150", "J250", "J300"):
            if ref in connectors:
                lands = [p["x"] for p in self.pads if p["ref"] == ref]
                x = (min(lands) + max(lands)) / 2
                y = 0 if ref == "J150" else 74.37
                lib.paint(1, 1, x-3.5, y, x+3.5, y+5.63, MARGIN)
        for t in self.usb["tracks"]:
            mark_track(t, net, True)
        for t in self.tracks:
            mark_track(t, net)
        for v in self.usb["vias"] + self.vias:
            mark_via(v, net)

    def via(self, x, y):
        v = dict(net=self.net, x=round(x, 4), y=round(y, 4), size=.45, drill=.20)
        self.vias.append(v)
        mark_via(v, self.net)

    def thermal(self):
        self.select("GND")
        for p in self.pads:
            if p["net"] != "GND" or p.get("drill"):
                continue
            if p["ref"].startswith("C") and 350 <= int(p["ref"][1:]) < 490:
                # Stitch the decoupler's own ground terminal to the L2 plane.
                q = idx(p["x"], p["y"])
                if lib.viaSpace(q) >= VIA_RADIUS:
                    self.via(*xy(q))
                continue
            if not p["ref"].startswith("U"):
                continue
            # Thermal pads and the PGND bars of the two TPS55289 converters.
            if min(p["w"], p["h"]) < 1 and pin(p) not in ("U350.9", "U400.9"):
                continue
            def row(centre, extent):
                n = max(1, math.ceil((extent - .45) / 1.5) + 1)
                return np.linspace(centre-(extent-.45)/2, centre+(extent-.45)/2, n) if n > 1 else [centre]
            count = 0
            for x in row(p["x"], p["w"]):
                for y in row(p["y"], p["h"]):
                    q = idx(x, y)
                    if lib.viaSpace(q) >= VIA_RADIUS:
                        self.via(*xy(q))
                        count += 1
            self.summary.append(dict(thermal=pin(p), vias=count))

    def converter(self, rail, cap):
        pads = {pin(p): p for p in self.pads}
        if rail not in pads:
            return
        p = pads[rail]
        self.select(p["net"])
        # The TPS55289 has 3.4 mm long VIN, PGND and VOUT lands. Pull VIN
        # and VOUT onto the reverse side directly above their ceramic banks.
        posts = []
        for offset in (-1.1, 0, 1.1):
            point = idx(p["x"], p["y"]+offset)
            if lib.viaSpace(point) >= VIA_RADIUS:
                self.via(*xy(point))
                posts.append(point+2*PLANE)
        self.summary.append(dict(thermal=rail, vias=len(posts)))
        for a, b in zip(posts, posts[1:]):
            self.segment(3, .95, xy(a), xy(b))
        if posts:
            self.connect(posts, pads[cap], 1.2, 0, 1., 0, "bypass")

    def segment(self, layer, width, a, b):
        self.tracks.append(dict(net=self.net, layer=layer, width=width, points=[a, b]))

    def clear_efuse(self):
        # Carry the full VIN24 width around the PGOOD/PGTH escape at U450.
        pgth = next(p for p in self.pads if pin(p) == "U450.15")
        x, y = xy(idx(pgth["x"]-.1, pgth["y"]))
        for t in self.tracks:
            if t["layer"] != 2 or t["net"] != "VIN24":
                continue
            a, b = t["points"]
            side = x + t["width"]/2 + .45
            if a[0] == b[0] and x < a[0] < side and b[1] < y < a[1]:
                shift = side - a[0]
                start = 2*y - b[1]
                t["points"] = [a, (a[0], round(start, 3)), (side, round(start-shift, 3)),
                               (side, round(b[1]+shift, 3)), b]

    def connect(self, seeds, pad, width, holes, inner, change, purpose="supply"):
        extent = 0
        if holes:
            extent = VIA_RADIUS + max(math.hypot(*p) for p in ARRAYS[holes])
        a = np.asarray(seeds, dtype=np.int32)
        n = lib.solve(a.ctypes.data, len(a), idx(pad["x"], pad["y"]), pad_mask(pad),
                      width, extent, inner, change)
        if not n:
            self.unrouted.append(dict(net=self.net, pin=pin(pad)))
            return []
        pos = np.empty(n, dtype=np.int32)
        room = np.empty(n, dtype=np.float32)
        lib.extract(pos.ctypes.data, room.ctypes.data)
        positions = pos.tolist()
        # A tap inside an existing straight segment needs a matching vertex
        # in the native design as well as physically touching copper.
        layer = LAYERS[positions[-1] // PLANE]
        x, y = xy(positions[-1])
        for t in self.tracks:
            if t["net"] != self.net or t["layer"] != layer:
                continue
            a0, b0 = t["points"]
            if (x, y) in (tuple(a0), tuple(b0)):
                continue
            if abs(math.dist(a0, (x, y)) + math.dist(b0, (x, y)) - math.dist(a0, b0)) < 1e-8:
                t["points"][1] = (x, y)
                self.segment(layer, t["width"], (x, y), b0)
                break
        start = len(self.tracks)
        before = len(self.vias)
        levels = sorted({.10, .12, .15, .20, .25, .30, .40, .50, .60, .75, .90, 1., 1.2,
                         1.5, 1.8, 2., 2.4, 3., 3.6, 4., 4.5, 5., width, 2*width}, reverse=True)
        previous = None
        resistance = 0.
        for i, (u, v) in enumerate(zip(positions, positions[1:])):
            a, b = xy(u), xy(v)
            layer = LAYERS[u // PLANE]
            if u // PLANE != v // PLANE:
                for dx, dy in ARRAYS[holes]:
                    self.via(a[0]+dx, a[1]+dy)
                    if holes > 1 and (dx or dy) and (i == 0 or i == n-2):
                        side = layer if i == 0 else LAYERS[v // PLANE]
                        self.segment(side, .45, a, (a[0]+dx, a[1]+dy))
                if purpose == "supply":
                    self.edges[self.net][u] = v, VIA_MOHM / holes
                resistance += VIA_MOHM / holes
                previous = None
                continue
            cap = min(room[i], room[i+1], width * (2 if layer == 2 else 1))
            w = next(w for w in levels if w <= cap)
            increment = RHO * math.dist(a, b) / (w * (.0152 if layer == 2 else .035))
            resistance += increment
            if purpose == "supply":
                self.edges[self.net][u] = v, increment
            key = (v-u, layer, w)
            if key == previous:
                self.tracks[-1]["points"][1] = b
            else:
                self.segment(layer, w, a, b)
            previous = key
        lengths = [(math.dist(*t["points"]), t["width"], t["layer"]) for t in self.tracks[start:]]
        if lengths:
            self.summary.append(dict(net=self.net, terminal=pin(pad), vias=len(self.vias)-before,
                purpose=purpose,
                length_mm=round(sum(l for l, _, _ in lengths), 2),
                min_width_mm=min(w for _, w, _ in lengths),
                max_width_mm=max(w for _, w, _ in lengths), copper_mohm=round(resistance, 2)))
        return positions

    def tree(self, net, groups, inner=1.5, change=5):
        """Build from the source outwards, never feed a trunk through a sense branch."""
        self.select(net)
        todo = [p for p in self.pads if p["net"] == net]
        if not todo:
            return
        tree = []
        reached = []
        for match, width, holes in groups:
            targets = [p for p in todo if match(p)]
            while targets:
                if reached:
                    pad = min(targets, key=lambda p: min(
                        (p["x"]-q["x"])**2+(p["y"]-q["y"])**2 for q in reached))
                else:
                    pad = targets[0]
                targets.remove(pad)
                todo.remove(pad)
                if tree:
                    path = self.connect(tree, pad, width, holes, inner, change)
                    if not path:
                        continue
                    for point in pad_seeds(pad):
                        if point != path[0]:
                            self.edges[net][point] = path[0], 0.
                    tree.extend(path)
                self.terminals[net][pin(pad)] = pad_seeds(pad)[0]
                tree.extend(pad_seeds(pad))
                reached.append(pad)

    def sense(self, net, shunt, dest):
        pads = {pin(p): p for p in self.pads if p["net"] == net}
        if shunt not in pads or dest not in pads:
            return
        self.net = None
        self.select(net)
        # A Kelvin pick-off must terminate on its own shunt land. Fence off the
        # supply tree except for the approach directly at the shunt terminal.
        p = pads[shunt]
        contact = Point(p["x"], p["y"])
        for t in self.tracks:
            if t["net"] != net:
                continue
            cut = contact.buffer((t["width"] + min(p["w"], p["h"])) / 2)
            line = LineString(t["points"]).difference(cut)
            for segment in getattr(line, "geoms", [line]):
                mark_track({**t, "points": list(segment.coords)}, None)
        for v in self.vias:
            if v["net"] == net and contact.distance(Point(v["x"], v["y"])) > .6:
                mark_via(v, None)
        for k, pad in pads.items():
            if k not in (shunt, dest):
                mark_pad(pad, None)
        self.connect(pad_seeds(p), pads[dest], .14, 1, 1.4, 3, "sense")

    def drops(self, net, source, loads):
        """Sum currents on shared tree sections before computing terminal losses."""
        terminals = self.terminals[net]
        if not any(k.startswith(source + ".") for k in terminals):
            return []
        paths = {}
        amps = defaultdict(float)
        for ref, current in loads.items():
            pins = {k: v for k, v in terminals.items() if k.startswith(ref + ".")}
            for k, u in pins.items():
                paths[k] = {}
                while u in self.edges[net]:
                    v, resistance = self.edges[net][u]
                    paths[k][u] = resistance
                    amps[u] += current / len(pins)
                    u = v
        return [dict(net=net, source=source, terminal=k,
                     copper_mohm=round(sum(path.values()), 2),
                     drop20_mV=round(sum(amps[p]*r for p, r in path.items()), 2))
                for k, path in paths.items()]

    def estimates(self):
        rail = self.drops("JACK24", "J450", {"Q450": 5.518})
        rail += self.drops("EF_IN", "Q450", {"U450": 5.518})
        rail += self.drops("VIN24", "U450", {"U350": 2.12, "U400": 2.12, "U451": 1.09,
                                             "U452": .092, "U453": .106})
        rail += self.drops("V1V2", "L452", {"U1": .688, "U2": .688})
        rail += self.drops("V5", "L451", {"U200": 1.505, "U201": 1.505, "U102": .65,
                                          "U252": .165, "U253": .165, "U302": .165, "U303": .165})
        usb = []
        for i, u, q in ((1, 350, 250), (2, 400, 300)):
            c, a = f"C{i}_", f"A{i}_"
            rail += self.drops(c+"VOUT", f"U{u}", {f"R{u}": 3.})
            rail += self.drops(c+"RAW", f"R{u}", {f"Q{q}": 3.})
            rail += self.drops(c+"SRC", f"Q{q}", {f"Q{q+1}": 3.})
            rail += self.drops(c+"ISENSE", f"Q{q+1}", {f"R{q}": 3.})
            rail += self.drops(c+"VBUS", f"R{q}", {f"J{q}": 3.})
            switch, shunt, jack = f"U{199+i}", f"R{201+i}", f"J{199+i}"
            rail += self.drops(a+"SW", switch, {shunt: 1.5})
            rail += self.drops(a+"VBUS", shunt, {jack: 1.5})
            legs = [[v["drop20_mV"] for v in rail if v["net"] == net and v["terminal"].startswith(ref+".")]
                    for net, ref in [("V5", switch), (a+"SW", shunt), (a+"VBUS", jack)]]
            if all(legs):
                mv = sum(max(leg) for leg in legs)
                warm = mv * (1 + .00393 * (70 - 20))
                usb.append(dict(port=jack, copper20_mV=round(mv, 1),
                    copper70_mV=round(warm, 1), VBUS_min_estimate_V=round(5.-(warm+1.5*(35+10.1))/1000, 3)))
        return dict(branches=self.summary, unrouted=self.unrouted, supply_paths=rail, usb_a=usb)


def ref(*refs):
    return lambda p: p["ref"] in refs


def any_pin(p):
    return True


def route(r):
    r.thermal()
    for u in (350, 400):
        r.converter(f"U{u}.7", f"C{u+10}.1")
        r.converter(f"U{u}.11", f"C{u+14}.1")
    for port in ("C1_", "C2_"):
        for suffix in ("FSW", "BOOT1", "BOOT2"):
            r.tree(port+suffix, [(any_pin, .12 if suffix == "FSW" else .18, 0)])
        for suffix in ("ISP", "ISN"):
            r.tree(port+suffix, [(any_pin, .12, 1)])
    for sw, width in (("SW5V", 1.8), ("SW12", .9), ("SW33", .6),
                      ("C1_SW1", 1.2), ("C1_SW2", 1.2), ("C2_SW1", 1.2), ("C2_SW2", 1.2)):
        r.tree(sw, [(lambda p: p["ref"].startswith(("L", "U")), width, 0), (any_pin, .25, 0)])
    for net, start, end in (("JACK24", "J450", "Q450"), ("EF_IN", "Q450", "U450")):
        r.tree(net, [(ref(start), 2.5, 6), (ref(end), 2.5, 6), (any_pin, .8, 2)])
    for i, u, q in ((1, 350, 250), (2, 400, 300)):
        c = f"C{i}_"
        r.tree(c+"VOUT", [(ref(f"U{u}"), 1.3, 3), (ref(f"R{u}"), 1.3, 3),
                           (lambda p: p["ref"].startswith("C"), .9, 2)])
        for suffix, start, end in (("RAW", f"R{u}", f"Q{q}"), ("SRC", f"Q{q}", f"Q{q+1}"),
                                  ("ISENSE", f"Q{q+1}", f"R{q}")):
            r.tree(c+suffix, [(ref(start), 1.3, 3), (ref(end), 1.3, 3)])
        r.tree(c+"VBUS", [(ref(f"R{q}"), 1.2, 3),
                           (lambda p: pin(p) == f"J{q}.A4", 1.2, 3),
                           (ref(f"J{q}"), .7, 1),
                           (lambda p: p["ref"].startswith(("C", "D")), .60, 2)])
    for i, u in ((1, 200), (2, 201)):
        r.tree(f"A{i}_SW", [(ref(f"U{u}"), .95, 2), (ref(f"R{u+2}"), .95, 2),
                            (lambda p: p["ref"].startswith("C"), .5, 1)])
        r.tree(f"A{i}_VBUS", [(ref(f"R{u+2}"), .95, 2), (ref(f"J{u}"), .95, 2),
                              (lambda p: p["ref"].startswith(("C", "D")), .5, 1)])
    r.tree("VIN24", [(ref("U450"), 2.5, 6), (ref("U350", "U400"), 2., 5),
                     (ref("U451"), .9, 2), (ref("U452", "U453"), .6, 1),
                     (lambda p: p["ref"].startswith(("C", "D")), .6, 1)], inner=.85)
    r.tree("V5", [(ref("L451"), 1.6, 4), (ref("U200", "U201"), 1.6, 4),
                  (ref("U252", "U253", "U302", "U303"), .45, 1),
                  (lambda p: p["ref"].startswith("C") and int(p["ref"][1:]) >= 450, .9, 2)],
           inner=.8)
    r.tree("V1V2", [(ref("L452"), 1., 2),
                    (lambda p: pin(p) in ("U1.5", "U2.49"), .8, 1),
                    (lambda p: p["ref"].startswith("C") and int(p["ref"][1:]) >= 450, .6, 1)],
           inner=.9)
    r.tree("V3V3", [(ref("L453"), .65, 1),
                    (lambda p: p["ref"].startswith("C") and int(p["ref"][1:]) >= 450, .45, 1)])
    for i, u, q in ((1, 350, 250), (2, 400, 300)):
        r.sense(f"C{i}_VOUT", f"R{u}.1", f"R{u+6}.2")
        r.sense(f"C{i}_RAW", f"R{u}.2", f"R{u+7}.2")
        r.sense(f"C{i}_ISENSE", f"R{q}.1", f"U{q}.9")
        r.sense(f"C{i}_VBUS", f"R{q}.2", f"U{q}.8")
        r.sense(f"A{i}_SW", f"R{201+i}.1", f"U{201+i}.4")
        r.sense(f"A{i}_VBUS", f"R{201+i}.2", f"U{201+i}.5")
    # Give the SD power switch a dedicated feed. Taking its 650 mA from the
    # distant USB-A branches consumes the reader's voltage headroom.
    r.tree("V5", [(ref("L451"), .8, 1), (ref("U102"), .8, 1)], inner=1.)
    r.clear_efuse()


if __name__ == "__main__":
    lib = load_search()
    board = Routing(json.loads(Path("build/flat.json").read_text(encoding="utf-8")),
                    json.loads(Path("build/diff.json").read_text(encoding="utf-8")))
    route(board)
    Path("build/power.json").write_text(json.dumps(dict(tracks=board.tracks, vias=board.vias)),
                                        encoding="utf-8")
    Path("build/power-report.json").write_text(json.dumps(board.estimates(), indent=2), encoding="utf-8")
    print(f"{len(board.tracks)} power segments, {len(board.vias)} vias")
    for problem in board.unrouted:
        print("Unresolved branch", problem)
    if board.unrouted:
        raise SystemExit(1)
