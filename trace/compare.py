"""对比已解码的 ETL。检查 ZIP 非分页读取量，按 250 ms 分解首个窗口前的采样。"""
import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

from analyze import resolver, write_rows


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as src:
        yield from csv.DictReader(src)


def before_window(directory, main, end):
    modules, samples = {}, []
    stacks = defaultdict(list)
    with (directory / "events.tsv").open(encoding="utf-8-sig") as src:
        for line in src:
            if line.startswith("module\t"):
                _, base, size, name = line.rstrip().split("\t")
                modules[int(base, 16)] = int(size), name
            elif line.startswith(("sample\t", "stack\t")):
                kind, timestamp, tid, payload = line.split("\t", 3)
                t = int(timestamp)
                if 0 <= t < end:
                    if kind == "sample":
                        samples.append((t, int(tid), int(payload, 16)))
                    else:
                        stacks[t, int(tid)].extend(int(v, 16) for v in payload.split())
    resolve = resolver(modules)
    paths = Counter()
    ticks = defaultdict(Counter)
    sites = defaultdict(list)
    for t, tid, ip in samples:
        module, leaf = resolve(ip)
        scope = "main" if tid == main else "workers"
        tick = ticks[t // 250_000 * 250_000, scope]
        tick[module] += 1
        if tid == main:
            stack = [resolve(addr) for addr in stacks[t, tid]]
            paths[leaf, " ".join(name for _, name in stack)] += 1
            ck2 = next((name for mod, name in stack if mod.lower() == "ck2game.exe"), "unknown")
            sites[ck2].append(t)
    write_rows(directory / "prewindow_stacks.csv", ["leaf", "stack_leaf_to_root", "samples"],
               ([*k, n] for k, n in paths.most_common()))
    write_rows(directory / "prewindow_modules.csv", ["start_us", "end_us", "scope", "module", "samples"],
               ([t, min(end, t + 250_000), scope, module, n] for (t, scope), tick in ticks.items()
                for module, n in tick.most_common()))
    write_rows(directory / "prewindow_sites.csv", ["CK2_frame", "first_us", "last_us", "samples"],
               ([name, min(times), max(times), len(times)]
                for name, times in sorted(sites.items(), key=lambda p: -len(p[1]))))


def compare(runs, out):
    packages = {}
    summary = []
    for run in runs:
        result = json.loads((run / "result.json").read_text(encoding="utf-8-sig"))
        directory = run / "etw"
        etw = json.loads((directory / "summary.json").read_text(encoding="utf-8"))
        if etw["pid"] != result["pid"] or etw["lost_events"]:
            raise ValueError(f"{run} 的跟踪与计时记录不一致或有丢事件")
        window = next(r for r in rows(directory / "timeline.csv") if r["span"].startswith("00 "))
        before_window(directory, etw["main_tid"], int(window["end_us"]))
        contexts = Counter()
        for r in rows(directory / "waits.csv"):
            if r["span"] == window["span"]:
                contexts[r["ready_context"].split("/")[0]] += int(r["us"])
        summary.append([run.name, *(window[k] for k in ("end_us", "running", "ready", "blocked", "unsplit")),
                        contexts["dpc"], contexts["game_on_cpu"]])
        packages[run.name] = {
            r["path"]: int(r["read_bytes"]) - int(r["paging_read_bytes"])
            for r in rows(directory / "packages.csv") if r["path"].endswith(".zip")
        }
    out.mkdir(parents=True, exist_ok=True)
    write_rows(out / "prewindow.csv", ["run", "window_us", "running_us", "ready_us", "blocked_us",
                                       "unsplit_us", "dpc_us", "game_context_us"], summary)
    paths = sorted(set().union(*packages.values()))
    table = []
    for path in paths:
        counts = [p.get(path) for p in packages.values()]
        table.append([path, *counts, len(set(counts)) == 1])
    write_rows(out / "archives.csv", ["path", *packages, "equal"], table)
    print(f"{len(paths)} 个 ZIP，非分页读字节数不同或缺少记录 {sum(not r[-1] for r in table)} 个")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("runs", type=Path, nargs="+")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if len({r.name for r in args.runs}) != len(args.runs):
        parser.error("请使用名称不同的诊断目录")
    compare(args.runs, args.out)
