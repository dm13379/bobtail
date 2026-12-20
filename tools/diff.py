"""Route explicit USB paths on the top and bottom microstrip layers.

Run after "bun run parts". --propose prints candidate SuperSpeed polarity
changes for design review; it does not edit the source or production output.
"""
from __future__ import annotations

import argparse
import ctypes
from collections import defaultdict
from dataclasses import dataclass
import itertools
import json
import math
import os
from pathlib import Path
import re
import shutil
import subprocess

import numpy as np
from scipy.optimize import linear_sum_assignment
from scipy.spatial import cKDTree
from shapely import LineString, Point, STRtree, box

from diff_report import measure

BUILD = Path("build")
WIDTH = .215
NECK = .11
PITCH = .35


def compile_search():
    source = Path("tools/diff.cpp")
    lib = BUILD / ("diff.dll" if os.name == "nt" else "diff.so")
    if not lib.exists() or lib.stat().st_mtime_ns < source.stat().st_mtime_ns:
        if os.name == "nt" and not shutil.which("g++"):
            setup = ""
            if not shutil.which("cl"):
                folder = Path(os.environ["ProgramFiles"]) / "Microsoft Visual Studio"
                env = max(folder.glob("*/*/VC/Auxiliary/Build/vcvars64.bat"))
                setup = f'call "{env}" >nul && '
            subprocess.run(f"{setup}cl /nologo /EHsc /std:c++17 /O2 /LD /Fo:build/diff.obj /Fe:{lib} {source} /link /IMPLIB:build/diff.lib", shell=True, check=True)
        else:
            subprocess.run(["g++", "-std=c++17", "-O3", "-fPIC", "-shared", str(source), "-o", str(lib)], check=True)
    lane = ctypes.CDLL(str(lib.resolve())).lane
    double = np.ctypeslib.ndpointer(np.float64, flags="C_CONTIGUOUS")
    lane.argtypes = [double, ctypes.c_int, double, double, ctypes.c_int]
    return lane


def pad_obstacle(pad, num):
    x, y = pad["x"], pad["y"]
    w, h = pad["w"], pad["h"]
    mask = 3 if pad.get("drill") else 1 if pad["side"] == "F" else 2
    r = min(w, h) / 2 if pad.get("shape") in ("circle", "oval") else 0
    return [mask, num, x-w/2+r, y-h/2+r, x+w/2-r, y+h/2-r, r, 4 if mask==3 else 3 if r else 0]


def obstacles(pads, labels, parts):
    for p in pads:
        yield pad_obstacle(p, labels[p["net"]])
    for x, y in itertools.product((4, 96), (4, 76)):
        yield [3, -1, x, y, x, y, 3.3, 0]
    for part in parts:
        if part["mpn"] == "1054500101":
            x = part["x"]
            y = 0 if part["y"] < 40 else 74.37
            yield [1, -1, x-3.5, y, x+3.5, y+5.63, 0, 0]
    # Keep both supply escapes at the upstream end of hub 2 open.
    for pad in pads:
        if pad["ref"]=="U2" and pad["id"] in ("43","44"):
            x = pad["x"] - (.7 if pad["id"]=="43" else 1.05)
            y = pad["y"]
            yield [3, labels[pad["net"]], x,y,x,y,.20,0]
    # Stagger the host connector power and CC escapes around the USB 2.0
    # crossover. The mux supply also needs a via between the two common lanes.
    for x,y in [(47,15.55),(47.25,6.1),(44.75,6.1),(45.25,6.45),(47,6.90),
                (42.05,27.80),(38.75,60.35)]:
        yield [3,-1,x,y,x,y,.20,0]
    yield [2,-1,43.4,4.95,45.4,4.95,.08,0]

    yield [2,-1,46.7,3.55,49.05,5,.09,0]
    yield [2,-1,46.7,5.6,46.7,6.6,.20,0]
    yield [2,-1,46.70,6.60,47,6.90,.20,1]


@dataclass
class PathLeg:
    tracks: list
    vias: list
    samples: np.ndarray
    length: float
    narrow: float

    def geometry(self, code):
        for layer, width, points in self.tracks:
            for a, b in itertools.pairwise(points):
                yield [1 << layer, code, *a, *b, width/2, 1]
        for point in self.vias:
            yield [3, code, *point, *point, .225, 2]


def compress(path):
    tracks, vias = [], []
    length = narrow = 0.
    slope = None
    for a, b in itertools.pairwise(path.tolist()):
        if a[2] != b[2]:
            vias.append(a[:2])
            slope = None
            continue
        heading = (round(20*(b[0]-a[0])), round(20*(b[1]-a[1])))
        width = WIDTH if min(a[3], b[3]) >= .106 + WIDTH/2 else NECK
        dist = math.dist(a[:2], b[:2])
        length += dist
        if width == NECK:
            narrow += dist
        if not slope or tracks[-1][1] != width:
            tracks.append((int(a[2]), width, [a[:2], b[:2]]))
        elif slope == heading:
            tracks[-1][2][-1] = b[:2]
        else:
            tracks[-1][2].append(b[:2])
        slope = heading
    return PathLeg(tracks, vias, path[:, :3], length, narrow)


def center(a, b):
    return ((a[0]+b[0])/2, (a[1]+b[1])/2, a[2] & b[2])


def terminals(pads, links):
    groups = defaultdict(list)
    for i, p in enumerate(pads):
        if p["net"] and re.fullmatch(r"(HOST|C[12]|A[12]|SD|H12)_(TX|RX|D)[0-9_A-Z]*_[PN]", p["net"]):
            groups[p["net"]].append(i)
    for name in sorted({s[:-2] for s in groups}):
        if links and name.split("_")[0] not in links:
            continue
        pos, neg = groups[name+"_P"], groups[name+"_N"]
        if len(pos) != len(neg) or len(pos) < 2:
            raise ValueError(f"{name}: mismatched node counts {pos} / {neg}")
        def separation(i, j):
            a, b = pads[i], pads[j]
            return math.hypot(a["x"]-b["x"], a["y"]-b["y"]) + 80*(a["side"] != b["side"]) + 4*(a["ref"] != b["ref"])
        row, col = linear_sum_assignment([[separation(i, j) for j in neg] for i in pos])
        yield name, [(pos[r], neg[c]) for r, c in zip(row, col)]


def uncoupled(a, b):
    distances = cKDTree(b.samples).query(a.samples)[0]
    return a.length * np.count_nonzero(np.abs(distances-PITCH) > .018)/len(distances)


def score(a, b):
    mismatch = abs(a.length-b.length)
    return (a.length + b.length + a.narrow + b.narrow
            + (len(a.vias)+len(b.vias))*4 + abs(len(a.vias)-len(b.vias))*8
            + mismatch*2 + (uncoupled(a, b)+uncoupled(b, a))*.85
            + .12*sum(len(line)-2 for leg in (a, b) for _, _, line in leg.tracks))


def interpolate(tracks):
    samples = []
    for z, _, points in tracks:
        for a,b in itertools.pairwise(points):
            samples.append(np.linspace([*a,z],[*b,z],1+math.ceil(math.dist(a,b)/.05)))
    return np.vstack(samples)


class Copper:
    """Local tuning may add copper only inside free areas of the routed board."""
    def __init__(self, obstacles):
        bounds = [[], []]
        self.net = [[], []]
        for mask, net, x1, y1, x2, y2, r, kind in obstacles:
            if kind == 1 or ((x1==x2) != (y1==y2)):
                obj = LineString([(x1,y1),(x2,y2)])
            elif x1==x2:
                obj = Point(x1,y1)
            else:
                obj = box(x1,y1,x2,y2)
            if r:
                obj = obj.buffer(r, quad_segs=12)
            for layer in (0,1):
                if int(mask) & (1 << layer):
                    bounds[layer].append(obj)
                    self.net[layer].append(net)
        self.tree = [STRtree(objects) for objects in bounds]
        self.added = [[], []]

    def free(self, z, net, line):
        distance = .104 + WIDTH/2
        x1,y1,x2,y2 = line.bounds
        if x1<.5 or y1<.5 or x2>99.5 or y2>79.5:
            return False
        if any(segment.distance(line) < distance + WIDTH/2 for segment in self.added[z]):
            return False
        near = self.tree[z].query(line, predicate="dwithin", distance=distance)
        return all(self.net[z][index] == net for index in near)


def tune(legs, mates, net, copper, margin=.15, flat=.50):
    # A shallow 45° jog adds 2*(sqrt(2)-1)*height. Prefer already uncoupled
    # sections, leave the straightest part of each coupled run intact.
    deficit = sum(t.length for t in mates)-sum(t.length for t in legs)
    if deficit <= .1:
        return
    candidates = []
    mate = cKDTree(np.vstack([t.samples for t in mates]))
    for leg in legs:
        for z, width, points in leg.tracks:
            if width != WIDTH:
                continue
            for a,b in itertools.pairwise(points):
                length = math.dist(a,b)
                if length < 2*margin+flat+.2:
                    continue
                d = mate.query([(a[0]+b[0])/2,(a[1]+b[1])/2,z])[0]
                candidates.append((length + 2*(d>.44),leg,z,points,a,b))
    for _,leg,z,points,a,b in sorted(candidates,key=lambda row:-row[0]):
        length = math.dist(a,b)
        ux,uy = ((b[i]-a[i])/length for i in range(2))
        target = deficit/(2*(math.sqrt(2)-1))
        height = min(1.05, target, (length-flat-2*margin-.05)/2)
        while height > .1:
            footprint = 2*height+flat
            offset = length-footprint-2*margin
            found = False
            for u in np.linspace(margin,margin+offset,1+math.ceil(max(offset,0)/.25)):
                for sign in (-1,1):
                    extra = [[round(a[0]+ux*t-uy*w*sign,6), round(a[1]+uy*t+ux*w*sign,6)]
                             for t,w in [(u,0),(u+height,height),(u+height+flat,height),(u+footprint,0)]]
                    line = LineString(extra)
                    if not copper.free(z, net, line):
                        continue
                    if any(line.distance(LineString([c,d])) < WIDTH+.11 for layer,_,poly in leg.tracks if layer==z
                           for c,d in itertools.pairwise(poly) if a not in (c,d) and b not in (c,d)):
                        continue
                    where = points.index(b)
                    points[where:where] = extra
                    copper.added[z].append(line)
                    leg.length += line.length-footprint
                    leg.samples = interpolate(leg.tracks)
                    deficit -= line.length-footprint
                    if deficit <= .1:
                        return
                    if height == 1.05 and length > 5:
                        return tune(legs, mates, net, copper, margin, flat)
                    found = True
                    break
                if found:
                    break
            if found:
                break
            height -= .1
    if flat > .2:
        tune(legs, mates, net, copper, .04, .18)


def trim(legs):
    """Hand-fitted 45° launches where the AC land or mux sets the skew."""
    def replace(net, layer, points, exit_points=None):
        if net not in legs:
            return
        via = [points[-1]] if exit_points else []
        tracks = [(layer, WIDTH, points)]
        if exit_points:
            tracks.append((1-layer, WIDTH, [points[-1],*exit_points]))
        for i,leg in enumerate(legs[net]):
            if leg.tracks[0][2][0] == points[0] and leg.tracks[-1][2][-1] == tracks[-1][2][-1]:
                length = sum(LineString(line).length for _,_,line in tracks)
                legs[net][i] = PathLeg(tracks, via, interpolate(tracks), length, 0)
                return
        raise ValueError(f"Revisit manual launch after moving an endpoint on {net}")

    replace("HOST_TX1_N",0,[[46.5,9.75],[46.5,10.42],[46.78,10.70],[47.35,10.70]])
    replace("HOST_TX2_AC_P",0,[[45.8,12.55],[45.8,12.275],[44.325,10.8]],[[44.25,10.8]])
    replace("HOST_RX1_N",1,[[46.5,8.75],[46.65,8.9],[46.65,9.2],[48.05,10.6],
                          [48.05,12.8],[48.6,13.35]],[[48.2,13.35]])
    replace("HOST_RX1_P",1,[[47,8.75],[47,9.05],[47.106066,9.156066],[47.763604,9.156066],
                          [48.117157,9.509619],[48.117157,10.167157],[48.4,10.45],[48.4,10.6],
                          [48.775,10.975],[48.775,11.475],[48.4,11.85],[48.4,12.3],[48.65,12.55]],
                          [[48.25,12.95]])
    for port,x in [("C1",16),("C2",38)]:
        replace(port+"_TX2_AC_P",0,[[x+.75,62.65],[x+.75,62.9],[x+1.6,63.75],
                                  [x+1.6,64.6],[x+1.95,64.95]])
        replace(port+"_TX2_AC_N",0,[[x+.25,62.65],[x+.4,62.8],[x+.4,63.05],
                                  [x+1.25,63.9],[x+1.25,64.75],[x+1.05,64.95]])


class Router:
    def __init__(self, pads, parts, propose):
        self.pads = pads
        self.labels = {key: i for i, key in enumerate(dict.fromkeys(p["net"] for p in pads))}
        self.obs = np.array(list(obstacles(pads, self.labels, parts)), dtype=float)
        self.lane = compile_search()
        self.path = np.empty((40000, 4))
        self.legs = defaultdict(list)
        self.propose = propose
        self.swaps = []
        self.endpoints = [(p["x"], p["y"], int(obs[0])) for p, obs in zip(pads, self.obs)]

    def typec(self, name, pairs):
        # The opposed USB 2.0 rows at the Molex connector require a crossover.
        # Bridge D+ on F and D- on B. Filled vias at B6/B7 also feed the ESD.
        a = next(p for p in pairs if self.pads[p[0]]["id"] == "A6")
        b = next(p for p in pairs if self.pads[p[0]]["id"] == "B6")
        xp,yp = self.endpoints[b[0]][:2]
        sign = 1 if yp<40 else -1
        def coord(u,v):
            return [round(xp+(u+.25)*sign,3), round(yp+v*sign,3)]
        p = [(0,WIDTH,[coord(.5,1.30),coord(-.25,.55),coord(-.25,-.1)])]
        n = [(0,WIDTH,[coord(-.5,1.30),coord(-.40,1.20),coord(-.40,1.05)]),
             (1,WIDTH,[coord(-.4,1.05),coord(-.40,.85),coord(.25,.20)])]
        for net,tg,pin in [(name+"_P",p,b[0]),(name+"_N",n,b[1])]:
            holes = [tg[-1][2][-1]]
            if len(tg)>1:
                holes.append(tg[0][2][-1])
                self.endpoints[a[1]] = (*holes[1],2)
            leg = PathLeg(tg,holes,interpolate(tg),sum(LineString(t[2]).length for t in tg),0)
            self.obs = np.vstack((self.obs,list(leg.geometry(self.labels[net]))))
            self.endpoints[pin] = (*holes[0],2)
            self.legs[net].append(leg)
        return a,b

    def route(self, obs, start, end, net, mode, guide, margin=4.5):
        if guide:
            obs = np.vstack((obs, list(guide.geometry(-2 if mode == 1 else -3))))
        side = 0
        if mode == 1:
            a,b = guide.samples[0], guide.samples[min(12,len(guide.samples)-1)]
            side = np.sign((b[0]-a[0])*(start[1]-a[1])-(b[1]-a[1])*(start[0]-a[0]))
        args = np.array([*start, *end, mode, net[0], margin, net[1], side], dtype=float)
        n = self.lane(obs, len(obs), args, self.path, len(self.path))
        if n < 0:
            raise RuntimeError(f"Unable to store path from {start} to {end}")
        if n <= 1:
            return None
        return compress(self.path[:n][::-1].copy().round(6))

    def midpoint(self, pair):
        return center(*(self.endpoints[i] for i in pair))

    def solve(self, name, start, end):
        nets = [self.labels[name+p] for p in ("_P", "_N")]
        spine = self.route(self.obs, self.midpoint(start), self.midpoint(end), nets, 0, None)
        best = math.inf
        answer = None
        for margin in (4.5, 10):
            for flip in range(2 if self.propose and "_D" not in name else 1):
                dest = end[::-1] if flip else end
                obs = self.obs.copy()
                obs[list(dest), 1] = nets
                for first in (0, 1):
                    legs = [None, None]
                    for i in (first, 1-first, first):
                        guide = legs[1-i] or spine
                        mode = 2 if legs[1-i] else 1 if spine else 3
                        leg = self.route(obs, self.endpoints[start[i]], self.endpoints[dest[i]],
                                         [nets[i], nets[1-i]], mode, guide, margin)
                        if not leg:
                            break
                        legs[i] = leg
                        if all(legs):
                            penalty = score(*legs) + 2.5*flip
                            if penalty < best:
                                best = penalty
                                answer = dest, tuple(legs)
                    if answer and best < 2.12*math.dist(self.midpoint(start)[:2], self.midpoint(end)[:2])+.5:
                        return answer
            if answer:
                break
        return answer

    def group(self, name, pairs):
        # Start with the nearest two terminals, then extend the tree.
        def edge(a, b):
            return math.dist(self.midpoint(a)[:2], self.midpoint(b)[:2])
        initial = min(itertools.combinations(pairs, 2), key=lambda ab: edge(*ab))
        tree = [initial[0]]
        pending = set(pairs) - set(tree)
        while pending:
            start, end = min(itertools.product(tree, sorted(pending)), key=lambda ab: edge(*ab))
            answer = self.solve(name, start, end)
            if not answer:
                print(f"{name}: incomplete leg {start} -> {end}", flush=True)
                return False
            dest, legs = answer
            if dest != end:
                for i, j in zip(end, dest):
                    p = self.pads[i]
                    self.swaps.append([p["ref"], p["id"], p["net"], self.pads[j]["net"]])
                self.obs[list(end), 1] = self.obs[list(dest), 1]
            for net, leg in zip([name+"_P", name+"_N"], legs):
                self.legs[net].append(leg)
                self.obs = np.vstack((self.obs, list(leg.geometry(self.labels[net]))))
            pending.remove(end)
            tree.append(dest)
        return True

    def report(self):
        tracks, vias = [], []
        copper = Copper(self.obs)
        for net, legs in self.legs.items():
            mate = net[:-1]+("N" if net.endswith("P") else "P")
            tune(legs, self.legs[mate], self.labels[net], copper)
        if not self.propose:
            trim(self.legs)
        for net, legs in self.legs.items():
            for leg in legs:
                for layer, width, points in leg.tracks:
                    # The USB-A contacts exit on 2 mm pitch. Their first
                    # parallel section needs wider traces than the main run.
                    if net.startswith(("A1_TX","A1_RX","A2_TX","A2_RX")) and points[0][1]==67.35:
                        tracks.append(dict(net=net, layer=3*layer, width=.413, points=points[:2]))
                        tracks.append(dict(net=net, layer=3*layer, width=.386, points=points[1:]))
                    else:
                        tracks.append(dict(net=net, layer=3*layer, width=width, points=points))
                for x, y in leg.vias:
                    vias.append(dict(net=net, x=x, y=y, size=.45, drill=.20))
        return dict(tracks=tracks, vias=vias)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--propose", action="store_true")
    parser.add_argument("--input", type=Path, default=BUILD)
    parser.add_argument("--links", nargs="+", help="Limit search to the named USB links during placement")
    args = parser.parse_args()
    pads = json.loads((args.input/"flat.json").read_text(encoding="utf-8"))
    parts = json.loads((args.input/"parts.json").read_text(encoding="utf-8"))
    model = Router(pads, parts, args.propose)
    groups = list(terminals(pads, args.links))
    bridges = {name:model.typec(name,pairs) for name,pairs in groups if name=="HOST_D"}
    def priority(item):
        name, pairs = item
        size = max(math.dist(model.midpoint(a)[:2], model.midpoint(b)[:2]) for a,b in itertools.combinations(pairs, 2))
        return "_D" in name, size
    missed = []
    for name, pairs in sorted(groups, key=priority):
        if name in bridges:
            a,b = bridges[name]
            local = [p for p in pairs if pads[p[0]]["ref"].startswith("D")]
            remote = [p for p in pairs if p not in [a,b,*local]]
            ok = model.group(name,[b,*local])
            ext = min(local,key=lambda p:pads[p[0]]["y"])
            for i,points in enumerate([
                [[45.75,3.7],[45.75,3.15],[46.3,2.60],[49.35,2.60]],
                [[46.25,3.7],[46.25,3.15],[46.45,2.95],[49.35,2.95]],
            ]):
                net=name+("_N" if i else "_P")
                tg = [(1,WIDTH,points)]
                leg = PathLeg(tg,[],interpolate(tg),LineString(points).length,0)
                model.obs = np.vstack((model.obs,list(leg.geometry(model.labels[net]))))
                model.endpoints[ext[i]] = (*points[-1],2)
                model.legs[net].append(leg)
            ok = ok and model.group(name,[ext,*remote])
        else:
            ok = model.group(name, pairs)
        if not ok:
            missed.append(name)
        else:
            legs = model.legs[name+"_P"] + model.legs[name+"_N"]
            print(f"{name:16s} {sum(l.length for l in legs)/2:6.2f} mm, {sum(len(l.vias) for l in legs)} vias", flush=True)
    print("Pairs:", len(groups), "Swapped pads:", len(model.swaps), "Missing:", missed)
    if missed and not args.propose:
        raise SystemExit(1)
    routes = model.report()
    prefix = "diff-candidate" if args.propose else "diff"
    if not missed:
        measure(routes,{name for name,_ in groups},args.input/prefix,pads)
    (args.input/f"{prefix}.json").write_text(json.dumps(routes))
    if args.propose:
        (args.input/"diff-swaps.json").write_text(json.dumps(model.swaps))


if __name__ == "__main__":
    main()
