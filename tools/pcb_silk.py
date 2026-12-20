"""Functional silkscreen for the two faces of Bobtail. Coordinates in mm."""

from math import cos, radians, sin


def silk(parts: list[dict]) -> str:
    art = []
    occupied = {"F": [], "B": []}

    def label(side, x, y, text, *, size=1, angle=0):
        mirror = "(justify mirror)" if side == "B" else ""
        art.append(f'(gr_text "{text}" (at {x} {y} {angle}) (layer "{side}.SilkS") '
                   f'(effects (font (size {size} {size * .9:.3f}) '
                   f'(thickness {size * .16:.3f})) {mirror}))')
        w, h = size * (len(text) + .25), 1.4 * size
        occupied[side].append((x, y, h, w) if angle else (x, y, w, h))

    def line(side, x1, y1, x2, y2, width=.16):
        art.append(f'(gr_line (start {x1:.4f} {y1:.4f}) (end {x2:.4f} {y2:.4f}) '
                   f'(stroke (width {width}) (type solid)) (layer "{side}.SilkS"))')

    def circle(side, x, y, r, fill="no"):
        art.append(f'(gr_circle (center {x:.4f} {y:.4f}) (end {x+r:.4f} {y:.4f}) '
                   f'(stroke (width 0.16) (type solid)) (fill {fill}) (layer "{side}.SilkS"))')

    # Centre-positive DC symbol at the jack.
    circle("F", 19.8, 1.9, .74)
    circle("F", 24.2, 1.9, .74)
    line("F", 19.45, 1.9, 20.15, 1.9)
    line("F", 23.85, 1.9, 24.55, 1.9)
    line("F", 24.2, 1.55, 24.2, 2.25)
    line("F", 20.54, 1.9, 21.3, 1.9)
    art.append('(gr_arc (start 22.42 2.46) (mid 21.3 1.9) (end 22.42 1.34) '
               '(stroke (width 0.16) (type solid)) (layer "F.SilkS"))')
    circle("F", 22, 1.9, .16, "yes")
    line("F", 22, 1.9, 23.46, 1.9)
    occupied["F"].append((22, 1.9, 6, 1.8))
    label("F", 22.25, 4.1, "24V 6A")
    label("F", 2.2, 18.8, "+")
    label("F", 27, 4.1, "PWR")
    label("F", 58.2, 2, "HOST")
    label("F", 58.2, 4.1, "DATA ONLY")
    label("F", 68.2, 14.7, "FLT")
    label("F", 63.1, 7, "SWD", angle=90)
    art.append('(gr_poly (pts (xy 63 1.42) (xy 63.95 1.92) (xy 63 2.42)) '
               '(stroke (width 0.16) (type solid)) (fill yes) (layer "F.SilkS"))')
    for i, signal in enumerate(("3V3", "DIO", "GND", "CLK", "RST")):
        label("F", 68.7, round(1.92 + 2.54 * i, 2), signal)

    # LED legends are on the component side, ratings under the sockets.
    label("B", 46, 1.9, "DATA ONLY")
    label("B", 98, 23, "SD", size=1.35, angle=90)
    label("F", 95.5, 40.4, "SD")
    art.append('(gr_poly (pts (xy 97.7 39.9) (xy 98.65 40.4) (xy 97.7 40.9)) '
               '(stroke (width 0.16) (type solid)) (fill yes) (layer "F.SilkS"))')
    for i, dx in enumerate((0, 22), 1):
        label("F", 21.5 + dx, 74.55, f"C{i}")
        label("F", 24.15 + dx, 74.55, "PD")
        label("F", 69.8 + dx, 74.55, f"A{i}")
        label("B", 15 + dx, 73.3, f"C{i} 45W")
        label("B", 61 + dx, 78.65, f"A{i} 5V 1.5A")
        label("B", 56.4 + dx, 72.4, "+")
    label("B", 31.5, 2.1, "BOBTAIL", size=1.8)
    label("B", 31.5, 4.5, "USB 5 Gb/s")

    # Face-up port key and rail identification for bring-up.
    label("F", 80.4, 47, "BOBTAIL", size=2.1)
    label("F", 92.4, 47.4, "5 Gb/s", size=1.25)
    line("F", 74.5, 49.3, 95.5, 49.3, .25)
    label("F", 77.4, 51.8, "C1  C2", size=1.15)
    label("F", 89, 51.8, "PD  45W", size=1.15)
    label("F", 77.4, 54.6, "A1  A2", size=1.15)
    label("F", 89, 54.6, "CDP  5V  1.5A", size=1.15)
    label("F", 46, 33.25, "HUB 1")
    label("F", 72.4, 48, "HUB 2", angle=90)
    label("F", 60.8, 30, "GL3224", angle=90)
    label("B", 41.25, 57, "STM32G0B1")
    label("F", 12, 16.4, "5V")
    label("F", 29.4, 16.4, "1V2")
    label("B", 16.3, 16.4, "3V3")
    label("F", 10.55, 36, "PD 1")
    label("F", 31.05, 36, "PD 2")

    # Marker candidates follow the pin, including a face flip before rotation.
    markers = []
    for part in parts:
        side = part.get("side", "F")
        rot = radians(part.get("rot", 0))
        c, s = round(cos(rot)), round(sin(rot))
        x, y = part["x"], part["y"]
        width, height = part["body"]
        occupied[side].append((x, y, height, width) if s else (x, y, width, height))
        for pad in part["pads"]:
            u, v = pad["x"] * (-1 if side == "B" else 1), pad["y"]
            dx, dy = c * u - s * v, s * u + c * v
            w, h = (pad["h"], pad["w"]) if s else (pad["w"], pad["h"])
            for face in ("FB" if pad.get("drill") else side):
                occupied[face].append((x + dx, y + dy, w, h))
            if pad["id"] != "1":
                continue
            ref = part["ref"]
            bar = ref.startswith("LED") or (
                ref.startswith("D") and (pad.get("label") == "K" or (pad["net"] or "").startswith("LED_"))
            )
            if bar or ref.startswith(("U", "Q")) or (ref.startswith("D") and len(part["pads"]) > 2):
                markers.append((side, x + dx, y + dy, w, h, dx, dy, bar))

    for face, x, y, w, h, dx, dy, bar in markers:
        offsets = [(1 if dx > 0 else -1, 0), (0, 1 if dy > 0 else -1)]
        if abs(dx) < abs(dy):
            offsets.reverse()
        if dx and dy:
            offsets.append((1 if dx > 0 else -1, 1 if dy > 0 else -1))
        for a, b in offsets[:1] if bar else offsets:
            gap = .34 if bar else .42
            u, v = x + a * (w / 2 + gap), y + b * (h / 2 + gap)
            mw, mh = (.16 + abs(b) * .8, .16 + abs(a) * .8) if bar else (.44, .44)
            if not (.4 < u < 99.6 and .4 < v < 79.6):
                continue
            if any(abs(u - px) < (mw + pw) / 2 + .17 and abs(v - py) < (mh + ph) / 2 + .17
                   for px, py, pw, ph in occupied[face]):
                continue
            if bar:
                line(face, u - b * .4, v - a * .4, u + b * .4, v + a * .4)
            else:
                circle(face, u, v, .14, "yes")
            occupied[face].append((u, v, mw, mh))
            break
    return "\n".join(art)
