"""Resolve footprint collisions on the Hub board before routing (KiCad Python)."""

from dataclasses import dataclass
from math import hypot

import pcbnew as pcb


@dataclass(frozen=True)
class Rect:
    left: int
    top: int
    right: int
    bottom: int

    def offset(self, x, y):
        return Rect(self.left + x, self.top + y, self.right + x, self.bottom + y)

    def forbidden(self, other):
        # Open set of translations of self that would overlap other.
        return Rect(other.left - self.right, other.top - self.bottom,
                    other.right - self.left, other.bottom - self.top)


def envelope(fp):
    if fp.GetReference().startswith("H"):
        r = pcb.FromMM(3.51)
        p = fp.GetPosition()
        return Rect(-r, -r, r, r).offset(p.x, p.y)
    boxes = [(pad.GetBoundingBox(), pcb.FromMM(0.2)) for pad in fp.Pads()]
    for item in fp.GraphicalItems():
        if isinstance(item, pcb.PCB_SHAPE) and item.GetLayer() in (
                pcb.F_CrtYd, pcb.F_Fab, pcb.F_SilkS):
            boxes.append((item.GetBoundingBox(), 0))
    return Rect(min(b.GetLeft() - d for b, d in boxes),
                min(b.GetTop() - d for b, d in boxes),
                max(b.GetRight() + d for b, d in boxes),
                max(b.GetBottom() + d for b, d in boxes))


def nearest(body, occupied):
    margin = pcb.FromMM(0.30)
    xmin, xmax = margin - body.left, pcb.FromMM(100) - margin - body.right
    ymin, ymax = margin - body.top, pcb.FromMM(80) - margin - body.bottom
    blocks = [body.forbidden(rect) for rect in occupied]
    # Between consecutive x boundaries the forbidden y intervals are constant.
    xs = {0, xmin, xmax}
    for rect in blocks:
        xs.update((rect.left, rect.right))
    best = None
    for x in sorted(xs, key=lambda x: (abs(x), x)):
        if best and x*x >= best[0]:
            break
        if not xmin <= x <= xmax:
            continue
        lower = ymin
        intervals = sorted((r.top, r.bottom) for r in blocks if r.left < x < r.right)
        for top, bottom in intervals + [(ymax, ymax)]:
            upper = min(top, ymax)
            if lower <= upper:
                y = min(upper, max(0, lower))
                candidate = (x*x + y*y, x, y)
                if not best or candidate < best:
                    best = candidate
            lower = max(lower, bottom)
            if lower > ymax:
                break
    if best is None:
        raise ValueError(f"No free region for {body}")
    return best[1:]


def place(board):
    occupied = {}
    movable = []
    for fp in board.GetFootprints():
        ref = fp.GetReference()
        body = envelope(fp)
        if fp.IsLocked() or ref.startswith("H") or (
                ref.startswith("J") and not ref.startswith("J3")):
            for other, rect in occupied.items():
                conflict = body.forbidden(rect)
                if conflict.left < 0 < conflict.right and conflict.top < 0 < conflict.bottom:
                    print(f"Fixed placement conflict: {ref}, {other}")
            occupied[ref] = body
        else:
            area = (body.right - body.left) * (body.bottom - body.top)
            priority = next((i for i, group in enumerate(("ULY", "DQ", "C")) if ref[0] in group), 3)
            movable.append((priority, -area, ref, fp, body))

    moved = []
    for _, _, ref, fp, body in sorted(movable):
        dx, dy = nearest(body, occupied.values())
        if dx or dy:
            fp.Move(pcb.VECTOR2I(dx, dy))
            moved.append((hypot(dx, dy) / pcb.FromMM(1), ref))
        occupied[ref] = body.offset(dx, dy)
    print(f"Moved {len(moved)} footprints. Largest displacements (mm):",
          ", ".join(f"{ref} {d:.2f}" for d, ref in sorted(moved, reverse=True)[:10]))
