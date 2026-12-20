"""Reinforce outer-layer power routes without splitting inner reference planes."""
from collections import defaultdict

import pcbnew as pcb

mm = pcb.FromMM

# Target total copper width. Keep the high-dV/dt switch nodes compact.
WIDTHS = {
    "+1V2": 1.2, "+3V3": 1.2, "A1_VBUS": 2, "A2_VBUS": 2,
    "SW12": .75, "SW33": .75, "SW5": 1.2,
    **{f"PD{i}_{pin}": width for i in (1, 2)
       for pin, width in (("SW1", 1), ("SW2", 1), ("IN", 2), ("OUT", 2),
                          ("FUSED", 2), ("VBUS", 2))},
    "DC_IN": 4, "DC_SRC": 4, "DC_PROT": 4, "VIN24": 4, "+5V": 6,
}


def reinforce(board):
    for layer in (pcb.F_Cu, pcb.B_Cu):
        outlines = defaultdict(pcb.SHAPE_POLY_SET)
        pairs = pcb.SHAPE_POLY_SET()
        segments = defaultdict(list)
        for track in board.GetTracks():
            if isinstance(track, pcb.PCB_VIA) or track.GetLayer() != layer:
                continue
            name = track.GetNetname()
            if name in WIDTHS:
                clearance = max(0, (mm(WIDTHS[name]) - track.GetWidth()) // 2)
                poly = outlines[name]
                segments[name].append(pcb.SEG(track.GetStart(), track.GetEnd()))
            elif name.endswith(("_N", "_P")) and board.FindNet(name[:-1]+"P") and board.FindNet(name[:-1]+"N"):
                clearance = mm(.63)
                poly = pairs
            else:
                continue
            track.TransformShapeToPolygon(poly, layer, clearance, mm(.02), pcb.ERROR_OUTSIDE)
        pairs.Simplify()
        for priority, name in enumerate(WIDTHS, 1):
            if name not in outlines:
                continue
            copper = outlines[name]
            copper.Simplify()
            copper.BooleanSubtract(pairs)
            for i in range(copper.OutlineCount()):
                zone = pcb.ZONE(board)
                zone.SetNet(board.FindNet(name))
                zone.SetLayer(layer)
                zone.SetZoneName("PDN " + name)
                zone.SetAssignedPriority(priority)
                zone.SetLocalClearance(mm(.15))
                zone.SetMinThickness(mm(.15))
                zone.SetIslandRemovalMode(pcb.ISLAND_REMOVAL_MODE_ALWAYS)
                zone.SetPadConnection(pcb.ZONE_CONNECTION_FULL)
                outline = zone.Outline()
                outline.AddOutline(copper.Outline(i))
                for j in range(copper.HoleCount(i)):
                    outline.AddHole(copper.Hole(i, j))
                if any(outline.Collide(seg) for seg in segments[name]):
                    board.Add(zone)

