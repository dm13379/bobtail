"""Local USB length tuning and return stitching for the four-layer board."""
from collections import defaultdict
from pathlib import Path
import math
import sys
import pcbnew as pcb

sys.path.insert(0, str(Path(__file__).parent / ".si"))
from shapely import LineString, Point, STRtree, box

outer = (pcb.F_Cu, pcb.B_Cu)
layers = (*outer, pcb.In1_Cu, pcb.In2_Cu)


def xy(p):
    return complex(p.x, p.y) / 1e6


def vec(p):
    return pcb.VECTOR2I(round(p.real*1e6), round(p.imag*1e6))


def rectangle(item):
    b = item.GetBoundingBox()
    return box(b.GetLeft()/1e6, b.GetTop()/1e6, b.GetRight()/1e6, b.GetBottom()/1e6)


def tune(board):
    copper = defaultdict(list)
    traces = defaultdict(list)
    vias, grounds = [], []
    for fp in board.GetFootprints():
        for pad in fp.Pads():
            for layer in layers:
                if pad.IsOnLayer(layer):
                    copper[layer].append((rectangle(pad), pad, 0))
        for zone in fp.Zones():
            if zone.GetIsRuleArea():
                for layer in layers:
                    copper[layer].append((rectangle(zone), zone, 0))
    for z in board.Zones():
        if z.GetIsRuleArea():
            for layer in layers:
                copper[layer].append((rectangle(z), z, 0))
    for t in board.GetTracks():
        name = t.GetNetname()
        a, b = xy(t.GetStart()), xy(t.GetEnd())
        if isinstance(t, pcb.PCB_VIA):
            for layer in layers:
                copper[layer].append((Point(a.real,a.imag), t, t.GetWidth(layer)/2e6))
            if name == 'GND':
                grounds.append(a)
            elif name.endswith(('_P','_N')):
                vias.append(a)
        else:
            copper[t.GetLayer()].append((LineString([(a.real,a.imag),(b.real,b.imag)]), t, t.GetWidth()/2e6))
            if name.endswith(('_P','_N')):
                traces[name].append(t)
    trees = {l: STRtree([v[0] for v in obs]) for l,obs in copper.items()}
    added = defaultdict(list)
    def free(layer, shape, spacing, skip=None):
        for i in trees[layer].query(shape, predicate='dwithin', distance=spacing+2):
            geom, obj, r = copper[layer][i]
            if obj is not skip and shape.distance(geom) < r+spacing:
                return False
        return all(shape.distance(g) >= spacing+r for g,r in added[layer])

    fixed = 0
    for p in sorted(traces):
        n = p[:-1]+'N'
        if not p.endswith('_P') or n not in traces:
            continue
        delta = (sum(t.GetLength() for t in traces[p])-sum(t.GetLength() for t in traces[n]))/1e6
        need = abs(delta)
        short = traces[p if delta < 0 else n]
        for t in sorted(short, key=lambda x:-x.GetLength()):
            layer = t.GetLayer()
            if need < .25 or t.GetLength()<2200000 or layer not in outer:
                break
            if t.GetWidth()!=210000:
                continue
            a, b = xy(t.GetStart()), xy(t.GetEnd())
            u = (b-a)/abs(b-a)
            mid = (a+b)/2
            # 45 degree entry/exit. Only displace the middle of a straight
            # segment, keeping existing pad escapes and branches untouched.
            height = min(need/(2*(math.sqrt(2)-1)), (abs(a-b)-1.5)/2, 1.5)
            while height >= .28:
                for side in (-1, 1):
                    q = u*.35
                    h = u*height
                    pts = [mid-q-h,mid-q+h*1j*side,mid+q+h*1j*side,mid+q+h]
                    line = LineString([(v.real,v.imag) for v in pts])
                    if free(layer,line,.22,t):
                        break
                else:
                    height -= .1
                    continue
                added[layer].append((line,.105))
                t.SetEnd(vec(pts[0]))
                for x,y in zip(pts,pts[1:]+[b]):
                    seg = pcb.PCB_TRACK(board)
                    seg.SetLayer(layer)
                    seg.SetNet(t.GetNet())
                    seg.SetWidth(t.GetWidth())
                    seg.SetStart(vec(x))
                    seg.SetEnd(vec(y))
                    board.Add(seg)
                need -= 2*height*(math.sqrt(2)-1)
                fixed += 1
                break

    board.BuildConnectivity()
    pcb.ZONE_FILLER(board).Fill(board.Zones())
    planes = [z for z in board.Zones() if z.GetNetname()=='GND']
    initial = len(grounds)
    for v in sorted(vias,key=lambda v:(v.real,v.imag)):
        distance = min(abs(g-v) for g in grounds)
        if distance <= .85:
            continue
        for radius in (.6,.75,.9,1.1,1.3,1.6,2):
            if radius >= distance:
                break
            for i in range(32):
                phi = math.tau*i/32
                c = v + radius*complex(math.cos(phi), math.sin(phi))
                if min(abs(c-g) for g in grounds)<.45:
                    continue
                point = Point(c.real,c.imag)
                if not all(any(z.HasFilledPolysForLayer(l) and z.HitTestFilledArea(l,vec(c))
                               for z in planes) for l in layers[2:]):
                    continue
                if all(free(l,point,.31) for l in layers):
                    via = pcb.PCB_VIA(board)
                    via.SetPosition(vec(c))
                    via.SetWidth(350000)
                    via.SetDrill(200000)
                    via.SetNet(board.FindNet('GND'))
                    board.Add(via)
                    grounds.append(c)
                    break
            else:
                continue
            break
    print('USB tuning bends:',fixed,'GND stitching vias:',len(grounds)-initial)

