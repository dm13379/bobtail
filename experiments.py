"""同一配置下交叉运行 CK2 启动实验，保留每次尝试与可独立重算的汇总。"""

import argparse
import csv
import json
import subprocess
import sys
from datetime import datetime, timezone
from pathlib import Path
from statistics import median


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def record(path, value):
    with path.open("x", encoding="utf-8") as file:
        json.dump(value, file, ensure_ascii=False, indent=2)


def schedule(variants, rounds):
    # Williams 交叉设计。偶数个方案每 n 轮平衡位置和前序，奇数时追加镜像。
    n = len(variants)
    offsets = [(i + 1) // 2 if i % 2 else -i // 2 for i in range(n)]
    for r in range(rounds):
        order = [variants[(r + offset) % n] for offset in offsets]
        if n % 2 and r // n % 2:
            order.reverse()
        for p, variant in enumerate(order, 1):
            yield {"round": r + 1, "position": p, "variant": variant}


def slot_path(out, run):
    return out / f"r{run['round']:02}-p{run['position']:02}"


def execute(out, plan, authorize):
    from environment import cache_state, prepare_cold, snapshot

    pending = [run for run in plan["runs"] if not (slot_path(out, run) / "accepted.json").exists()]
    if not pending:
        return
    cold = plan["cache"] == "cold"
    if cold and not authorize:
        raise SystemExit("冷测会释放系统文件缓存与待机页，需要显式传入 --authorize-cold。")
    initial = out / "before.json"
    current = snapshot()
    if not initial.exists():
        record(initial, current)
    elif current["config"] != read(initial)["config"]:
        raise SystemExit("当前配置与批次初始配置不一致，已停止续跑。")

    if not cold:
        pending.insert(0, {"round": 0, "position": 0, "variant": "baseline"})
    for run in pending:
        slot = slot_path(out, run) if run["round"] else out / "warmup"
        attempt = slot / datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%S.%fZ")
        attempt.mkdir(parents=True)
        print(slot.name, run["variant"], attempt, flush=True)
        prep = prepare_cold(authorized=True) if cold else {"after": cache_state()}
        record(attempt / "cache.json", prep)
        subprocess.run(
            [sys.executable, str(Path(__file__).with_name("bench.py")),
             "--out", str(attempt), "--variant", run["variant"]], check=True
        )
        after = cache_state()
        record(attempt / "cache_after_exit.json", after)
        result = read(attempt / "result.json")
        final = snapshot()
        record(attempt / "after.json", final)
        if current["config"] != final["config"]:
            raise SystemExit(f"{attempt} 游戏配置发生变化，停止实验。")
        if result["variant"] != run["variant"] or result["exit_code"] != 0:
            raise SystemExit(f"{attempt} 实验方案不符或游戏异常退出，停止实验。")
        print(f"含策略 {result['total_ms']:.1f} ms，含底图 {result['ready_total_ms']:.1f} ms，点击至面板 "
              f"{result['times_ms']['panel'] - result['times_ms']['click']:.1f} ms", flush=True)
        if run["round"]:
            record(slot / "accepted.json", {"attempt": attempt.name})


def export(out, filename, rows):
    if rows:
        with (out / filename).open("w", newline="", encoding="utf-8") as file:
            writer = csv.DictWriter(file, fieldnames=rows[0])
            writer.writeheader()
            writer.writerows(rows)


def summarize(out, plan):
    runs, stages = [], []
    for run in plan["runs"]:
        slot = slot_path(out, run)
        if not (slot / "accepted.json").exists():
            continue
        attempt = slot / read(slot / "accepted.json")["attempt"]
        result = read(attempt / "result.json")
        start = read(attempt / "cache.json")["after"]
        end = read(attempt / "cache_after_exit.json")
        times = result["times_ms"]
        strategy = result.get("strategy", {})
        key = {"cache": plan["cache"], **run}
        metrics = {
            "total_ms": result["total_ms"],
            "ready_total_ms": result["ready_total_ms"],
            "prep_ms": round(result["total_ms"] - times["panel"], 3),
            **{name + "_ms": times.get(name) for name in (
                "created", "launcher_window", "launcher_frame", "play", "window", "first_frame",
                "welcome", "dismiss", "menu", "click", "panel", "ready",
            )},
            "click_to_panel_ms": round(times["panel"] - times["click"], 3),
            "panel_to_ready_ms": round(times["ready"] - times["panel"], 3),
            "exit_ms": result["exit_ms"],
            **{name: result[name] for name in ("cpu_ms", "peak_rss_bytes", "read_bytes", "write_bytes")},
            "total_cpu_ms": round(result["cpu_ms"] + strategy.get("prefetch_cpu_ms", 0), 3),
            **{name: strategy.get(name) for name in (
                "prefetch_cpu_ms", "prefetch_elapsed_ms", "prefetch_bytes", "prefetch_peak_rss_bytes",
                "prefetch_buffer_bytes", "prefetch_files",
            )},
            "system_read_through_exit_bytes": end["physical_read_bytes"] - start["physical_read_bytes"],
            "standby_before_bytes": start["standby_bytes"],
            "file_cache_before_bytes": start["file_cache_bytes"],
        }
        runs.append({**key, **metrics})
        for stage in result["stages"]:
            stages.append({**key, **{k: stage[k] for k in ("name", "start_ms", "end_ms")}})
    print(f"有效记录 {len(runs)}/{len(plan['runs'])}，不含热身。")
    if not runs:
        return
    export(out, "runs.csv", runs)
    export(out, "stages.csv", stages)
    baseline = {row["round"]: row for row in runs if row["variant"] == "baseline"}
    summary, pairs = [], []
    for variant in dict.fromkeys(row["variant"] for row in runs):
        rows = [row for row in runs if row["variant"] == variant]
        for name in metrics:
            values = [row[name] for row in rows if row[name] is not None]
            if not values:
                continue
            typical = median(values)
            references = [r[name] for r in baseline.values() if r[name] is not None]
            reference = median(references) if references else None
            reduction = round(100 * (reference - typical) / reference, 3) if reference else None
            deltas = [baseline[r["round"]][name] - r[name] for r in rows
                      if r["round"] in baseline and r[name] is not None
                      and baseline[r["round"]][name] is not None]
            summary.append({
                "cache": plan["cache"], "variant": variant, "metric": name, "n": len(values),
                "median": typical, "min": min(values), "max": max(values),
                "reduction_pct": reduction, "paired_n": len(deltas),
                "paired_median_saved": median(deltas) if deltas else None,
                "paired_lower_n": sum(delta > 0 for delta in deltas),
            })
            if name in ("total_ms", "ready_total_ms"):
                print(f"{variant} {name} 中位 {typical:.1f} ms，范围 {min(values):.1f}–{max(values):.1f} ms，"
                      f"相对基准缩短 {reduction}%，配对更快 {sum(d > 0 for d in deltas)}/{len(deltas)}")
        for row in rows:
            if variant != "baseline" and row["round"] in baseline:
                base = baseline[row["round"]]
                pairs.append({
                    "cache": plan["cache"], "round": row["round"], "variant": variant,
                    "baseline_ms": base["total_ms"], "total_ms": row["total_ms"],
                    "saved_ms": round(base["total_ms"] - row["total_ms"], 3),
                    "saved_pct": round(100 * (1 - row["total_ms"] / base["total_ms"]), 3),
                    "baseline_ready_total_ms": base["ready_total_ms"],
                    "ready_total_ms": row["ready_total_ms"],
                    "ready_saved_ms": round(base["ready_total_ms"] - row["ready_total_ms"], 3),
                    "ready_saved_pct": round(100 * (1 - row["ready_total_ms"] / base["ready_total_ms"]), 3),
                    "click_to_panel_saved_ms": round(base["click_to_panel_ms"] - row["click_to_panel_ms"], 3),
                })
    export(out, "summary.csv", summary)
    export(out, "pairs.csv", pairs)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--cache", choices=["warm", "cold"])
    parser.add_argument("--variants", nargs="+", default=["baseline"])
    parser.add_argument("--rounds", type=int)
    parser.add_argument("--authorize-cold", action="store_true")
    parser.add_argument("--summarize", action="store_true", help="仅从已接受的轮次重算 CSV")
    args = parser.parse_args()
    manifest = args.out / "plan.json"
    if args.summarize:
        summarize(args.out, read(manifest))
        return
    if not args.cache or not args.rounds or args.rounds < 1:
        parser.error("请提供 --cache warm|cold 和正整数 --rounds。")
    if "baseline" not in args.variants or len(set(args.variants)) != len(args.variants):
        parser.error("--variants 必须包含 baseline，方案不可重复。")
    plan = {"cache": args.cache, "runs": list(schedule(args.variants, args.rounds))}
    if manifest.exists():
        if read(manifest) != plan:
            parser.error("已有批次的实验计划不同，请另选输出目录。")
    else:
        args.out.mkdir(parents=True, exist_ok=True)
        record(manifest, plan)
    execute(args.out, plan, args.authorize_cold)
    summarize(args.out, plan)


if __name__ == "__main__":
    main()
