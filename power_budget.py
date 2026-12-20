"""Run python power_budget.py to reproduce all 16 simultaneous PDO combinations."""
from itertools import product
from math import sqrt

PDOS = [(5, 3), (9, 3), (15, 3), (20, 2.25)]
V5 = .8 * (1 + 54.2 / 10)
V33 = .6 * (1 + 45.3 / 10)


def copper(length_mm, width_mm, thickness_um, amps):
    resistance = 0.01724 * (1 + .00393 * (80 - 20)) * length_mm / width_mm / thickness_um
    area_mil2 = width_mm * thickness_um / .64516
    rise = (amps / (.048 * area_mil2 ** .725)) ** (1 / .44)
    print(f"{length_mm}mm x {width_mm}mm x {thickness_um}um @ {amps}A: "
          f"{resistance*1000:.2f}mOhm, {amps*resistance*1000:.1f}mV, "
          f"{amps**2*resistance:.3f}W, IPC-2221 external dT={rise:.1f}K")
    return resistance


def budget():
    r_in = .03 + .01 + .05 + copper(60, 4, 35, 6)
    copper(80, 3, 35, 4.5)
    copper(40, 2, 35, 3)
    p12 = 1.2 * 1.8
    p33 = V33 * 1.8
    p5 = V5 * (3 + 2 * .3 + .3) + p12 / .85
    print(f"1V2={p12:.3f}W 3V3={p33:.3f}W 5V={p5:.3f}W ({p5/V5:.3f}A)")
    fixed = p33 / .86 + p5 / .90 + .15
    print(f"Aux VIN24 load={fixed:.3f}W")
    print("C1/V C2/V  ports/W VIN24/W  input/A input/W losses+board/W")
    for (v1, i1), (v2, i2) in product(PDOS, repeat=2):
        ports = v1*i1 + v2*i2 + 15
        pin = fixed + (ports - 15 + .06 * (i1*i1 + i2*i2)) / .90
        amps = 2 * pin / (24 + sqrt(24**2 - 4*r_in*pin))
        print(f"{v1:4} {v2:4} {ports:8.2f} {pin:8.3f} {amps:8.3f} {24*amps:8.3f} {24*amps-ports:8.3f}")


if __name__ == "__main__":
    budget()
