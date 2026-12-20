"""对齐单次 CK2 启动的计时记录与独立采集的 ETL。用法见 trace/README.md。"""
import argparse
import csv
import json
import os
import subprocess
from bisect import bisect_right
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path


ROOT = Path(__file__).resolve().parents[1]


def decode(etl, pid, path):
    build = ROOT / "raw" / "decode"
    env = dict(os.environ, DOTNET_CLI_HOME=str(ROOT / "raw" / ".dotnet"),
               DOTNET_CLI_TELEMETRY_OPTOUT="1", DOTNET_NOLOGO="1")
    subprocess.run(["dotnet", "build", Path(__file__).with_name("Decode.csproj"),
                    "--configuration", "Release", "--artifacts-path", build,
                    "--verbosity", "quiet"], env=env, check=True)
    subprocess.run(["dotnet", build / "bin/Decode/release/Decode.dll", etl, str(pid), path],
                   env=env, check=True)


def timeline(result):
    # 可见阶段之间的间隔仍计入总时长，交互单列。
    times = result["times_ms"]
    cuts = {0: "create", **{round(t * 1000): k for k, t in times.items() if t is not None}}
    for phase in result["stages"]:
        cuts[round(phase["start_ms"] * 1000)] = phase["name"]
        cuts.setdefault(round(phase["end_ms"] * 1000), "transition")
    end = round(times["panel"] * 1000)
    cuts[end] = "panel"
    starts = sorted(t for t in cuts if 0 <= t <= end)
    return [(f"{i:02} {cuts[a]}", a, b) for i, (a, b) in enumerate(zip(starts, starts[1:]))]


def events(path):
    with path.open(encoding="utf-8-sig") as src:
        for line in src:
            yield line.rstrip("\n").split("\t")


def write_rows(path, fields, rows):
    with path.open("w", encoding="utf-8-sig", newline="") as out:
        writer = csv.writer(out)
        writer.writerow(fields)
        writer.writerows(rows)


def resolver(modules):
    bases = sorted(modules)

    def resolve(ip):
        i = bisect_right(bases, ip) - 1
        if i >= 0:
            offset = ip - bases[i]
            size, name = modules[bases[i]]
            if offset < size:
                return name, f"{name}+0x{offset:x}"
        return "unknown", "unknown"

    return resolve


def analyze(data, result, folder):
    phases = timeline(result)
    end = phases[-1][2]
    spans = [("all", 0, end), *phases,
             *((f"s{i // 1_000_000}", i, min(i + 1_000_000, end)) for i in range(0, end, 1_000_000))]
    starts = [a for _, a, _ in phases]
    stacks = defaultdict(list)
    modules = {}
    main = None
    resumes = {}
    last_out = None
    for kind, at, *parts in events(data):
        if kind == "start":
            epoch = datetime.fromisoformat(parts[0])
        elif kind == "thread" and main is None:
            main = int(parts[0])
        elif kind == "out" and int(parts[0]) == main:
            last_out = int(at)
        elif kind == "in" and int(parts[0]) == main and last_out is not None:
            resumes[last_out] = int(at)
            last_out = None
        elif kind == "module":
            modules[int(at, 16)] = int(parts[0]), parts[1]
        elif kind == "stack" and 0 <= int(at) < end:
            stacks[int(at), int(parts[0])].extend(int(v, 16) for v in parts[1:])
        elif kind in ("end", "trace_end") and float(at) < end:
            raise ValueError(f"{kind} 早于 Options 面板，请核对 ETL 和计时记录")
    if main is None:
        raise ValueError("缺少主线程创建事件")
    resolve = resolver(modules)

    def caller(at, tid):
        for ip in stacks[at, tid]:
            module, name = resolve(ip)
            if module.lower() == "ck2game.exe":
                return name
        return "unknown"

    totals = defaultdict(Counter)
    threads = defaultdict(Counter)
    processors = Counter()
    resources = defaultdict(Counter)
    files = defaultdict(Counter)
    hotspots = defaultdict(Counter)
    waits = defaultdict(Counter)
    first = {}
    current = {}
    pending = {}
    blocked, disks = [], []

    def scopes(t):
        return "all", phases[bisect_right(starts, t) - 1][0], f"s{t // 1_000_000}"

    def record(a, b, tid, state, reason="", source="", origin=None):
        b = min(b, end)
        if a >= b:
            return
        threads[tid][state] += b - a
        if state == "blocked" and tid == main:
            blocked.append((a, b))
        for label, lo, hi in spans:
            duration = min(b, hi) - max(a, lo)
            if duration <= 0:
                continue
            if state == "running":
                totals[label]["cpu"] += duration
                processors[label, tid, reason] += duration
            if tid == main:
                totals[label][state] += duration
                if state in ("blocked", "unsplit"):
                    wait = waits[label, state, reason, source, caller(resumes.get(origin), tid)]
                    wait["count"] += 1
                    wait["us"] += duration
                    wait["max"] = max(wait["max"], duration)

    def finish(tid, t, wake=None):
        if tid not in current:
            return
        a, state, reason = current.pop(tid)
        if state == "waiting":
            record(a, t, tid, "blocked" if wake else "unsplit", reason, wake or "", a)
        else:
            record(a, t, tid, state, reason)

    for kind, at, *parts in events(data):
        if kind in ("module", "stack", "start", "end", "trace_end"):
            continue
        t = int(at)
        if not 0 <= t < end:
            continue
        if kind == "done":
            pair = pending.pop(parts[0], None)
            if pair:
                op, path, issued, entries = pair
                for entry in entries:
                    entry[op + "_us"] += t - issued
                    if int(parts[1]) >= 0:
                        entry[op + "_ok"] += 1
            continue
        tid = int(parts[0])
        if kind == "thread":
            threads[tid]["birth"] = t
        elif kind == "in":
            finish(tid, t)
            current[tid] = (t, "running", parts[1])
        elif kind == "out":
            finish(tid, t)
            current[tid] = (t, "ready" if parts[1] == "Ready" else "waiting", parts[2])
        elif kind == "ready":
            if tid in current and current[tid][1] == "running":
                continue
            finish(tid, t, parts[1] + ("/" + parts[2] if parts[1] == "game_on_cpu" else ""))
            current[tid] = (t, "ready", "")
        elif kind == "exit":
            finish(tid, t)
        elif kind == "sample":
            module, ip = resolve(int(parts[1], 16))
            frame = caller(t, tid)
            for label in scopes(t):
                totals[label]["samples"] += 1
                for category, value in (("module", module), ("leaf", ip), ("CK2_frame", frame)):
                    hotspots[label, "all", category][value] += 1
                    if tid == main:
                        hotspots[label, "main", category][value] += 1
        elif kind in ("open", "read", "disk", "fault"):
            path = parts[2] if kind in ("open", "read") else parts[1]
            group = "/".join(path.lower().split("/")[:2])
            if kind == "disk":
                disks.append((max(0, t - round(float(parts[3]) * 1000)), t))
                if tid == -1:
                    kind = "other_disk"
            first.setdefault(path, t)
            entries = [files[path]]
            for label in scopes(t):
                entries.extend([resources[label, group], totals[label]])
            for entry in entries:
                entry[kind] += 1
                if kind != "open":
                    entry[kind + "_bytes"] += int(parts[3] if kind == "read" else parts[2])
                if kind == "read" and int(parts[5]) & 2:
                    entry["paging_read_bytes"] += int(parts[3])
                if kind in ("disk", "other_disk", "fault"):
                    entry[kind + "_us"] += round(float(parts[3]) * 1000)
            if kind in ("open", "read"):
                pending[parts[1]] = kind, path, t, entries
    for tid in list(current):
        finish(tid, end)

    # 仅计算已知磁盘读区间与主线程阻塞的交集，绝不把并发 I/O 的总延迟当作关键路径。
    merged = []
    for a, b in sorted(disks):
        if merged and a <= merged[-1][1]:
            merged[-1][1] = max(b, merged[-1][1])
        else:
            merged.append([a, b])
    j = 0
    for a, b in blocked:
        while j < len(merged) and merged[j][1] <= a:
            j += 1
        k = j
        while k < len(merged) and merged[k][0] < b:
            record(max(a, merged[k][0]), min(b, merged[k][1]), main, "disk_overlap")
            k += 1

    io = ("open open_ok open_us read read_ok read_bytes paging_read_bytes read_us disk disk_bytes disk_us "
          "other_disk other_disk_bytes other_disk_us fault fault_bytes fault_us").split()
    states = "running ready blocked unsplit disk_overlap".split()
    metrics = ["cpu", *states, "samples", *io]
    if not totals["all"]["running"] or not totals["all"]["samples"]:
        raise ValueError("缺少上下文切换或采样事件")
    write_rows(folder / "timeline.csv", ["span", "start_us", "end_us", *metrics],
               ([key, a, b, *(totals[key][m] for m in metrics)] for key, a, b in spans))
    write_rows(folder / "threads.csv", ["tid", "first_us", *states],
               ([tid, row["birth"], *(row[m] for m in states)] for tid, row in threads.items()))
    write_rows(folder / "processors.csv", ["span", "tid", "logical_cpu", "running_us"],
               ([*key, duration] for key, duration in processors.items()))
    write_rows(folder / "resources.csv", ["span", "group", *io],
               ([span, group, *(row[m] for m in io)] for (span, group), row in resources.items()))
    entries = [[path, first[path], *(row[m] for m in io)] for path, row in files.items()]
    write_rows(folder / "files.csv", ["path", "first_us", *io], entries)
    write_rows(folder / "packages.csv", ["path", "first_us", *io],
               (r for r in entries if r[0].lower().endswith((".zip", ".dlc", ".mod"))
                or r[0].lower().startswith(("game/mod/", "profile/mod/", "game/dlc/"))))
    write_rows(folder / "hotspots.csv", ["span", "scope", "type", "address", "samples"],
               ([*key, address, count] for key, counts in hotspots.items() for address, count in counts.most_common()))
    write_rows(folder / "waits.csv", ["span", "kind", "reason", "ready_context", "resume_frame", "count", "us", "max_us"],
               ([*key, row["count"], row["us"], row["max"]] for key, row in waits.items()))
    summary = {"pid": result["pid"], "main_tid": main, "etl_created_utc": epoch.isoformat(),
               "lost_events": 0, "panel_us": end, **{m: totals["all"][m] for m in metrics}}
    (folder / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    print(summary)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("etl", type=Path)
    parser.add_argument("result", type=Path)
    args = parser.parse_args()
    out = args.result.parent / "etw"
    out.mkdir(exist_ok=True)
    measurement = json.loads(args.result.read_text(encoding="utf-8-sig"))
    raw = out / "events.tsv"
    decode(args.etl, measurement["pid"], raw)
    analyze(raw, measurement, out)
