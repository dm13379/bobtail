"""Quasi-static odd-mode microstrip estimate for JLC04161H-7628.

Run python tools/diff_impedance.py WIDTH GAP (mm), optionally with --sweep
to solve for 90 ohms at fixed gaps and pitches. Requires NumPy and SciPy.

The rectangular copper and rectangular mask overcoat are nominal, with
side coating equal to top coating. No adjacent pours, etch bias, loss,
dispersion, bends, vias or plane cutouts. A two-dimensional uniform section
cannot establish the impedance of the assembled channel.
"""

import argparse
import math

import numpy as np
from scipy.constants import c, epsilon_0
from scipy.optimize import brentq
from scipy.sparse import coo_matrix
from scipy.sparse.linalg import spsolve

# https://jlcpcb.com/features/4-layer-pcb and https://jlcpcb.com/impedance
H, T, ER = 0.2104, 0.035, 4.4
MASK_BASE, MASK_TOP, MASK_ER = 0.03048, 0.01524, 3.8


def mesh(breaks, step, extent):
    """Place nodes on all material interfaces, denser near copper corners."""
    sections = []
    for a, b in zip(breaks, breaks[1:]):
        n = math.ceil((b - a) / step)
        sections.append(a + (b - a) * (1 - np.cos(np.pi * np.arange(n) / n)) / 2)
    # Expand into the far field, with zero normal flux at the outer boundary.
    tail = [breaks[-1]]
    spacing = step / 2
    while tail[-1] < extent:
        tail.append(tail[-1] + spacing)
        spacing *= 1.15
    return np.concatenate([*sections, tail])


def odd_capacitance(x, y, copper, er):
    """Nodal finite volumes. Each cell contributes half an edge conductance."""
    dx, dy = np.diff(x)[None, :], np.diff(y)[:, None]
    gx, gy = er * dy / (2 * dx), er * dx / (2 * dy)
    gx = np.pad(gx, ((0, 1), (0, 0))) + np.pad(gx, ((1, 0), (0, 0)))
    gy = np.pad(gy, ((0, 0), (0, 1))) + np.pad(gy, ((0, 0), (1, 0)))
    nodes = np.arange(copper.size).reshape(copper.shape)
    i = np.concatenate((nodes[:, :-1].ravel(), nodes[:-1].ravel()))
    j = np.concatenate((nodes[:, 1:].ravel(), nodes[1:].ravel()))
    g = np.concatenate((gx.ravel(), gy.ravel()))
    rows = np.concatenate((i, j, i, j))
    cols = np.concatenate((i, j, j, i))
    laplace = coo_matrix((np.concatenate((g, g, -g, -g)), (rows, cols))).tocsr()

    # Odd mode: centre plane and reference plane at 0 V, one strip at +1 V.
    free = ~copper
    free[:, 0] = free[0, :] = False
    free = free.ravel()
    voltage = copper.ravel().astype(float)
    voltage[free] = spsolve(laplace[free][:, free], -(laplace @ voltage)[free])
    return epsilon_0 * np.sum(g * np.square(voltage[i] - voltage[j]))


def odd_mode(width, gap, step=0.005, extent=6.0):
    if width <= 0 or gap <= 2 * MASK_TOP:
        raise ValueError("Expected positive width and separate mask overcoats")
    left = gap / 2
    right = left + width
    x = mesh([0, left - MASK_TOP, left, right, right + MASK_TOP], step, extent)
    y = mesh([-H, 0, MASK_BASE, T, T + MASK_TOP], step, extent)
    copper = ((left <= x) & (x <= right)) & ((0 <= y) & (y <= T))[:, None]
    xm = (x[1:] + x[:-1]) / 2
    ym = (y[1:] + y[:-1])[:, None] / 2
    coated = (left - MASK_TOP < xm) & (xm < right + MASK_TOP)
    mask = (ym < MASK_BASE) | (coated & (ym < T + MASK_TOP))
    er = np.where(ym < 0, ER, np.where(mask, MASK_ER, 1.0))
    loaded = odd_capacitance(x, y, copper, er)
    vacuum = odd_capacitance(x, y, copper, 1.0)
    return 2 / (c * math.sqrt(loaded * vacuum)), math.sqrt(loaded / vacuum) / c * 1e9


def impedance(width, gap, step=0.005, extent=6.0):
    return odd_mode(width, gap, step, extent)[0]


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("width", type=float)
    parser.add_argument("gap", type=float)
    parser.add_argument("--sweep", action="store_true")
    args = parser.parse_args()
    if args.sweep:
        print("width_mm  gap_mm    pitch_mm   Zdiff_ohm")
        for pitch in [0.35, 0.4, 0.5]:
            gap = brentq(lambda g: impedance(pitch - g, g) - 90, 0.05, 0.25, xtol=1e-5)
            print(f"{pitch-gap:.5f}   {gap:.5f}   {pitch:.5f}    {impedance(pitch-gap, gap):.3f}")
        for gap in [0.125, 0.15, 0.17]:
            width = brentq(lambda w: impedance(w, gap) - 90, 0.1, 0.45, xtol=1e-5)
            print(f"{width:.5f}   {gap:.5f}   {width+gap:.5f}    {impedance(width, gap):.3f}")
    print(f"width={args.width} mm gap={args.gap} mm")
    for step, extent in [(0.01, 6), (0.005, 6), (0.0025, 6), (0.0025, 12)]:
        z = impedance(args.width, args.gap, step, extent)
        print(f"mesh={step} mm extent={extent} mm Zdiff={z:.4f} ohm")
