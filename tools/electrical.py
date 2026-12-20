"""Trace the USB and supply paths by physical terminal, independently of signal labels."""
from collections import defaultdict
import json
from pathlib import Path
import re
import sys

parts = {p["ref"]: p for p in json.loads(Path("build/parts.json").read_text(encoding="utf-8"))}
pins = {}
nodes = defaultdict(list)
failed = defaultdict(list)
notes = defaultdict(list)
area = "实脚与独立网络"


def check(ok, message):
    if not ok:
        failed[area].append(message)
    return ok


for ref, p in parts.items():
    for pad in p["pads"]:
        if pad["id"]:
            pin = (ref, pad["id"])
            net = pad["net"]
            check(pin not in pins or pins[pin] == net, f"{pin} 存在异网重号")
            pins[pin] = net
            if net:
                nodes[net].append(pin)

for net, ends in nodes.items():
    if len({ref for ref, _ in ends}) < 2:
        failed[area].append(f"{net} 只接至 {ends}")


def devices(mpn):
    return sorted((r for r in parts if parts[r]["mpn"].startswith(mpn)), key=lambda r: parts[r]["x"])


def at(ref, pin):
    n = pins.get((ref, str(pin)))
    check(n, f"{ref}.{pin} 缺少连接")
    return n


def join(net, ref, *ids):
    for pin in ids:
        actual = at(ref, pin)
        check(net and net == actual, f"{ref}.{pin} 接 {actual}，要求 {net}")


def edges(net, prefix):
    for ref, pin in nodes.get(net, []):
        if ref.startswith(prefix) and len(parts[ref]["pads"]) == 2:
            yield ref, at(ref, 3 - int(pin))


def component(net, dest, kind="R"):
    refs = [r for r, d in edges(net, kind) if d == dest]
    if check(len(refs) == 1, f"{net} 到 {dest} 应有一个 {kind}，读到 {refs}"):
        return refs[0]


def value(ref):
    if not ref:
        return float("nan")
    s = parts[ref]["value"].replace(" ", "")
    m = re.match(r"(\d+(?:\.\d+)?)([kKMmµuμnp]?)", s)
    if not check(m, f"无法解读 {ref} 的标称值 {s}"):
        return float("nan")
    return float(m[1]) * {"":1, "k":1e3, "K":1e3, "M":1e6, "m":1e-3,
                         "µ":1e-6, "u":1e-6, "μ":1e-6, "n":1e-9, "p":1e-12}[m[2]]


def resistor(net, dest):
    return value(component(net, dest))


# Paired pins are in physical +/− order. A reversed SuperSpeed pair is reported;
# crossing two different pairs or reversing USB 2.0 is a functional error.
signals = {}
links = []


def pair(label, a, ap, b, bp, mode="直连"):
    left = [at(a, p) for p in ap]
    right = [at(b, p) for p in bp]
    caps = []
    end = []
    for net in left:
        if mode == "隔直":
            found = list(edges(net, "C"))
            if not check(len(found) == 1, f"{label} 在 {net} 的串联电容异常 {found}"):
                return
            (c, dest), = found
            check(75e-9 <= value(c) <= 200e-9, f"{c} 的容值超出 Gen 1 耦合范围")
            end.append(dest)
            caps.append(c)
        else:
            end.append(net)
    for net in set(left + right):
        check(net not in signals, f"{net} 同时用于 {label} 和 {signals.get(net)}")
        signals[net] = label
    check(left[0] != left[1] and right[0] != right[1], f"{label} 正负短接")
    if mode == "隔直":
        check(set(left).isdisjoint(right), f"{label} 串联隔直被旁路")
    if mode == "USB2":
        check(end == right, f"{label} USB2 极性或连接不符，{end} → {right}")
    else:
        check(set(end) == set(right), f"{label} 收发通道错接，{end} → {right}")
    polarity = "同向" if end == right else "反相" if end[::-1] == right else "不符"
    path = "、".join(caps) or "直连"
    links.append(f"| {label} | {a} {ap[0]}/{ap[1]} | {path} | {b} {bp[0]}/{bp[1]} | {polarity} |")


gnd = "GND"
v33, v12, v5, vin = "V3V3", "V1V2", "V5", "VIN24"
hub1, hub2 = devices("USB5744")
mcu, = devices("STM32G0B1CBT6")
host, = devices("HD3SS3220")
gl, = devices("GL3224-OIY04")
usb_c = sorted(devices("1054500101"), key=lambda r: parts[r]["y"])
computer, c1, c2 = usb_c
muxes = devices("HD3SS3212")
protect = devices("TCPP02")
bucks = devices("TPS55289")
area = "USB 2.0 与 SuperSpeed"
pair("级联 D", hub1, (17,18), hub2, (45,46), "USB2")
pair("级联 U1 TX", hub1, (19,20), hub2, (50,51), "隔直")
pair("级联 U2 TX", hub2, (47,48), hub1, (22,23), "隔直")
pair("读卡器 D", hub2, (24,25), gl, (32,31), "USB2")
pair("读卡器 RX", hub2, (26,27), gl, (5,4), "隔直")
pair("读卡器 TX", gl, (2,1), hub2, (29,30), "隔直")

for n, (con, mux) in enumerate(zip(usb_c, [host] + muxes, strict=True)):
    name = ["主机", "C1", "C2"][n]
    start = [45, 1, 8][n]
    pair(f"{name} D", hub1, (start,start+1), con, ("A6","A7"), "USB2")
    join(at(con, "A6"), con, "B6")
    join(at(con, "A7"), con, "B7")
    join(gnd, con, "A1","A12","B1","B12")
    join(at(con, "A4"), con, "A9","B4","B9")
    pair(f"{name} 公共 TX", hub1, (start+2,start+3), mux, (3,4) if n else (6,7))
    pair(f"{name} 公共 RX", hub1, (start+5,start+6), mux, (7,8) if n else (9,10))
    tx1, tx2, rx1, rx2 = ((15,14),(19,18),(13,12),(17,16)) if n else ((17,16),(21,20),(15,14),(19,18))
    pair(f"{name} TX1", mux, tx1, con, ("A2","A3"), "隔直")
    pair(f"{name} TX2", mux, tx2, con, ("B2","B3"), "隔直")
    pair(f"{name} RX1", mux, rx1, con, ("B11","B10"))
    pair(f"{name} RX2", mux, rx2, con, ("A11","A10"))

area = "集线器、读卡器与 SWD"
for h in (hub1, hub2):
    join(v12, h, 5,12,15,21,28,33,43,49)
    join(v33, h, 16,31,44,55)
    join(v33, h, *( (24,25) if h == hub1 else (17,18) ))
    join(gnd, h, 52,57)
    check(resistor(at(h,56), gnd) == 12e3, f"{h} RBIAS")
    component(at(h,42), v33)
    component(at(h,42), gnd, "C")
    check(any(r.startswith("Y") and at(h,54) in {pins[r,i] for i in ("1","3")} for r,_ in nodes[at(h,53)]), f"{h} 无跨接晶体")
join(at(hub1,34), hub2,37)
check(resistor(at(hub2,40), gnd) == 10e3, "U2 充电绑带未选 P1/P2")
for hp, mp in [(38,18), (39,17)]:
    join(at(hub2,hp), mcu,mp)
    component(at(hub2,hp), v33)
for p, j in [(22,1),(21,2),(26,4),(20,5),(19,7),(18,8),(23,9),(28,"WP"),(29,"CP")]:
    join(at(gl,p), "J100",j)
join(gnd, "J100",3,6,"SW")
join(gnd, gl,27,33)
join(at(gl,8), gl,16,25,30)
join(at(gl,3), gl,17)
join(at(hub2,32), "U102",3,4)
join(at(gl,15), "U102",1)
join(v5, "U102",5)
join(gnd, "U102",2)
for p, f in [(10,2),(11,5),(12,6),(13,1)]:
    join(at(gl,p), "U101",f)
join(v33, mcu,4,5,6)
join(gnd, mcu,7,29,32,39,41)
for p, j in [(6,1),(35,2),(7,3),(36,4),(10,5)]:
    join(at(mcu,p), "J550",j)
notes[area].append("U1.P3 控制 U2 的 VBUS 检测。U2.P1/P2 选 BC1.2，U2.P4 控制读卡器。核对了卡座四位数据、时钟、命令、卡检测、写保护和 SPI Flash。J550 顺序为 VTref、SWDIO、GND、SWCLK、NRST。")

area = "主机 VBUS 隔离"
sensor, = devices("74LVC1G17")
join(gnd, host,4,12,13,22,28,29,31)
join(v33, host,8)
join(v5, host,30)
join(gnd, sensor,3)
join(v33, sensor,5)
join(at(sensor,4), hub1,37)
join(at(host,23), mcu,1)
join(at(host,2), computer,"A5")
join(at(host,1), computer,"B5")
for protector in devices("TPD4E05U06DQA"):
    join(gnd, protector,3,8)
    for channel in (1,2,4,5):
        join(at(protector,channel), protector,11-channel)
check({at("D152",p) for p in (1,2,4,5)} == {at(computer,p) for p in ("A5","B5","A6","A7")},
      "D152 未保护全部两根 CC 和两根 USB 2.0 数据线")
notes[area].append("主机端 D150、D151、D152 采用直通布线。按 [TI 表 4-2](https://www.ti.com/lit/ds/symlink/tpd4e05u06.pdf)，"
                   "1/10、2/9、4/7、5/6 各对焊盘应在板上同网。封装内部不提供跨接。")
component(at(host,11), v33)
component(at(host,23), v33)
up = at(computer,"A4")
tv = component(up, gnd, "D")
if tv:
    join(up, tv,1)
    join(gnd, tv,2)

# Follow every resistor from the host VBUS pin to all non-ground terminals.
# Only the two input pins, USB receptacle contacts and TVS cathode may be reached.
pending = {up: 0}
seen = {}
reached = set()
while pending:
    net, ohms = pending.popitem()
    seen[net] = ohms
    for r, p in nodes[net]:
        if not r.startswith("R"):
            reached.add((r,p))
    for ref, other in edges(net, "R"):
        if other not in seen and other != gnd:
            pending[other] = ohms + value(ref)
allow = {(computer, p) for p in ("A4","A9","B4","B9")} | {(sensor,"2"),(host,"5"),(tv,"1")}
check(reached == allow, f"主机 VBUS 电阻网络的端点差异 {sorted(reached ^ allow, key=str)}")
rv = seen.get(at(host,5),0)
check(880e3 <= rv <= 910e3, f"VBUS_DET 路径实装 {rv} Ω")
top = resistor(up, at(sensor,2))
bottom = resistor(at(sensor,2), gnd)
check(top > 0 and bottom > 0, "主机检测分压错误")
notes[area].append(f"{computer} 四个 VBUS 触点只接 {tv} 阴极、{host}.5 的 {rv/1000:g} kΩ 检测支路和 {sensor}.2 的 {top/1000:g}/{bottom/1000:g} kΩ 分压支路。{host}.4 接地选 UFP。这里只判断电阻网络和触点的静态路径，未测有源器件漏电、异常状态或插拔瞬态。")

area = "USB 2.0 与 SuperSpeed"
type_a = devices("U231-091N")
for i, (con, sw, amp) in enumerate(zip(type_a, devices("TPS2557"), devices("INA190A4"), strict=True)):
    name = f"A{i+1}"
    start = [1,8][i]
    pair(f"{name} D", hub2, (start,start+1), con, (3,2), "USB2")
    pair(f"{name} TX", hub2, (start+2,start+3), con, (9,8), "隔直")
    pair(f"{name} RX", hub2, (start+5,start+6), con, (6,5))
    area = "USB-A 供电与负载检测"
    join(gnd, con,4,7)
    join(gnd, sw,1,9)
    join(v5, sw,2,3)
    join(at(hub2,36-i), sw,4,8)
    join(at(amp,4), sw,6,7)
    join(at(amp,5), con,1)
    join(gnd, amp,1,2)
    join(v33, amp,3)
    join(at(amp,6), mcu,12-i)
    limit = resistor(at(sw,5), gnd)
    shunt = resistor(at(amp,4), at(amp,5))
    check(limit == 61900, f"{sw} 限流电阻更改，需复算最低限流值")
    check(0 < 200 * shunt * 1.5 < 3.3, f"{amp} 在 1.5 A 时饱和")
    notes[area].append(f"{name} 经 {sw} 和 {shunt*1e3:g} mΩ 分流器到 {con}。{amp} 在 1.5 A 时理想输出 {shunt*1.5*200:g} V。")
    area = "USB 2.0 与 SuperSpeed"
for con in usb_c + type_a:
    for pad in (["A2","A3","A6","A7","A10","A11","B2","B3","B10","B11"]
                if con in usb_c else [2,3,5,6,8,9]):
        n = at(con, pad)
        check(any(parts[r]["mpn"].startswith("TPD") and pin in ("1","2","4","5")
                  for r,pin in nodes[n]), f"{con}.{pad} 未接 ESD 保护通道")

area = "PD 供电与控制"
for scl, sda, ic in [(26,25,host)] + [(3,4,r) for r in bucks] + [(17,16,r) for r in protect]:
    join(at(mcu,45), ic,scl)
    join(at(mcu,46), ic,sda)
component(at(mcu,45), v33)
component(at(mcu,46), v33)
check(at(mcu,45) != at(mcu,46), "PD 总线 SCL、SDA 短接")
for i, (j, mux, ctl, reg) in enumerate(zip([c1,c2], muxes, protect, bucks, strict=True)):
    join(gnd, mux,2,5,11,20,21)
    join(v33, mux,6)
    join(at(mcu,[37,24][i]), mux,9)
    join(at(mcu,[2,3][i]), hub1,36-i)
    iso = devices("TMUX1136")[i]
    join(at(mcu,[38,28][i]), iso,9)
    join(at(mcu,[40,27][i]), iso,7)
    join(at(ctl,2), iso,10)
    join(at(ctl,4), iso,6)
    join(gnd, iso,3)
    join(at(j,"A5"), ctl,13)
    join(at(j,"B5"), ctl,11)
    join(at(mcu,[42,23][i]), ctl,1)
    join(at(mcu,[31,21][i]), ctl,18)
    join(at(mcu,[43,16][i]), reg,1)
    join(at(mcu,[44,15][i]), reg,14)
    join(vin, reg,7)
    join(gnd, reg,9)
    join(v5, reg,18)
    agnd = at(reg,17)
    check(resistor(agnd, gnd) == 0, f"{reg} AGND 未回接地平面")
    join(agnd, reg,21)
    join([v5,agnd][i], reg,2)
    component(at(reg,8), at(reg,10), "L")
    component(at(reg,8), at(reg,20), "C")
    component(at(reg,10), at(reg,19), "C")
    component(at(reg,1), agnd)
    component(at(reg,14), v33)
    component(at(reg,12), at(reg,11))
    raw = next((net for r,net in edges(at(reg,13), "R")), None)
    check(resistor(at(reg,11), raw) == .01, f"{reg} 输出电流采样接法异常")
    join(v5, ctl,3)
    join(gnd, ctl,10,14,19)
    join([gnd,v33][i], ctl,15)
    join(v5, iso,8)
    component(at(ctl,1), gnd)
    component(at(ctl,12), gnd, "C")
    gate = at(ctl,6)
    src = at(ctl,7)
    vbus = at(j,"A4")
    join(vbus, ctl,8)
    before = at(ctl,9)
    check(resistor(before, vbus) == .01, f"{j} 保护电阻量值或接法异常")
    mos = [f for f in devices("CSD17577Q3A") if at(f,4) == gate]
    check(len(mos) == 2 and {at(f,5) for f in mos} == {raw,before}, f"{j} 缺少背靠背开关")
    for f in mos:
        join(src, f,1,2,3)
        join(at(f,5), f,6,7,8,9)
    check(len({src,raw,before,vbus,at(reg,11)}) == 5, f"{j} 功率路径存在旁路")
    component(vbus, gnd, "D")
    adc = at(mcu,20-i)
    hi, lo = resistor(vbus,adc), resistor(adc,gnd)
    check(0 < 21 * lo / (hi + lo) < 3.3, f"{j} 电压检测超出 MCU 量程")
    for pad, enable, sel, dis in [("A5",[30,22][i],1,2),("B5",[47,48][i],5,4)]:
        c = value(component(at(j,pad), gnd, "C"))
        # TCPP02-M18 Table 7 gives 40 to 100 pF in normal mode. This is
        # only a partial budget, before diode, analog switch, MCU and board.
        check(200e-12 <= c + 40e-12 and c + 100e-12 < 600e-12,
              f"{j}.{pad} 的 CC 输入电容需复核")
        cmd = at(mcu,enable)
        controls = [r for r in devices("TPS2553") if at(r,3) == cmd]
        if not check(len(controls) == 1, f"{j}.{pad} 的 VCONN 使能接错"):
            continue
        feed, = controls
        join(v5, feed,1)
        join(gnd, feed,2)
        join(at(ctl,18), feed,4)
        component(at(feed,5), gnd)
        component(cmd, gnd)
        diode = component(at(feed,6), at(j,pad), "D")
        join(at(j,pad), diode,1)
        selnet = at(iso,sel)
        component(at(iso,dis), gnd)
        component(selnet, gnd, "C")
        component(selnet, gnd)
        check(any(at(d,1) == selnet and any(dest == cmd for _,dest in edges(at(d,2),"R"))
                  for d in devices("1N4148")), f"{j}.{pad} 的 VCONN 隔离选择未联动")
    notes[area].append(f"{j} 对应 {reg}、{ctl}、{mux} 和 {iso}。核对了双向阻断开关的共源接法、检测分压、CC 方向及 VCONN 两路开关和放电。")
vbus_nets = [at(j, "A4") for j in usb_c] + [at(j,1) for j in type_a] + [vin,v5,v33,v12,gnd]
check(len(set(vbus_nets)) == len(vbus_nets), f"VBUS 直连供电或相互短接 {vbus_nets}")
notes[area].append("CC 电容检查仅计外置电容及 TCPP02 正常模式下的 40 至 100 pF。"
                   "二极管、模拟开关、主控和走线还会增加电容，需量测总值及 PD 波形。")

area = "输入保护与稳压"
jack = at("J450",1)
join(gnd, "J450",2,3,4)
fuse, = devices("TPS26630")
join(jack, "Q450",1,2,3)
join(jack, fuse,5)
join(at("Q450",4), fuse,3)
join(at("Q450",5), fuse,1,2)
join(at(fuse,4), "Q451",1)
join(jack, "Q451",2)
join(at(fuse,3), "Q451",3)
join(gnd, fuse,8,25)
join(vin, fuse,17,18)
component(jack, gnd, "D")
check(len({jack, at(fuse,1), vin, gnd}) == 4, "输入保护被短接")
for ic, rail, lo, hi in [("U451",v5,4.75,5.25),("U452",v12,1.08,1.32),("U453",v33,3,3.6)]:
    check(ic in devices("LMR51450"), f"{ic} 需要核对反馈与引脚定义")
    join(vin, ic,10,11,12)
    join(gnd, ic,8,13)
    sw = at(ic,1)
    join(sw, ic,2,3)
    component(sw,rail,"L")
    component(sw, at(ic,4), "C")
    fb = at(ic,7)
    a, b = resistor(rail,fb), resistor(fb,gnd)
    v = .8 * (1 + a / b)
    check(lo <= v <= hi, f"{rail} 反馈电压异常 {v:g} V")
    notes[area].append(f"{ic} 经电感至 {rail}，按 0.8 V 基准和 {a/1e3:g}/{b/1e3:g} kΩ 分压估算 {v:.4f} V。")
notes[area].append("USB5744 的 VDD12 工作范围为 1.08 至 1.32 V。需在芯片焊盘复核含走线压降与纹波的端电压。")
for r in ["U451","U452"]:
    join(at(fuse,16), r,9)
join(at("U451",5), "U452",5)
component(at("U451",5), at("U453",9))

area = "状态灯"
leds = [ref for ref in parts if ref.startswith("LED") or parts[ref]["mpn"].startswith(("KT-0603", "XL-1608UYC"))]
leds_used = set()
for role, pin in [("电源",0),("故障",9),("主机",8),("A1",14),("A2",13),
                  ("C1",33),("C1 合同",34),("C2",25),("C2 合同",26)]:
    cathode = at(mcu,pin) if pin else gnd
    found = [r for r in leds if at(r,1) == cathode]
    if not check(len(found) == 1, f"{role} 灯驱动端 {cathode} 接到 {found}"):
        continue
    r, = found
    leds_used.add(r)
    lim = resistor(at(r,2), v33 if pin else v5)
    check(lim > 0, f"{role} 缺少串联限流")
    notes[area].append(f"{r} {role}（{mcu}.{pin}）" if pin else f"{r} 电源（V5）")
check(len(leds_used) == len(leds) == 9, f"独立指示灯数量异常 {leds_used}")
notes[area] = ["、".join(notes[area]) + "。"]

reversed_pairs = sum("反相" in s for s in links)
report = ["# 实脚连通检查", "",
          f"输入为 `build/parts.json` 中的 {len(parts)} 个器件、{len(nodes)} 个有名网络。"
          "重新运行 `bun run parts` 后执行 `python tools/electrical.py`。"
          "脚本以实物引脚号和无源器件两端查找连接。", ""]
errors = sum(map(len,failed.values()))
report += [f"**{errors} 项异常**" if errors else "**以下静态检查通过。**", ""]
for section in dict.fromkeys(["实脚与独立网络","USB 2.0 与 SuperSpeed", *notes, *failed]):
    report += [f"## {section}", ""]
    if failed.get(section):
        report += ["- " + e for e in failed[section]] + [""]
    if section == "实脚与独立网络":
        report += ["查找异网重号和只接到同一器件的命名网络。未命名的空脚只检查下列功能涉及的端子。", ""]
    if section == "USB 2.0 与 SuperSpeed":
        report += ["表内引脚顺序为正、负。每个 USB-C 口均检查 CC 两种方向和两排 D+/D−，"
                   "每条发送通道检查一对隔直电容。USB 2.0 禁止交换极性。"
                   f"SuperSpeed 反相段共 {reversed_pairs} 处，须通过链路训练和正反插验证。", "",
                   "| 链路 | 端点一 | 串联元件 | 端点二 | 极性 |","|---|---|---|---|---|", *links, ""]
    if not failed.get(section) and notes.get(section):
        report += [" ".join(notes[section]), ""]
report += ["## 范围和依据", "",
           "上述结果限于逻辑网络和标称参数。未测 PCB 连通、阻抗、信号完整性、热性能、负载阶跃或上电时序。"
           "未执行 USB 枚举、BC1.2、PD 协商、VCONN 或放电测试。连接及合同指示依赖另行提供的固件。", "",
           "物理引脚依据 [USB5744](https://ww1.microchip.com/downloads/en/DeviceDoc/USB5744-Data-Sheet-DS00001855G.pdf)、"
           "[USB5744 设计检查表](https://ww1.microchip.com/downloads/en/DeviceDoc/USB5744-Hardware-Design-Checklist-00002970A.pdf)、"
           "[GL3224 图 3.2](https://datasheet.lcsc.com/datasheet/pdf/5c4f88684f5251afc47f0c71b7afbb47.pdf?productCode=C157357)、"
           "[HD3SS3220](https://www.ti.com/lit/ds/symlink/hd3ss3220.pdf)、"
           "[HD3SS3212](https://www.ti.com/lit/ds/symlink/hd3ss3212.pdf)、"
           "[STM32G0B1](https://www.st.com/resource/en/datasheet/stm32g0b1cb.pdf) 和 "
           "[TCPP02-M18](https://www.st.com/resource/en/datasheet/tcpp02-m18.pdf)。"
           "CC 容量参考 [ST 的接收端说明](https://community.st.com/stm32-mcus-products-25/unable-to-sink-5v-over-usb-pd-148641)。", "",
           "电源依据 [TPS55289](https://www.ti.com/lit/ds/symlink/tps55289.pdf)、"
           "[TPS2557](https://www.ti.com/lit/ds/symlink/tps2557.pdf)、"
           "[INA190](https://www.ti.com/lit/ds/symlink/ina190.pdf)、"
           "[LMR51450](https://www.ti.com/lit/ds/symlink/lmr51450.pdf) 和 "
           "[TPS2663](https://www.ti.com/lit/ds/symlink/tps2663.pdf)。", ""]
out = Path("hardware/electrical.md")
out.parent.mkdir(exist_ok=True)
out.write_text("\n".join(report), encoding="utf-8")
for section, items in failed.items():
    for message in items:
        print(section, message)
print(f"{len(parts)} components, {len(nodes)} nets, {len(links)} paired links, {reversed_pairs} reversed, {errors} errors")
sys.exit(bool(errors))
