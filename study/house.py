"""Pine Ledge massing and openings, in feet. The downhill elevation faces -Y."""

from collections import defaultdict
from math import hypot
from random import Random

import bpy


def build(m):
    batches = defaultdict(lambda: ([], []))
    rng = Random(36)
    boards = ("wood", "wood", "wood", "wood2", "wood3")

    def solid(material, front, back=None):
        vertices, faces = batches[material]
        start = len(vertices)
        vertices.extend(front)
        ring = list(range(start, len(vertices)))
        faces.append(ring)
        if back is not None:
            vertices.extend(back)
            n = len(ring)
            faces.append([i + n for i in reversed(ring)])
            for i, j in zip(ring, ring[1:] + ring[:1]):
                faces.append((j, i, i + n, j + n))

    def profile(material, polygon, y0, y1):
        solid(material, [(x, y0, z) for x, z in polygon], [(x, y1, z) for x, z in polygon])

    def box(material, x0, x1, y0, y1, z0, z1):
        profile(material, [(x0, z0), (x1, z0), (x1, z1), (x0, z1)], y0, y1)

    def wall(length, side, levels):
        # Local U runs around the building, V points into the room.
        def part(material, a, b, near, far, low, high):
            x0, y0 = side(a, near)
            x1, y1 = side(b, far)
            box(material, min(x0, x1), max(x0, x1), min(y0, y1), max(y0, y1), low, high)

        for bottom, top, openings in levels:
            masonry = bottom < 0

            def infill(material, start, end, outer, inner, lo, hi):
                if end <= start:
                    return
                cursor = start
                for a, b, sill, head, _ in openings:
                    if b <= cursor or a >= end or hi <= sill or lo >= head:
                        continue
                    if a > cursor:
                        part(material, cursor, a, outer, inner, lo, hi)
                    left, right = max(a, cursor), min(b, end)
                    if lo < sill:
                        part(material, left, right, outer, inner, lo, sill)
                    if hi > head:
                        part(material, left, right, outer, inner, head, hi)
                    cursor = right
                if cursor < end:
                    part(material, cursor, end, outer, inner, lo, hi)

            infill("mortar" if masonry else "interior", 0, length, .055, .5, bottom, top)
            if masonry:
                # Nominal 16 by 8 inch running bond with 3/8 inch mortar joints.
                for row in range(round((top - bottom) * 1.5)):
                    z = bottom + row * 2 / 3
                    for col in range(int(length * .75) + 2):
                        x = (2 * col - row % 2) * 2 / 3
                        infill("block", max(0, x + .0156), min(length, x + 1.3177),
                               0, .065, z + .0156, z + .651)
            else:
                for col in range(2 * length):
                    infill(rng.choice(boards), col / 2 + .004, col / 2 + .496,
                           0, .065, bottom, top)

            for a, b, sill, head, panes in openings:
                for z in (sill, head - .14):
                    part("steel", a, b, -.065, .43, z, z + .14)
                for i in range(panes + 1):
                    x = a + .07 + i * (b - a - .14) / panes
                    part("steel", x - .07, x + .07, -.05, .34, sill + .14, head - .14)
                solid("glass", [(*side(u, .13), z) for u, z in
                                ((a, sill), (b, sill), (b, head), (a, head))])

        for z, h in ((9.5, .42), (20, .5)):
            part("steel", 0, length, -.085, .12, z, z + h)

    # A1 and A2 are mirrored here: the viewer stands downhill, facing uphill.
    base = -7 / 6
    front = (
        (base, 9.5, [(9.5, 13, 0, 7.5, 1), (15, 20, 2, 7.5, 2),
                     (22, 27, 2, 7.5, 2), (29, 34, 2, 7.5, 2)]),
        (9.5, 20, [(3.5, 11.5, 12, 17.75, 3), (16, 22, 12, 17.75, 2), (28, 34, 12, 17.75, 2)]),
        (20, 29.5, [(4, 11, 22.5, 28, 2), (14, 22, 20.5, 28, 2),
                    (24, 30, 20.5, 28, 2), (30.7, 34.7, 22.5, 28, 2)]),
    )
    right = (
        (base, 9.5, [(4.8, 9.2, 1.5, 7.5, 1)]),
        (9.5, 20, [(2, 4, 12, 17.75, 1), (6.8, 8.8, 12, 17.75, 1)]),
        (20, 29.5, [(1.2, 4, 22.5, 28, 1), (11.4, 14.2, 22.5, 28, 1)]),
    )
    left = (
        (base, 9.5, []),
        (9.5, 20, [(12, 14, 12, 17.75, 1), (22.2, 23.7, 12, 17.75, 1)]),
        (20, 29.5, [(18.5, 21.5, 23.5, 28, 1)]),
    )
    rear = (
        (base, 9.5, []),
        (9.5, 20, [(5, 9, 12, 17.75, 2), (13, 16.5, 10, 17.75, 1),
                   (19.5, 22.5, 14, 17.75, 1), (28, 30.5, 14, 17.75, 1)]),
        (20, 29.5, []),
    )
    wall(36, lambda u, v: (u, v), front)
    wall(25, lambda u, v: (36 - v, u), right)
    wall(36, lambda u, v: (36 - u, 25 - v), rear)
    wall(25, lambda u, v: (v, 25 - u), left)

    def pitch(x):
        return 37.5 - abs(x - 18) * 8 / 18

    profile("wood", [(0, 29.5), (36, 29.5), (18, 37.5)], 24.5, 25)
    for col in range(72):
        a = col / 2 + .004
        b = a + .492
        def top(x):
            return 30.1 if 12 <= col < 60 else pitch(x)
        profile(rng.choice(boards), [(a, 29.5), (b, 29.5), (b, top(b)), (a, top(a))], 0, .45)
    box("steel", 6, 30, -.05, .4, 30.1, 30.31)
    for x in range(6, 31, 4):
        box("steel", x - .09, x + .09, -.05, .4, 30.31, pitch(x))
        if x < 30:
            solid("glass", [(x, .13, 30.31), (x + 4, .13, 30.31),
                            (x + 4, .13, pitch(x + 4)), (x, .13, pitch(x))])

    # Sloped roof planes, fascia boards, raised standing seams and ridge cap.
    for a, b in ((-1.6, 18), (18, 37.6)):
        def roof_strip(material, y0, y1, low, high):
            profile(material, [(a, pitch(a) + low), (b, pitch(b) + low),
                               (b, pitch(b) + high), (a, pitch(a) + high)], y0, y1)
        roof_strip("wood", -1.65, 26.65, -.18, .25)
        roof_strip("metal", -1.8, 26.8, .25, .39)
        for y in (-1.82, 26.65):
            roof_strip("steel", y, y + .17, -.51, .4)
        for seam in range(22):
            y = -1.5 + seam * 4 / 3
            roof_strip("metal", y, y + .048, .39, .51)
    for x in (-1.68, 37.48):
        box("steel", x, x + .2, -1.82, 26.82, 28.27, 29.2)
    box("metal", 17.83, 18.17, -1.83, 26.83, 37.8, 38.05)

    # Two equal structural bays. Only the three main posts continue to grade.
    for x in (12, 24, 36):
        box("block", x - .6, x + .6, -12.6, -11.4, -4.5, -2.05)
        box("steel", x - .37, x + .37, -12.37, -11.63, -2.05, 19.25)
        for direction in (-1, 1):
            if 12 <= x + direction * 5 <= 36:
                start = min(x, x + direction * 5)
                end = start + 5
                z0, z1 = (14, 19.25) if direction > 0 else (19.25, 14)
                offset = hypot(5, 5.25) * .28 / 5
                profile("steel", [(start, z0 - offset), (end, z1 - offset),
                                  (end, z1 + offset), (start, z0 + offset)], -12.3, -11.7)
    box("steel", 11.63, 36.37, -12.37, -11.63, 19.2, 20.33)
    for i in range(19):
        x = 12 + i * 4 / 3
        box("steel", x - .11, x + .11, -11.63, 0, 19.45, 20.33)
    box("floor", 11.63, 36.37, -12.37, 0, 20.33, 20.5)
    box("snow", 11.7, 36.3, -12.32, -1.5, 20.5, 20.58)
    for x in (12, 36):
        box("steel", x - .18, x + .18, -11.63, 0, 19.2, 20.45)
        box("steel", x - .09, x + .09, -12, 0, 23.75, 23.92)
        for i in range(1, 37):
            y = -12 + i / 3
            r = .08 if i % 18 == 0 else .024
            box("steel", x - r, x + r, y - r, y + r, 20.5, 23.75)
    box("steel", 11.91, 36.09, -12.09, -11.91, 23.75, 23.92)
    for i in range(73):
        x = 12 + i / 3
        r = .08 if i % 18 == 0 else .024
        box("steel", x - r, x + r, -12 - r, -12 + r, 20.5, 23.75)

    for z in (0, 10, 20.5):
        box("floor", .48, 35.52, .48, 24.52, z - .4, z)
        box("interior", .48, 35.52, .48, 24.52, z - .55, z - .4)
    box("interior", .5, 35.5, 19.45, 20, 0, 9.45)
    box("interior", .5, 35.5, 12, 12.4, 10, 19.95)
    for x in (13.5, 24.75):
        box("interior", x - .16, x + .16, .5, 12, 10, 19.95)
    box("interior", .5, 35.5, 15, 15.4, 20.5, 29.5)
    profile("interior", [(.5, 29.5), (35.5, 29.5), (18, 37.5)], 15, 15.4)
    for x in (7, 19, 30):
        for y, z in ((8, 9.4), (6, 19.9), (6, 28.6)):
            box("lamp", x - .8, x + .8, y - .55, y + .55, z - .22, z)
    for x in (7, 19, 30):
        box("floor", x - 3.2, x + 3.2, 3, 8, 10, 11.4)
        box("interior", x - 3.3, x + 3.3, 2.9, 8.1, 11.4, 12.3)
    box("floor", 15.8, 19.2, 4, 11, 23.05, 23.25)
    for x in (16, 19):
        for y in (4.2, 10.8):
            box("floor", x - .1, x + .1, y - .1, y + .1, 20.5, 23.05)
    box("interior", 24, 27, 3, 11, 20.5, 22)
    box("interior", 24, 24.7, 3, 11, 22, 23.1)
    box("floor", 6.7, 10.1, 3.5, 10, 20.5, 23.5)

    for key, (vertices, faces) in batches.items():
        mesh = bpy.data.meshes.new("Pine Ledge " + key)
        mesh.from_pydata(vertices, [], faces)
        mesh.materials.append(m[key])
        mesh.update()
        bpy.context.collection.objects.link(bpy.data.objects.new(mesh.name, mesh))
