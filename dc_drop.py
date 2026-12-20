"""Run python dc_drop.py using system NumPy, SciPy, Shapely and KiCad 10 Python."""
from pathlib import Path
import json
import subprocess
import sys
from power_budget import V5, V33

ROOT = Path(__file__).resolve().parent
KICAD = Path(r"C:\Program Files\KiCad\10.0\bin\python.exe")


def loads():
    p12 = 1.2 * 1.8 / .85
    p5 = 3.9 * V5 + p12
    watts = {"U600.7": 50.6, "U650.7": 50.6, "U101": p5/.9,
             "U102.3": V33*1.8/.86, "U100.7": .15}
    input_amps = 5.691
    result = {
        "DC_IN": ("J100.1", {"F100.1": input_amps}),
        "DC_PROT": ("F100.2", {"Q100.5": input_amps}),
        "DC_SRC": ("Q100", {"Q101": input_amps}),
        "VIN24": ("Q101.5", {k: v*input_amps/sum(watts.values()) for k,v in watts.items()}),
        "+5V": ("L101.2", {"U802.1": 1.5, "U803.1": 1.5, "U603.2": .3,
                           "U653.2": .3, "U103.1": p12/V5, "U502.5": .3}),
        "+1V2": ("L103.2", {"U401": .9, "U402": .9}),
    }
    for i, base in enumerate((600,650),1):
        result.update({
            f"PD{i}_OUT": (f"U{base}", {f"R{base+3}.1": 3}),
            f"PD{i}_IN": (f"R{base+3}.2", {f"U{base+1}.5": 3}),
            f"PD{i}_FUSED": (f"U{base+1}.6", {f"R{base+8}.1": 3}),
            f"PD{i}_VBUS": (f"R{base+8}.2", {f"J{799+i}": 3}),
            f"A{i}_VBUS": (f"U{801+i}.6", {f"J{801+i}.1": 1.5}),
        })
    return result


def geometry(board_file):
    import pcbnew as pcb
    board = pcb.LoadBoard(board_file)
    data = {n: [] for n in loads()}
    layers = [pcb.F_Cu, pcb.B_Cu, pcb.In2_Cu, pcb.In1_Cu]
    for zone in board.Zones():
        if zone.GetNetname() not in data:
            continue
        for layer in layers:
            if not zone.HasFilledPolysForLayer(layer):
                continue
            poly = zone.GetFilledPolysList(layer)
            for i in range(poly.OutlineCount()):
                rings = [poly.COutline(i), *(poly.CHole(i,j) for j in range(poly.HoleCount(i)))]
                points = [[[line.CPoint(j).x,line.CPoint(j).y] for j in range(line.PointCount())]
                          for line in rings]
                data[zone.GetNetname()].append([layers.index(layer),None,points,0])
    for item in board.GetTracks():
        if item.GetNetname() not in data:
            continue
        a, b = item.GetStart(), item.GetEnd()
        if isinstance(item, pcb.PCB_VIA):
            desc = [-1, None, [[a.x,a.y]], item.GetFrontWidth()]
        else:
            desc = [layers.index(item.GetLayer()), None, [[a.x,a.y],[b.x,b.y]], item.GetWidth()]
        data[item.GetNetname()].append(desc)
    for pad in board.GetPads():
        if pad.GetNetname() not in data:
            continue
        ref = pad.GetParentFootprint().GetReference() + "." + pad.GetNumber()
        for layer in layers:
            if not pad.IsOnLayer(layer):
                continue
            poly = pad.GetEffectivePolygon(layer)
            for i in range(poly.OutlineCount()):
                line = poly.COutline(i)
                points = [[line.CPoint(j).x,line.CPoint(j).y] for j in range(line.PointCount())]
                data[pad.GetNetname()].append([layers.index(layer),ref,points,0])
    print(json.dumps(data))


def solve(items, source, sinks, step):
    import numpy as np
    import shapely as geo
    from scipy.sparse import coo_matrix
    from scipy.sparse.csgraph import connected_components
    from scipy.sparse.linalg import spsolve
    # Positive labels are equipotential terminals and via barrels. Zero denotes
    # ordinary sheet copper. Negative cells have no copper.
    terminals = [source, *sinks]
    shapes = []
    for layer, name, points, width in items:
        if name:
            shape = geo.Polygon(points)
        elif not width:
            # KiCad may fracture a ring along a zero-width bridge to a void.
            shape = geo.Polygon(points[0],points[1:]).buffer(0)
        elif layer == -1:
            shape = geo.Point(points[0]).buffer(width/2)
        else:
            shape = geo.LineString(points).buffer(width/2)
        shapes.append((layer, name, shape))
    occupied = sorted({i for i,_,_ in shapes if i>=0})
    barrel = len(terminals)
    labels = {}
    grid = {}
    for layer in occupied:
        grid[layer] = np.full((80000000//step,100000000//step),-1,dtype=np.int16)
    for layer, name, shape in shapes:
        xmin,ymin,xmax,ymax = shape.bounds
        xx = np.arange(int(xmin//step),int(xmax//step)+1)
        yy = np.arange(int(ymin//step),int(ymax//step)+1)
        mask = geo.intersects_xy(shape,(xx+.5)*step,(yy[:,None]+.5)*step)
        identifier = 0
        if layer==-1:
            barrel += 1
            identifier = barrel
        elif name:
            for i,term in enumerate(terminals,1):
                if term in (name,name.split(".")[0]):
                    identifier = i
                    break
        for side in occupied if layer==-1 else [layer]:
            window = grid[side][yy[0]:yy[-1]+1,xx[0]:xx[-1]+1]
            # Coalescing overlapping terminals below handles vias inside pads.
            if identifier:
                for n in np.unique(window[mask & (window>0)]):
                    labels.setdefault(identifier,set()).add(int(n))
            window[mask] = np.maximum(window[mask],identifier)
    parent = np.arange(barrel+1)
    for a,group in labels.items():
        for b in group:
            parent[parent==max(parent[a],parent[b])] = min(parent[a],parent[b])
    if len(set(parent[1:len(terminals)+1])) != len(terminals):
        raise ValueError("terminal conductors overlap")
    offset = barrel+1
    links = []
    for layer, field in grid.items():
        rows,cols = np.nonzero(field>=0)
        nodes = parent[field[rows,cols]]
        free = nodes==0
        nodes[free] = np.arange(offset,offset+free.sum())
        offset += free.sum()
        index = np.full(field.shape,-1,dtype=np.int32)
        index[rows,cols] = nodes
        sheet = .01724*(1+.00393*60)/(35 if layer<2 else 15.2)
        for nr,nc in ((rows+1,cols),(rows,cols+1)):
            others = index[nr,nc]
            valid = (others>=0) & (others!=nodes)
            links.append((nodes[valid],others[valid],np.full(valid.sum(),1/sheet)))
    a,b,g = (np.concatenate(t) for t in zip(*links))
    matrix = coo_matrix((np.concatenate([g,g,-g,-g]),
                         (np.concatenate([a,b,a,b]),np.concatenate([a,b,b,a]))),
                        shape=(offset,offset)).tocsr()
    _,parts = connected_components(matrix,directed=False)
    if any(parts[i]!=parts[1] for i in range(2,len(terminals)+1)):
        raise ValueError("网格中存在断开的负载端子，不能估算压降")
    keep = parts==parts[1]
    keep[1] = False
    injection = np.zeros(offset)
    injection[2:len(terminals)+1] = list(sinks.values())
    solution = spsolve(matrix[keep,:][:,keep],injection[keep])
    return dict(zip(sinks,solution[:len(sinks)]))


def report(board, destination):
    data = json.loads(subprocess.check_output([KICAD,__file__,"--geometry",board]))
    lines = ["# 实际布线的直流压降估算", "",
             "按 [功率预算](power.md) 中双 15 V、两路 A 满载的设计工作点计算。"
             "DC 输入取 5.691 A，VIN24 按各转换器和辅助支路输入功率比例分流。"
             "两路 A 各 1.5 A，VCONN 各 0.30 A，低压核电源输入按 85% 效率折算。"
             "5 V 其余 0.30 A 预算集中在 U502，1.2 V 按两个 Hub 均分，属于负载分配假设。", "",
             "以 KiCad 实际填铜、线段、焊盘多边形和过孔构成二维导电薄片。取 80 ℃ 铜电阻率，外层 35 µm、内层 15.2 µm。"
             "每格通过四个共边邻居导电，方阻按 0.01724 × (1 + 0.00393 × 60) / 铜厚（µm）Ω 计算。"
             "源端等电位，按各端电流同时求解稀疏节点电导方程。整器件位号表示该网同一器件的多个端子等电位。"
             "两种步长的差值反映网格敏感性。功耗按细网格各负载电流乘以压降后求和。", "",
             "仅计正向铜箔。过孔按理想连通，端子和铜孔按实心处理，忽略焊接、接插件、器件和回流电阻。"
             "未解恒功率反馈、开关瞬态或温度分布，不能据此认定实际额定输出通过。", "",
             "|网络|源端|负载端|电流 A|50 µm 网格 mV|25 µm 网格 mV|铜损 W|",
             "|---|---|---|---:|---:|---:|---:|"]
    results = {}
    for n,(source,sinks) in loads().items():
        coarse,fine = (solve(data[n],source,sinks,step) for step in (50000,25000))
        results[n] = fine
        for term,amps in sinks.items():
            lines.append(f"|{n}|{source}|{term}|{amps:.3f}|{coarse[term]*1000:.2f}|"
                         f"{fine[term]*1000:.2f}|{fine[term]*amps:.4f}|")
    lines.extend(["","## 串联路径",""])
    def drop(*keys):
        return sum(next(iter(results[k].values())) for k in keys)
    for i in (1,2):
        vin = drop("DC_IN","DC_PROT","DC_SRC")+results["VIN24"][f"U{550+i*50}.7"]
        pd = drop(*(f"PD{i}_{s}" for s in ("OUT","IN","FUSED","VBUS")))
        a = results["+5V"][f"U{801+i}.1"] + drop(f"A{i}_VBUS")
        lines.append(f"- DC 插座至 PD{i} 转换器输入降 {vin*1000:.1f} mV。"
                     f"PD{i} 转换器输出至 C 口降 {pd*1000:.1f} mV，铜阻约 {pd/3*1000:.1f} mΩ。"
                     f"5 V 电感输出至 A{i} 降 {a*1000:.1f} mV。")
    lines.extend(["", "可在工程目录运行 `python dc_drop.py` 重算。使用 KiCad 10 内置 Python 读取 PCB，"
                  "系统 Python 需安装 NumPy、SciPy 和 Shapely 2。"])
    destination.write_text("\n".join(lines)+"\n",encoding="utf-8")
    print("\n".join(lines[-5:]))


if __name__=="__main__":
    if sys.argv[1:2]==["--geometry"]:
        geometry(sys.argv[2])
    else:
        report(ROOT/"Hub.kicad_pcb", ROOT/"docs/dc-drop.md")
