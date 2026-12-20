"""Solve the resistive sheet network of the actual routed supply copper.

python tools/pwrroute_dc.py --routes build/routes.json --pitch .025
Lengths in mm, current in A, sheet resistance in milliohms, output in mV.
"""
import argparse
import itertools
import json
import math
from pathlib import Path

import numpy as np
from scipy.sparse import coo_matrix, csgraph
from scipy.sparse.linalg import spsolve

RHO = .01724
HOT = 1 + .00393 * (70 - 20)
COPPER = (.035, .0152, .0152, .035)


def sheet(net, pads, routes, pitch):
    """Map each square of the copper raster to a node, contracting solder lands."""
    layer = np.zeros((4, round(80/pitch)+1, round(100/pitch)+1), dtype=np.int32)
    pins = {}

    def rect(z, x0, y0, x1, y1):
        x0, y0 = max(0, math.ceil(x0/pitch)), max(0, math.ceil(y0/pitch))
        x1 = min(layer.shape[2], math.floor(x1/pitch)+1)
        y1 = min(layer.shape[1], math.floor(y1/pitch)+1)
        return (layer[z, y0:y1, x0:x1], np.arange(x0, x1)*pitch, np.arange(y0, y1)[:, None]*pitch)

    def stroke(z, a, b, r, value=1):
        x, y = a
        dx, dy = b[0]-x, b[1]-y
        area, u, v = rect(z, min(x, b[0])-r, min(y, b[1])-r, max(x, b[0])+r, max(y, b[1])+r)
        t = 0 if a == b else np.clip(((u-x)*dx+(v-y)*dy)/(dx*dx+dy*dy), 0, 1)
        area[(u-x-t*dx)**2 + (v-y-t*dy)**2 <= r*r] = value

    for t in routes["tracks"]:
        if t["net"] == net:
            for a, b in zip(t["points"], t["points"][1:]):
                stroke(t["layer"], a, b, t["width"]/2)
    vias = [v for v in routes["vias"] if v["net"] == net]
    for v in vias:
        p = v["x"], v["y"]
        for z in range(4):
            stroke(z, p, p, v["size"]/2)
    for p in pads:
        if p["net"] != net:
            continue
        key = p["ref"] + "." + p["id"]
        node = pins.setdefault(key, len(pins))
        x, y, w, h = (p[k] for k in ("x", "y", "w", "h"))
        for z in range(4) if p.get("drill") else [0 if p["side"] == "F" else 3]:
            if p.get("shape") in ("oval", "circle"):
                r = min(w, h)/2
                stroke(z, (x-w/2+r, y-h/2+r), (x+w/2-r, y+h/2-r), r, -node-1)
            else:
                rect(z, x-w/2, y-h/2, x+w/2, y+h/2)[0][:] = -node-1

    live = np.nonzero(layer)
    cells = layer[live]
    free = cells > 0
    cells[free] = np.arange(1+len(pins), 1+len(pins)+free.sum(), dtype=np.int32)
    layer[live] = np.abs(cells)
    # A square cell between adjacent centres has one square of sheet resistance.
    start, end, conductance = [], [], []
    for z, thickness in enumerate(COPPER):
        plane = layer[z]
        y, x = np.nonzero(plane)
        for dy, dx in ((1, 0), (0, 1)):
            u, v = plane[y, x], plane[y+dy, x+dx]
            take = (u != v) & (v > 0)
            start.extend(u[take]-1)
            end.extend(v[take]-1)
            conductance.extend(np.full(take.sum(), thickness/RHO))
    for v in vias:
        nodes = layer[:, round(v["y"]/pitch), round(v["x"]/pitch)] - 1
        for u, w, length in zip(nodes, nodes[1:], (.22, 1.16, .22)):
            start.append(u)
            end.append(w)
            conductance.append(math.pi*v["drill"]*.018/(length*RHO))
    n = len(pins)+free.sum()
    graph = coo_matrix((conductance, (start, end)), shape=(n, n)).tocsr()
    return pins, graph + graph.T


def solve(net, pads, routes, pitch, source, scenarios):
    pins, graph = sheet(net, pads, routes, pitch)

    def terminals(ref):
        matches = [k for k in pins if k == ref or k.startswith(ref+".")]
        if not matches:
            raise ValueError(f"{net} lacks terminal {ref}")
        return matches

    supply = [pins[k] for k in terminals(source)]
    _, clusters = csgraph.connected_components(graph)
    live = np.isin(clusters, clusters[supply])
    live[supply] = False
    rhs = np.zeros((len(pins), len(scenarios)))
    output = set()
    for i, loads in enumerate(scenarios):
        for ref, current in loads.items():
            sink = terminals(ref)
            for k in sink:
                if not live[pins[k]]:
                    raise ValueError(f"No path on {net} from {source} to {k}")
                rhs[pins[k], i] += current/len(sink)
                output.add(k)
    conductance = csgraph.laplacian(graph).tocsc()[live][:, live]
    current = np.zeros((graph.shape[0], len(scenarios)))
    current[:len(pins)] = rhs
    voltage = spsolve(conductance, current[live], permc_spec="MMD_AT_PLUS_A").reshape(-1, len(scenarios))
    drop = np.zeros_like(current)
    drop[live] = voltage
    return {k: drop[pins[k]] for k in sorted(output)}, (current*drop).sum(axis=0)


def calculate(pads, parts, routes, pitch):
    dc = {}
    data = {"pitch_mm": pitch, "rails": dc}
    resistors = {p["ref"]: float(p["value"].split("k")[0]) for p in parts
                 if p["ref"] in ("R471", "R472")}
    nominal = .8*(1+resistors["R471"]/resistors["R472"])

    def rail(net, source, loads):
        cases = loads if isinstance(loads, list) else [loads]
        drop, power = solve(net, pads, routes, pitch, source, cases)
        dc[net] = {"source": source, "copper20_mW": round(float(power.max()), 2),
                   "max_drop20_mV": {k: round(float(d.max()), 2) for k, d in drop.items()}}
        return drop

    def worst(drops, ref=""):
        return max(float(v.max()) for k, v in drops.items() if k.startswith(ref))

    hub = rail("V1V2", "L452", {"U1": .688, "U2": .688, "R471.1": 0.})
    data["hub_nominal_V"] = round(nominal, 4)
    data["hub70_V"] = {ref: round(nominal-HOT*(worst(hub, ref+".")-hub["R471.1"][0])/1000, 4)
                       for ref in ("U1", "U2")}
    # Include the 1 kΩ USB-A bleeders and one active cable orientation per C port.
    base = {"U200": 1.505, "U201": 1.505, "U102": .65, "U350.18": .10, "U400.18": .10}
    supply = rail("V5", "L451", [{**base, a: .33, b: .33}
        for a, b in itertools.product(("U252", "U253"), ("U302", "U303"))])
    ports = {}
    for i in (1, 2):
        sw, shunt, jack = f"U{199+i}", f"R{201+i}", f"J{199+i}"
        switched = rail(f"A{i}_SW", sw, {shunt: 1.5})
        vbus = rail(f"A{i}_VBUS", shunt, {jack: 1.5})
        copper = worst(supply, sw+".")+worst(switched)+worst(vbus)
        devices = 35*1.505 + 10.1*1.5
        ports[jack] = dict(copper70_mV=round(copper*HOT, 1), devices_mV=round(devices, 1),
                           V_at_5V=round(5.-(copper*HOT+devices)/1000, 4))
    reader = rail("GL_VBUS", "U102", {"U100.15": .65})
    copper = worst(supply, "U102.")+worst(reader)
    ports["U100.15"] = dict(copper70_mV=round(copper*HOT, 1), devices_mV=91.,
                             V_at_5V=round(5.-(copper*HOT+140*.65)/1000, 4))
    data["loads"] = ports
    rail("JACK24", "J450", {"Q450": 5.518})
    rail("EF_IN", "Q450", {"U450": 5.518})
    rail("VIN24", "U450", {"U350": 2.118, "U400": 2.118, "U451": 1.084, "U452": .092, "U453": .106})
    data["input_copper70_mW"] = round(HOT * sum(dc[k]["copper20_mW"]
        for k in ("JACK24", "EF_IN", "VIN24")), 1)
    for i, q, u in ((1, 250, 350), (2, 300, 400)):
        copper = 0.
        for suffix, start, end in (("VOUT", f"U{u}.11", f"R{u}"), ("RAW", f"R{u}", f"Q{q}"),
                                  ("SRC", f"Q{q}", f"Q{q+1}"), ("ISENSE", f"Q{q+1}", f"R{q}"),
                                  ("VBUS", f"R{q}", f"J{q}")):
            copper += worst(rail(f"C{i}_{suffix}", start, {end: 3.}))
        data[f"C{i}_copper70_mV"] = round(copper*HOT, 1)
    return data


def report(data):
    rows = []
    for port, load in data["loads"].items():
        rows.append(f"| {port} | {load['copper70_mV']:.1f} | {load['devices_mV']:.1f} | "
                    f"{load['V_at_5V']:.4f} |")
    drops = data["rails"]["V1V2"]["max_drop20_mV"]
    for ref in ("U1", "U2"):
        pins = [k for k in drops if k.startswith(ref+".")]
        last = max(pins, key=drops.get)
        delta = (drops[last]-drops["R471.1"])*HOT
        rows.append(f"| {last} | {delta:.1f} | 0 | {data['hub70_V'][ref]:.4f} |")
    front = HOT*sum(data["rails"][k]["copper20_mW"] for k in ("JACK24", "EF_IN"))
    budget = []
    for boundary, copper in (("U450 输出", front), ("各变换器 VIN", data["input_copper70_mW"])):
        equiv = copper/5.518**2
        estimated = 2*130.234/(24+math.sqrt(24**2-4*(.07254+equiv/1000)*130.234))
        budget.append(f"| {boundary} | {copper:.0f} | {equiv:.1f} | {estimated:.3f} | "
                      f"{(5.556-estimated)*1000:.0f} | {28.147-equiv:.1f} |")
    return f"""# 布线后的直流压降估算

**输入限流余量较小。** 以 24 V 插头端、[满载预算](../docs/reg.md)的 130.234 W、5.518 A 初值和 5.556 A 限流估计下界计算。两行分别假定从表中起点到最终负载的 PD 和 5 V 效率为 90%，逻辑电源效率为 80%。

| 效率起点 | 起点之前的正向铜损 (mW) | 等效电阻 (mΩ) | 输入估算 (A) | 距限流 (mA) | 剩余串阻预算 (mΩ) |
|---|---:|---:|---:|---:|---:|
{chr(10).join(budget)}

第一行沿用母线至负载效率，额外只计 JACK24 和 EF_IN 的正向铜损。第二行把效率起点移至各变换器，额外计入 VIN24 分配铜损。两者各自只计一次，均保留原预算中插座、Q450 和 U450 合计 72.54 mΩ。剩余预算还要覆盖起点之前的地回路、接触阻值偏差和开关温升。仅 U450 若从典型 30.44 mΩ 增至 53 mΩ 就会多耗 22.56 mΩ，尚不能确认连续满载。

| 受电点 | 70 °C 正向铜降 (mV) | 器件压降 (mV) | 估计电压 (V) |
|---|---:|---:|---:|
{chr(10).join(rows)}

5 V 支路按 L451 输出 5.000 V 估算，两路 [USB-A](../docs/usba.md) 各取 1.5 A 并计入 5 mA 泄放。读卡器预留 0.65 A，按 [TPS2065 DBV 最大导通电阻](https://www.ti.com/lit/ds/symlink/tps2065.pdf) 140 mΩ 计。两颗 TPS55289 各取 0.1 A，每个 PD 口给一侧 VCONN 预留 0.33 A，逐一求解四种方向组合，表中取较低电压。

两颗 [USB5744](../docs/hubs.md) 各按 0.688 A 等分给各 VDD12 引脚。1.2 V 电源按 R471 和 R472 的标称分压 {data['hub_nominal_V']:.4f} V，以 R471.1 反馈抽头为参考，每颗列最低电压脚。器件工作范围为 1.08–1.32 V。

PD 每口按 3 A 从变换器 VOUT 至插座 VBUS 估算，C1 和 C2 的正向铜降分别为 {data['C1_copper70_mV']:.1f}、{data['C2_copper70_mV']:.1f} mV。另有[两只分流器与背靠背开关](../docs/pdc.md)合计约 99 mV，取 MOSFET 在 25 °C、4.5 V 栅压下的阻值上限。需实测各档负载下的插座电压、动态调压及温升。

## 方法与边界

运行 `python tools/pwrroute_dc.py`。工具按实际路径和焊盘建立 {data['pitch_mm']*1000:g} µm 正方网格，以四邻电阻网络求解共享支路。铜厚采用外层 35 µm、内层 15.2 µm、[过孔平均镀铜](https://jlcpcb.com/capabilities/pcb-capabilities) 18 µm。铜电阻率取 20 °C 下 17.24 nΩ·m，温度系数取 0.00393/°C。70 °C 是统一假设的铜温，未进行热仿真。焊盘按等电位计算，圆角近似矩形，多个同类引脚均分电流。未计入回流、连接器接触压降、调压误差、瞬态及制造偏差。输出最低值仅代表此模型。
"""


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--routes", type=Path, default=Path("build/routes.json"))
    parser.add_argument("--pitch", type=float, default=.025)
    parser.add_argument("--out", type=Path, default=Path("build/power-dc.json"))
    parser.add_argument("--report", type=Path)
    args = parser.parse_args()
    data = calculate(json.loads(Path("build/flat.json").read_text(encoding="utf-8")),
                     json.loads(Path("build/parts.json").read_text(encoding="utf-8")),
                     json.loads(args.routes.read_text(encoding="utf-8")), args.pitch)
    args.out.write_text(json.dumps(data, indent=2), encoding="utf-8")
    if args.report:
        args.report.write_text(report(data), encoding="utf-8")
    print(json.dumps({k: v for k, v in data.items() if k != "rails"}, indent=2))
