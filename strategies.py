"""CK2 独立直达与实验策略。保留 Steam 和原启动器的默认启动方式。"""

import ctypes
import re
import subprocess
import time
from pathlib import Path


GAME = Path(r"C:\Program Files (x86)\Steam\steamapps\common\Crusader Kings II\CK2game.exe")
MANIFEST = Path(__file__).with_name("prefetch.txt")
RESOURCES = {"common", "decisions", "dlc_metadata", "events", "gfx", "history",
             "interface", "localisation", "map", "music", "sound", "tutorial"}


def check_selection():
    docs = ctypes.create_unicode_buffer(260)
    ctypes.OleDLL("shell32").SHGetFolderPathW(None, 5, None, 0, docs)
    settings = Path(docs.value) / "Paradox Interactive/Crusader Kings II/settings.txt"
    if re.search(rb"(?im)^\s*last_(?:mods|dlcs)\s*=", settings.read_bytes()):
        raise ValueError("已记录 MOD 或 DLC 选择。请用原启动器 CK2game.exe 核对并开始游戏。")


def resource(path):
    root, _, tail = path.partition("/")
    return (root in RESOURCES and tail and "\\" not in path and ":" not in path
            and ".." not in path.split("/") and path.lower().endswith((
                ".txt", ".lua", ".dds", ".tga", ".mesh", ".fnt", ".xac", ".cur", ".ani",
                ".fxh", ".bmp", ".gfx", ".gui", ".sfx", ".wav", ".csv", ".map")))


def observed(trace):
    import csv
    import json

    times = json.loads((trace / "result.json").read_text(encoding="utf-8"))["times_ms"]
    start = times["window"] * 1000
    end = times.get("welcome", times["menu"]) * 1000
    with (trace / "etw/files.csv").open(encoding="utf-8-sig", newline="") as stream:
        return {row["path"][5:]: int(row["first_us"]) for row in csv.DictReader(stream)
                if row["path"].startswith("game/") and resource(row["path"][5:])
                and start <= int(row["first_us"]) < end and int(row["open_ok"])
                and int(row["read_ok"]) and int(row["read_bytes"]) > 0}


def peak_rss():
    class ProcessMemoryCounters(ctypes.Structure):
        _fields_ = [("cb", ctypes.c_uint32), ("PageFaultCount", ctypes.c_uint32),
                    ("PeakWorkingSetSize", ctypes.c_size_t), ("other", ctypes.c_size_t * 7)]

    counters = ProcessMemoryCounters()
    if not ctypes.windll.kernel32.K32GetProcessMemoryInfo(
            ctypes.c_void_p(-1), ctypes.byref(counters), ctypes.sizeof(counters)):
        raise ctypes.WinError()
    return counters.PeakWorkingSetSize


def prefetch(root):
    start = time.perf_counter_ns()
    cpu = time.thread_time_ns()
    buffer = bytearray(256 * 1024)
    count = size = 0
    with MANIFEST.open(encoding="utf-8") as stream:
        for line in stream:
            path = line.rstrip("\n")
            if not resource(path):
                raise ValueError(f"清单含无效游戏资源路径 {path!r}")
            with (root / path).open("rb", buffering=0) as source:
                while n := source.readinto(buffer):
                    size += n
            count += 1
    peak = peak_rss()
    end = time.perf_counter_ns()
    return end, dict(prefetch_elapsed_ms=round((end - start) / 1e6, 3),
                     prefetch_cpu_ms=round((time.thread_time_ns() - cpu) / 1e6, 3),
                     prefetch_files=count, prefetch_bytes=size,
                     prefetch_peak_rss_bytes=peak, prefetch_buffer_bytes=len(buffer))


def launch(variant: str, game: Path, out: Path) -> subprocess.Popen:
    if variant == "pcore":
        from placement import PcoreProcess
        return PcoreProcess(game)
    if variant not in {"direct", "read", "direct-read", "direct-read-pcore"}:
        raise ValueError(f"未知启动方案 {variant}")
    args = [game]
    if variant != "read":
        check_selection()
        args.append("-skiplauncher")
    if variant == "direct":
        return subprocess.Popen(args, cwd=game.parent)

    from concurrent.futures import ThreadPoolExecutor
    if not MANIFEST.stat().st_size:
        raise ValueError("预读清单为空")
    if variant == "direct-read-pcore":
        from placement import PcoreProcess
        process = PcoreProcess(game, args[1:])
    else:
        process = subprocess.Popen(args, cwd=game.parent)
    worker = ThreadPoolExecutor(max_workers=1)
    process.prefetch = worker.submit(prefetch, game.parent)
    worker.shutdown(wait=False)
    return process


def finish(variant: str, process: subprocess.Popen, *, panel_ns=None) -> dict:
    if variant in {"pcore", "direct-read-pcore"}:
        result = process.restore()
    else:
        result = {"arguments": process.args[1:]}
    if variant in {"read", "direct-read", "direct-read-pcore"}:
        if panel_ns is not None and not process.prefetch.done():
            raise RuntimeError("面板显示时预读尚未结束，拒绝计入比较")
        end, metrics = process.prefetch.result()
        if panel_ns is None:
            result["prefetch_end_ns"] = end
        elif end > panel_ns:
            raise RuntimeError("预读晚于面板显示，拒绝计入比较")
        result.update(metrics)
    return result


if __name__ == "__main__":
    import argparse
    import json

    parser = argparse.ArgumentParser(description=__doc__)
    commands = parser.add_subparsers(dest="action", required=True)
    commands.add_parser("direct", help="用当前默认内容直达游戏")
    commands.add_parser("direct-read", help="直达游戏，同时按两次诊断的共同读取清单预读文件")
    manifest = commands.add_parser("manifest", help="根据两次 ETW 实读交集生成预读清单")
    manifest.add_argument("direct", type=Path)
    manifest.add_argument("baseline", type=Path)
    manifest.add_argument("--out", type=Path, default=MANIFEST)
    options = parser.parse_args()
    if options.action != "manifest":
        try:
            game = launch(options.action, GAME, MANIFEST.parent)
            print(game.pid, flush=True)
            print(json.dumps(finish(options.action, game)), flush=True)
        except ValueError as exc:
            parser.error(str(exc))
    else:
        order = observed(options.direct)
        shared = order.keys() & observed(options.baseline).keys()
        if not shared:
            parser.error("未找到共同读取的游戏资源")
        files = sorted(shared, key=lambda path: (order[path], path))
        options.out.parent.mkdir(parents=True, exist_ok=True)
        options.out.write_text("\n".join(files) + "\n", encoding="utf-8")
        print(f"写入 {len(files)} 个游戏相对路径至 {options.out}")
