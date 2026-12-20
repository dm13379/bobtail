"""在一次 CK2 实测启动外围录制内核 ETW。需管理员权限与 Windows Performance Toolkit。"""
import argparse
import json
import subprocess
import sys
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from environment import cache_state, prepare_cold


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--variant", default="baseline")
    parser.add_argument("--authorize-cold", action="store_true",
                        help="本轮启动前释放全系统文件缓存与待机页")
    args = parser.parse_args()
    out = args.out.resolve()
    out.mkdir(parents=True)
    flags = ("PROC_THREAD+LOADER+PROFILE+CSWITCH+DISPATCHER+DISK_IO+DISK_IO_INIT+"
             "FILE_IO+FILE_IO_INIT+FILENAME+HARD_FAULTS")
    subprocess.run(["xperf", "-on", flags, "-stackwalk", "Profile+CSwitch",
                    "-BufferSize", "256", "-MinBuffers", "256", "-MaxBuffers", "1024",
                    "-f", out / "kernel.etl"], check=True)
    try:
        cache = prepare_cold(authorized=True) if args.authorize_cold else {"after": cache_state()}
        (out / "cache.json").write_text(json.dumps(cache, indent=2), encoding="utf-8")
        subprocess.run([sys.executable, ROOT / "bench.py", "--out", out,
                        "--variant", args.variant], check=True)
    finally:
        subprocess.run(["xperf", "-d", out / "startup.etl"], check=True)


if __name__ == "__main__":
    main()
