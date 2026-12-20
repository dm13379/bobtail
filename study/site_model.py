"""Terrain in feet, rising from the studio doors toward the entry."""

from math import cos, sin, tau
from random import Random

import bpy


def _grade(x, y):
    # Keep the walkout and deck footings on grade while the lake side drops away.
    slope = min(y, 0) * (2.15 / 12) + max(0, min(y, 25)) * (9.85 / 25)
    slope += max(y - 25, 0) * .17 - max(-x - 3, 0) * .84
    slope += max(x - 39, 0) * .14
    distance = max(0, -x, x - 36, -12 - y, y - 25)
    drift = .9 * sin(.14 * x + .24 * y) + 1.7 * cos(.06 * x - .13 * y)
    ripple = .09 * cos(.75 * x + .33 * y) * sin(.83 * y)
    return slope - .25 + min(1, distance / 16) * drift + ripple


def _mesh(name, vertices, faces, materials):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(vertices, [], [face for face, slot in faces])
    for mat in materials:
        mesh.materials.append(mat)
    mesh.polygons.foreach_set('material_index', [slot for face, slot in faces])
    mesh.update()
    return mesh


def _place(mesh, location=(0, 0, 0)):
    obj = bpy.data.objects.new(mesh.name, mesh)
    bpy.context.scene.collection.objects.link(obj)
    obj.location = location
    return obj


def _landscape(m, rng):
    xs = [*range(-115, -15, 2), *[i / 2 for i in range(-30, 106)], *range(53, 185, 2)]
    ys = [*range(-136, -24, 2), *[i / 2 for i in range(-48, 66)], *range(33, 180, 2)]
    vertices = [(x, y, _grade(x, y)) for y in ys for x in xs]
    stride = len(xs)
    faces = [((i, i + 1, i + stride + 1, i + stride), 0)
             for y in range(len(ys) - 1) for i in range(y * stride, (y + 1) * stride - 1)]
    hill = _mesh('Snow slope', vertices, faces, [m['snow']])
    for poly in hill.polygons:
        poly.use_smooth = True
    _place(hill)

    water = [(x, y, -34) for x, y in [(-850, -320), (480, -320), (480, 885), (-850, 885)]]
    _place(_mesh('Lake', water, [((0, 1, 2, 3), 0)], [m['lake']]))
    # Stagger the two ridges in depth so the closer one slopes into the lake.
    for depth, height, start in [(610, 153, -550), (335, 83, -140)]:
        vertices, faces = [], []
        for u in range(start, 551, 5):
            crest = height * (.72 + .18 * sin(.043 * u) + .09 * cos(.089 * u))
            crest = crest * min(1, (u - start) / 115) + rng.uniform(-5, 5)
            for row in range(13):
                v = depth + 12 * row + 24 * cos(.064 * u) + rng.uniform(-4, 4)
                z = -45 + (crest + 45) * row / 12 + rng.uniform(-5, 5)
                i = len(vertices)
                vertices.append((.848 * u - .53 * v, .53 * u + .848 * v, z))
                if u > start and row:
                    snow = int(z > .49 * height + 12 * sin(u * .15) + rng.uniform(-7, 7))
                    faces.append(((i - 14, i - 1, i, i - 13), snow))
        _place(_mesh('Granite ridge', vertices, faces, [m['mountain'], m['snow']]))


def _fir(m, rng):
    """Radial boughs with a raised, partially snow-covered center."""
    vertices, faces = [], []
    for z, radius in [(-.03, .014), (.62, .006), (1, .0005)]:
        for j in range(8):
            angle = tau * j / 8
            vertices.append((radius * cos(angle), radius * sin(angle), z))
    for i in range(16):
        j = i + 1 if i % 8 != 7 else i - 7
        faces.append(((i, j, j + 8, i + 8), 0))

    base = rng.uniform(.11, .33)
    for level in range(24):
        h = base + (.993 - base) * level / 23
        turn = rng.uniform(0, tau)
        for k in range(8):
            if rng.random() < .13:
                continue
            angle = turn + tau * k / 8 + rng.uniform(-.24, .24)
            dx, dy = cos(angle), sin(angle)
            length = rng.uniform(.106, .164) * (1.01 - h) ** .68
            load = rng.uniform(.2, 1)
            drop = rng.uniform(.18, .49)
            for section in range(9):
                t = section / 8
                width = length * (.3 - .29 * t) * rng.uniform(.68, 1.5)
                y = length * t
                z = h - y * (drop + .19 - .3 * t) + rng.uniform(-.004, .004)
                snow = load > rng.random() and section > 1
                for j, offset in enumerate((-1, -.56, 0, .56, 1)):
                    x = offset * width * rng.uniform(.76, 1.24)
                    tip = y + abs(x) * rng.uniform(.2, .88)
                    i = len(vertices)
                    vertices.append((dx * tip - dy * x, dy * tip + dx * x, z - abs(x) * .63))
                    if section and j:
                        slot = 2 if snow and j in (2, 3) else 1
                        faces.append(((i - 6, i - 1, i, i - 5), slot))
    return _mesh('Sierra fir', vertices, faces, [m['trunk'], m['pine'], m['snow']])


def build(m):
    rng = Random(737)
    _landscape(m, rng)
    firs = [_fir(m, rng) for _ in range(7)]

    def plant(x, y, height):
        obj = _place(rng.choice(firs), (x, y, _grade(x, y)))
        spread = height * rng.uniform(.75, 1.12)
        obj.scale = (spread, spread, height)
        obj.rotation_euler.z = rng.uniform(0, tau)

    for tree in [(-10, -12, 59), (-13, -7, 27), (-17, 15, 32),
                 (-9, 29, 34), (-14, 33, 49), (47, 24, 53), (49, 16, 23),
                 (53, 21, 33), (59, 9, 56), (64, 5, 29)]:
        plant(*tree)
    # Leave an opening on the lake side and include trees behind the camera
    # for the views reflected in the downhill glazing.
    for x0, x1, y0, y1 in [(-26, 93, 38, 110), (73, 118, -4, 37),
                           (-17, 16, -100, -45), (139, 173, -108, -28)]:
        for x in range(x0, x1, 9):
            for y in range(y0, y1, 10):
                if rng.random() > .2:
                    plant(x + rng.uniform(-4, 4), y + rng.uniform(-4, 4), rng.uniform(22, 65))
