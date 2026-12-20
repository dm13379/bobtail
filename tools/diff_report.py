"""Measure the actual USB polylines, including escapes on both outer layers."""
import argparse
from collections import Counter, defaultdict
import csv
from itertools import pairwise
import json
import math
from pathlib import Path
import re

from shapely import LineString, Point, Polygon, get_parts, line_merge, union_all

from diff_impedance import odd_mode

WIDTH, PITCH = .215, .35


def geometry(data,pairs):
    """Canonical copper segments, insensitive to polyline ordering."""
    copper = Counter()
    nets = {prefix+suffix for prefix in pairs for suffix in ("_P","_N")}
    def point(p):
        return tuple(round(v,6) for v in p)
    for t in data["tracks"]:
        if t["net"] in nets:
            for a,b in pairwise(t["points"]):
                copper[(t["net"],t["layer"],t["width"],*sorted([point(a),point(b)]))] += 1
    for v in data["vias"]:
        if v["net"] in nets:
            copper[(v["net"],"via",v["size"],v["drill"],point((v["x"],v["y"])))] += 1
    return copper


def inner_clearance(data,pairs):
    """Project only the opposing traces, not pads, anti-pads or plane shapes."""
    nets = {prefix+suffix for prefix in pairs if "_D" not in prefix for suffix in ("_P","_N")}
    for surface,inner in ((0,1),(3,2)):
        traces = [(t["net"],LineString(t["points"]),t["width"]/2) for t in data["tracks"]
                  if t["layer"] == surface and t["net"] in nets]
        runs = [(t["net"],LineString(t["points"]),t["width"]/2) for t in data["tracks"]
                if t["layer"] == inner and t["net"]!="GND"]
        if not traces or not runs:
            print(f"L{inner+1}: {len(runs)} non-ground polylines, L{surface+1}: {len(traces)} SS polylines")
            continue
        clearance,net,other = min((a.distance(b)-r-s,k,q)
                                  for k,a,r in traces for q,b,s in runs)
        print(f"L{surface+1} {net} to L{inner+1} {other}: minimum projected trace gap {clearance:.5f} mm")


def ground_projection(data,pads,pairs,board):
    """Intersect the SS centrelines with actual KiCad 10 filled ground areas."""
    zones = board.read_text(encoding="utf-8").split("\n\t(zone\n")[1:]
    drills = []
    terminals = defaultdict(list)
    for pad in pads+data["vias"]:
        if not pad.get("drill"):
            continue
        x,y = pad["x"],pad["y"]
        terminals[pad.get("net")].append((x,y))
        centre = Point(x,y)
        if pad.get("slot"):
            r = (pad["slot"]-pad["drill"])/2
            u,v = (r,0) if pad["w"]>pad["h"] else (0,r)
            centre = LineString([(x-u,y-v),(x+u,y+v)])
        drills.append(centre.buffer(pad["drill"]/2))
    holes = union_all(drills)
    nets = {prefix+suffix for prefix in pairs if "_D" not in prefix for suffix in ("_P","_N")}
    for surface,copper in ((0,"In1.Cu"),(3,"In2.Cu")):
        polygons = []
        for zone in zones:
            zone = zone.split("\n\t)\n",1)[0]
            if '(net "GND")' not in zone or f'(layer "{copper}")' not in zone:
                continue
            for fill in zone.split("(filled_polygon")[1:]:
                pts = [(float(x),float(y)) for x,y in re.findall(r"\(xy ([-\d.]+) ([-\d.]+)\)",fill)]
                # KiCad outlines holes with retraced bridges.
                polygons.append(Polygon(pts).buffer(0))
        if not polygons:
            raise ValueError(f"No filled ground geometry for {copper} in {board}")
        plane = union_all(polygons).difference(holes)
        lines = defaultdict(list)
        for t in data["tracks"]:
            if t["layer"]==surface and t["net"] in nets:
                lines[t["net"]].append(LineString(t["points"]))
        paths = {net:union_all(traces) for net,traces in lines.items()}
        gaps = []
        total = sum(path.length for path in paths.values())
        for net,path in paths.items():
            for gap in get_parts(line_merge(path.difference(plane))):
                if gap.length<=1e-6:
                    continue
                gaps.append((gap.length,net,gap.coords[0],gap.coords[-1]))
        stray = [g for g in gaps if not any(math.dist(v,xy)<1e-5 for v in terminals[g[1]] for xy in g[2:])]
        free = sum(g[0] for g in gaps)
        print(f"{copper}: {total:.3f} mm, {100*(1-free/total):.2f}% GND, "
              f"{len(gaps)} gaps, longest {max(gaps,default=None)}, non-landing gaps {stray}")
        for polygon in sorted(get_parts(plane),key=lambda p:-p.area)[1:]:
            hits = {k:round(polygon.intersection(v).length,4) for k,v in paths.items() if polygon.intersects(v)}
            if hits:
                vias = [(v["x"],v["y"]) for v in data["vias"] if v["net"]=="GND"
                        and polygon.distance(Point(v["x"],v["y"]))<=v["drill"]/2+1e-6]
                print(f"{copper}: secondary GND region {polygon.area:.3f} mm², lines {hits}, ground vias {vias}")


def deviations(segment, others):
    """Subtract parallel projections of the matching width and pitch."""
    layer, width, a, b = segment
    length = math.dist(a,b)
    if not length:
        return
    if width < WIDTH:
        yield "neck", a, b
        return
    target = {WIDTH:PITCH,.413:2.}.get(width)
    if target is None:
        yield "convergence", a, b
        return
    ux,uy = ((b[i]-a[i])/length for i in range(2))
    runs = []
    for z, w, c, d in others:
        if z!=layer or w!=width or abs((d[1]-c[1])*ux-(d[0]-c[0])*uy)>1e-5:
            continue
        pitch = abs((c[1]-a[1])*ux-(c[0]-a[0])*uy)
        if abs(pitch-target) > .005001:
            continue
        start, end = sorted((p[0]-a[0])*ux+(p[1]-a[1])*uy for p in (c,d))
        if end>0 and start<length:
            runs.append((max(0,start),min(length,end)))
    def point(t):
        return (a[0]+t*ux, a[1]+t*uy)
    last = 0
    for start, end in sorted(runs):
        if start>last+1e-5:
            yield "breakout",point(last),point(start)
        last = max(end,last)
    if length>last+1e-5:
        yield "breakout",point(last),b


def channels(pads, lengths, holes, out):
    # Follow the physical p/n terminals, not net suffixes. A lane can
    # change polarity at either side of a mux or AC coupling capacitor.
    by_ref = defaultdict(dict)
    for pad in pads:
        if pad["net"] in lengths and "_D_" not in pad["net"]:
            by_ref[pad["ref"]][pad.get("label") or pad["id"]] = pad["net"]
    graph = defaultdict(list)
    def connect(a,b):
        graph[a].append(b)
        graph[b].append(a)
    for ref, pins in by_ref.items():
        if ref.startswith("C"):
            connect(pins["1"],pins["2"])
        elif "TXp" in pins:
            for kind in ("TX","RX"):
                for suffix in ("p","n"):
                    for branch in ("1","2"):
                        connect(pins[kind+suffix],pins[kind+branch+suffix])
        elif "A0p" in pins:
            for suffix in ("0p","0n","1p","1n"):
                for arm in ("B","C"):
                    connect(pins["A"+suffix],pins[arm+suffix])
    def follow(path):
        next_nets = [n for n in graph[path[-1]] if n not in path]
        if not next_nets:
            yield path
        for n in next_nets:
            yield from follow(path+[n])
    z, delay = odd_mode(WIDTH,PITCH-WIDTH,.0025)
    print(f"Reference geometry {z:.3f} ohm, {delay:.3f} ps/mm")
    longest = []
    with out.with_name(out.name+"-channels.csv").open("w",newline="") as fp:
        rows = csv.writer(fp,lineterminator="\n")
        rows.writerow(["hub","lane","p_path","n_path","p_mm","n_mm","delta_mm","p_vias","n_vias","nominal_delta_ps"])
        for ref in ("U1","U2"):
            pins = by_ref[ref]
            for label,net in pins.items():
                if not label.endswith("DP") or (ref=="U2" and net.startswith("H12_")):
                    continue
                p_paths = list(follow([net]))
                n_paths = list(follow([pins[label[:-1]+"M"]]))
                for p,n in zip(p_paths,n_paths,strict=True):
                    if [s[:-2] for s in p] != [s[:-2] for s in n]:
                        raise ValueError(f"Different channel paths {p}, {n}")
                    a,b = (sum(lengths[s] for s in leg) for leg in (p,n))
                    v1,v2 = (sum(holes[s] for s in leg) for leg in (p,n))
                    diff = abs(a-b)
                    rows.writerow([ref,p[-1][:-2]," > ".join(p)," > ".join(n),
                                   round(a,4),round(b,4),round(diff,4),v1,v2,round(diff*delay,3)])
                    longest.append((diff,p))
    print(f"{len(longest)} paths, maximum length difference {max(longest)}")


def measure(data, pairs, out, pads):
    segments = defaultdict(list)
    holes = Counter()
    for track in data["tracks"]:
        for a,b in pairwise(track["points"]):
            segments[track["net"]].append((track["layer"],track["width"],a,b))
    for via in data["vias"]:
        holes[via["net"]] += 1
    totals = [0.,0.,0.,0.]
    skew = []
    lengths = Counter()
    with out.with_suffix(".csv").open("w", newline="") as summary, \
            out.with_name(out.name+"-exceptions.csv").open("w", newline="") as details:
        overview = csv.writer(summary,lineterminator="\n")
        localized = csv.writer(details,lineterminator="\n")
        overview.writerow(["prefix","p_mm","n_mm","delta_mm","p_vias","n_vias",
                           "neck_total_mm","breakout_total_mm","wide_parallel_mm",
                           "coupled_percent","nominal_geometry_percent"])
        localized.writerow(["net","layer","feature","x1_mm","y1_mm","x2_mm","y2_mm","width_mm","length_mm"])
        for name in sorted(pairs):
            p,n = name+"_P",name+"_N"
            exception = Counter()
            wide = 0.
            for net,other in [(p,n),(n,p)]:
                if not segments[net]:
                    raise ValueError(f"{net} has no copper")
                for segment in segments[net]:
                    z,w,a,b = segment
                    lengths[net] += math.dist(a,b)
                    if w==.413:
                        wide += math.dist(a,b)
                    for kind,c,d in deviations(segment,segments[other]):
                        distance = math.dist(c,d)
                        if w==.413:
                            wide -= distance
                        exception[kind] += distance
                        localized.writerow([net,z,kind,*(round(v,5) for v in [*c,*d,w,distance])])
            total = lengths[p]+lengths[n]
            free = sum(exception.values())
            delta = abs(lengths[p]-lengths[n])
            overview.writerow([name,round(lengths[p],4),round(lengths[n],4),round(delta,4),
                               holes[p],holes[n],round(exception["neck"],4),round(free-exception["neck"],4),
                               round(wide,4),round(100*(1-(free+wide)/total),2),round(100*(1-free/total),2)])
            if "_D" not in name:
                totals[0] += total
                totals[1] += free
                totals[2] += exception["neck"]
                totals[3] += wide
                skew.append((round(delta,5),name,holes[p],holes[n]))
        for v in data["vias"]:
            if v["net"] in lengths:
                localized.writerow([v["net"],"0-3","via",v["x"],v["y"],"","",v["size"],""])
    if skew:
        print(f"{len(skew)} SuperSpeed pairs / {len(pairs)} USB pairs, max skew {max(skew)}")
        print(f"{totals[0]:.3f} mm, neck {totals[2]:.3f} mm, wide {totals[3]:.3f} mm, "
              f"coupled {100*(1-(totals[1]+totals[3])/totals[0]):.2f}%, "
              f"nominal {100*(1-totals[1]/totals[0]):.2f}%")
        print("Unequal via counts:", [item for item in skew if item[2]!=item[3]])
        channels(pads,lengths,holes,out)


if __name__=="__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("routes",type=Path)
    parser.add_argument("--out",type=Path,default=Path("hardware/differential"))
    parser.add_argument("--reference",type=Path,help="Verify all USB tracks and vias against the frozen routes")
    parser.add_argument("--board",type=Path,help="Check USB centrelines against filled KiCad 10 GND zones")
    args = parser.parse_args()
    pads = json.loads(Path("build/flat.json").read_text(encoding="utf-8"))
    pairs = {pad["net"][:-2] for pad in pads if pad["net"] and
             re.fullmatch(r"(HOST|C[12]|A[12]|SD|H12)_(TX|RX|D)[0-9_A-Z]*_[PN]",pad["net"])}
    data = json.loads(args.routes.read_text(encoding="utf-8"))
    inner_clearance(data,pairs)
    if args.reference:
        expected = geometry(json.loads(args.reference.read_text(encoding="utf-8")),pairs)
        actual = geometry(data,pairs)
        if expected != actual:
            changed = sorted({item[0] for item in (expected-actual)+(actual-expected)})
            raise SystemExit(f"USB geometry differs on {changed}")
        print(f"Matched {sum(actual.values())} USB copper segments and vias")
    if args.board:
        ground_projection(data,pads,pairs,args.board)
    measure(data,pairs,args.out,pads)
