"""运行 python release.py。生成工程评审资料，任何规则报告项或导出失败均返回非零。"""

import json
import shutil
import subprocess
from collections import Counter
from pathlib import Path
from tempfile import TemporaryDirectory

ROOT = Path(__file__).resolve().parent
CLI = shutil.which("kicad-cli") or r"C:\Program Files\KiCad\10.0\bin\kicad-cli.exe"
REVIEW = ROOT / "review-NOT-FOR-PRODUCTION"
LAYERS = "F.Cu,In1.Cu,In2.Cu,B.Cu,F.Mask,B.Mask,F.Silkscreen,B.Silkscreen,F.Paste,B.Paste,Edge.Cuts"


def summarize(items):
    return {
        "total": len(items),
        "severity": dict(Counter(item["severity"] for item in items)),
        "types": dict(Counter(item["type"] for item in items)),
    }


def main():
    REVIEW.mkdir(exist_ok=True)
    (REVIEW / "禁止投产.md").write_text(
        "本目录仅供工程评审。请勿上传打样或投产。即使规则检查无报错，"
        "也不代表电源、阻抗、热设计及制造要求均已验证。\n",
        encoding="utf-8",
    )
    commands = {
        "erc": ["sch", "erc", "--format", "json", "--severity-all", "-o", "erc.json", "Hub.kicad_sch"],
        "drc": ["pcb", "drc", "--format", "json", "--severity-all", "--schematic-parity",
                "--refill-zones", "-o", "drc.json", "Hub.kicad_pcb"],
        "gerber": ["pcb", "export", "gerbers", "--check-zones", "--subtract-soldermask",
                   "--no-protel-ext", "--layers", LAYERS, "-o", "gerber/", "Hub.kicad_pcb"],
        "drill": ["pcb", "export", "drill", "--excellon-separate-th", "--generate-report",
                  "--report-path", "holes.rpt", "-o", "drill/", "Hub.kicad_pcb"],
    }
    summary = {"exit_codes": {}, "checks": {}}
    with TemporaryDirectory(dir=REVIEW) as work:
        stage = Path(work)
        for name, args in commands.items():
            for flag in ("-o", "--report-path"):
                if flag in args:
                    i = args.index(flag) + 1
                    args[i] = stage.relative_to(ROOT).as_posix() + "/" + args[i]
            result = subprocess.run([CLI, *args], cwd=ROOT, stdout=subprocess.PIPE,
                                    stderr=subprocess.STDOUT)
            (stage / f"{name}.log").write_bytes(result.stdout)
            summary["exit_codes"][name] = result.returncode
        checks = summary["checks"]
        if not summary["exit_codes"]["erc"]:
            erc = json.loads((stage / "erc.json").read_bytes())
            checks["erc"] = summarize([v for s in erc["sheets"] for v in s["violations"]])
        if not summary["exit_codes"]["drc"]:
            drc = json.loads((stage / "drc.json").read_bytes())
            for category in ("violations", "unconnected_items", "schematic_parity"):
                checks[category] = summarize(drc[category])
        summary["gerbers"] = sorted(f.name for f in (stage / "gerber").glob("*.gbr") if f.stat().st_size)
        summary["drills"] = sorted(f.name for f in (stage / "drill").glob("*.drl") if f.stat().st_size)
        failed = (any(summary["exit_codes"].values()) or any(c["total"] for c in checks.values())
                  or len(summary["gerbers"]) != len(LAYERS.split(","))
                  or not {"Hub-PTH.drl", "Hub-NPTH.drl"}.issubset(summary["drills"]))
        report = json.dumps(summary, indent=2, ensure_ascii=False)
        (stage / "summary.json").write_text(report + "\n", encoding="utf-8")
        for subdir in ("gerber", "drill"):
            directory = REVIEW / subdir
            if directory.exists():
                for old in directory.glob("Hub-*"):
                    if not (stage / subdir / old.name).exists():
                        old.unlink()
        for name in ("erc.json", "drc.json", "holes.rpt"):
            if not (stage / name).exists():
                (REVIEW / name).unlink(missing_ok=True)
        for file in stage.rglob("*"):
            if file.is_file():
                target = REVIEW / file.relative_to(stage)
                target.parent.mkdir(exist_ok=True)
                file.replace(target)
        print(report)
        return int(failed)


if __name__ == "__main__":
    raise SystemExit(main())
