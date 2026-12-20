"""Run the negotiated grid router on a freshly placed Hub board."""
from pathlib import Path
import os
import subprocess
import tempfile

import pcbnew as pcb


def route(board):
    source = Path(__file__).resolve().with_name("router.cpp")
    finder = Path(os.environ["ProgramFiles(x86)"]) / "Microsoft Visual Studio/Installer/vswhere.exe"
    vs = subprocess.check_output([finder, "-latest", "-products", "*", "-requires",
                                  "Microsoft.VisualStudio.Component.VC.Tools.x86.x64",
                                  "-property", "installationPath"], text=True).strip()
    setup = Path(vs) / "VC/Auxiliary/Build/vcvars64.bat"
    nets = {}
    pads = []
    for footprint in sorted(board.GetFootprints(), key=lambda fp: fp.GetReference()):
        for area in footprint.Zones():
            if area.GetIsRuleArea() and area.GetDoNotAllowTracks():
                box = area.GetBoundingBox()
                layers = int(area.IsOnLayer(pcb.F_Cu)) + 2 * int(area.IsOnLayer(pcb.B_Cu))
                pads.append(f"0 {layers} 0 0 {box.GetX()} {box.GetY()} "
                            f"{box.GetWidth()} {box.GetHeight()} 0 0")
        for pad in footprint.Pads():
            net = pad.GetNetCode()
            if net:
                nets[net] = pad.GetNet()
            layers = int(pad.IsOnLayer(pcb.F_Cu)) + 2 * int(pad.IsOnLayer(pcb.B_Cu))
            box = pad.GetBoundingBox()
            pos = pad.GetPosition()
            circle = pad.GetShape() in (pcb.PAD_SHAPE_CIRCLE, pcb.PAD_SHAPE_OVAL)
            thermal = (footprint.GetReference().startswith("U") and pad.GetNetname() == "GND"
                       and layers == 1 and not circle and min(box.GetWidth(), box.GetHeight()) >= 900000)
            # A plated hole or NPTH remains a via keepout even on the same net.
            pads.append(f"{net} {layers | (4 if pad.GetDrillSizeX() else 0)} {pos.x} {pos.y} {box.GetX()} {box.GetY()} "
                        f"{box.GetWidth()} {box.GetHeight()} {int(circle)} {int(thermal)}")
    header = [str(len(nets)), *(f"{n} {net.GetNetname()}" for n, net in nets.items())]
    with tempfile.TemporaryDirectory(dir=source.parent) as tmp:
        subprocess.run(f'call "{setup}" >nul && cl /nologo /EHsc /std:c++17 /O2 /utf-8 "{source}"',
                       shell=True, cwd=tmp, check=True)
        result = subprocess.run([Path(tmp) / "router.exe"], cwd=tmp, text=True, check=True,
                                input="\n".join(header + pads), stdout=subprocess.PIPE)
    for line in result.stdout.splitlines():
        net, side, x, y, xx, yy, width = map(int, line.split())
        start = pcb.VECTOR2I(x * 50000, y * 50000)
        if side == 2:
            item = pcb.PCB_VIA(board)
            item.SetPosition(start)
            item.SetLayerPair(pcb.F_Cu, pcb.B_Cu)
            item.SetDrill(200000)
        else:
            item = pcb.PCB_TRACK(board)
            item.SetLayer({0: pcb.F_Cu, 1: pcb.B_Cu, 3: pcb.In2_Cu}[side])
            item.SetStart(start)
            item.SetEnd(pcb.VECTOR2I(xx * 50000, yy * 50000))
        item.SetWidth(width * 1000)
        item.SetNet(nets[net])
        board.Add(item)
