"""Run python power_budget.py after dc_drop.py for the routed-board estimate."""
from itertools import product
from math import sqrt
from pathlib import Path

PDOS = [(5, 3), (9, 3), (15, 3), (20, 2.25)]
V5 = .8 * (1 + 54.2 / 10)
V33 = .6 * (1 + 45.3 / 10)


def budget():
    for top in (54200, 55000):
        low = .792 * (1 + top*.999/10010) - top*1.001*1e-7
        high = .808 * (1 + top*1.001/9990) + top*1.001*1e-7
        print(f"Rtop={top}ohm: {low:.5f}..{high:.5f}V, A distribution allowance {(low-4.75-1.5*.135)*1000:.2f}mV")
    rows = {}
    report = Path(__file__).parent / "docs" / "dc-drop.md"
    for line in report.read_text(encoding="utf-8-sig").splitlines():
        if line.startswith("|") and line.endswith("|"):
            fields = line.strip("|").split("|")
            if len(fields) == 7 and fields[3][:1].isdigit():
                net, _, sink, amps, _, mv, watts = fields
                rows[net, sink] = float(amps), float(mv)/1000, float(watts)

    def loss(*nets):
        return sum(watts for (net, _), (_, _, watts) in rows.items() if net in nets)

    dc_amps = rows["DC_IN", "F100.1"][0]
    dc_loss = loss("DC_IN", "DC_PROT", "DC_SRC", "VIN24")
    r_in = .03 + .01 + .05 + dc_loss / dc_amps**2
    print(f"DC copper {dc_loss:.4f}W at {dc_amps}A, total R={r_in*1000:.3f}mOhm")
    print(f"5V+A copper {loss('+5V','A1_VBUS','A2_VBUS'):.4f}W, 1V2 copper {loss('+1V2'):.4f}W")
    pd_r = []
    for n in (1, 2):
        drop = rows["+5V", f"U80{n+1}.1"][1] + rows[f"A{n}_VBUS", f"J80{n+1}.1"][1]
        print(f"A{n}: typical {V5-drop-1.5*.085:.5f}V, max Ron {V5-drop-1.5*.135:.5f}V")
        print(f"U40{n}: {1.2-rows['+1V2', f'U40{n}'][1]:.5f}V")
        copper = loss(*(f"PD{n}_{suffix}" for suffix in ("OUT","IN","FUSED","VBUS"))) / 9
        pd_r.append(copper + .020 + .045)
        print(f"C{n}: copper={1000*copper:.3f}mOhm, path loss at 3A={9*pd_r[-1]:.4f}W, "
              f"nearest CDC code={round(pd_r[-1]/.02)}")
    p12 = 1.2 * 1.8
    p33 = V33 * 1.8
    # Hold the U103 output power constant at the input voltage from the mesh.
    p5 = V5 * (3 + 2 * .3 + .3 + p12 / .85 / (V5 - rows["+5V","U103.1"][1]))
    print(f"1V2={p12:.3f}W 3V3={p33:.3f}W 5V={p5:.3f}W ({p5/V5:.3f}A)")
    fixed = p33 / .86 + p5 / .90 + .15
    print(f"Aux VIN24 load={fixed:.3f}W")
    print("C1/V C2/V target/W VIN24/W  input/A input/W spare/W")
    for (v1, i1), (v2, i2) in product(PDOS, repeat=2):
        ports = v1*i1 + v2*i2 + 15
        pin = fixed + (ports - 15 + pd_r[0]*i1**2 + pd_r[1]*i2**2) / .90
        amps = 2 * pin / (24 + sqrt(24**2 - 4*r_in*pin))
        print(f"{v1:4} {v2:4} {ports:8.2f} {pin:8.3f} {amps:8.3f} {24*amps:8.3f} {144-24*amps:8.3f}")


if __name__ == "__main__":
    budget()
