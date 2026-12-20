"""在 1920×1080 英文 CK2 3.3.5.1 上按可见画面测量启动时间。"""
import argparse
import _winapi
import ctypes as c
from ctypes import wintypes as w
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import subprocess
import sys
import time

from PIL import Image, ImageGrab
import psutil

GAME = Path(r"C:\Program Files (x86)\Steam\steamapps\common\Crusader Kings II\CK2game.exe")
USER = c.windll.user32
KERNEL = c.windll.kernel32
USER.SetProcessDPIAware()
WINDOW_PROC = c.WINFUNCTYPE(w.BOOL, w.HWND, w.LPARAM)
MATCH_THRESHOLD = 200

# 实机标定的 8×5 灰度均值。启动器坐标相对其客户区，游戏坐标相对屏幕。
FEATURES = {
    "launcher_frame": ((660, 537, 940, 582), "434642414141423b463f3c473e3d3e39392f2c3f452e3136403a3d3b3e3d3d3f2b2f31312f34312e"),
    "first_frame": ((702, 210, 1218, 720), "80756c64656674863e3f3e3e54503e3d2f5f7da2788e9235468b707e559b665a4f8e475361503968"),
    "welcome": ((778, 349, 1142, 389), "0f1012131012100f391e1228162f162b3a4e55435451562b244a4944544b562b1110121312122211"),
    "menu": ((849, 405, 1072, 649), "36373a43433b363037373943443a363138383644423837323738353f423737323738363f3d373732"),
    "panel": ((828, 412, 1094, 496), "281c151917141d2a2f17123239111a2c29233637282524292e345d5735373c3f1d1d2a37231f281b"),
}

# 加载条随进度变亮，取文字红色通道 >200 后的水平投影来区分各阶段。
LABELS = {
    "Loading Sounds": "0000000000000000000000000001181817221f1d1f191816220a0300000000000000000000000000",
    "Initialising Map Logic": "00000000000000000000000121191f1e191b21181f1b1b1510291b08030000000000000000000000",
    "Loading Databases": "000000000000000000000000001716182418221a20171f1817150901000000000000000000000000",
    "Generating Coats of Arms": "00000000000000000000001b1b17151a1f182418131919101f121c19180200000000000000000000",
    "Loading Events": "000000000000000000000000000018151a2419241b121618190a0000000000000000000000000000",
    "Creating Counties": "00000000000000000000000000110f1a151d18241912191b131a0e00000000000000000000000000",
    "Creating Rivers": "0000000000000000021a16172425151f23201f1518171f19241e1817141b07030000000000000000",
    "Creating Terrain": "0000000000000000140f18211b29152313221c14131d1d1f141915171e1812070000000000000000",
    "Creating Borders": "0000000000000000151217201f2715211b1e1a14151b1b1f1528191a191a12070000000000000000",
    "Creating Trees": "00000000000000000017141b2517241c201e1a1b15161b1b260d1d1813170a000000000000000000",
    "Creating Textures": "0000000000000001181818231f1c1f201f1d1a1818191e260f18161a16131b080300000000000000",
    "Loading Graphics": "00000000000000000000000000141018211e281816181c211c100700000000000000000000000000",
}


def distance(data, pattern):
    return sum(abs(x - y) for x, y in zip(data, bytes.fromhex(pattern), strict=True))


def feature_error(frame, key):
    box, pattern = FEATURES[key]
    means = frame.crop(box).convert("L").resize((8, 5), Image.Resampling.BOX)
    return distance(means.tobytes(), pattern)


def matches(frame, key):
    return feature_error(frame, key) < MATCH_THRESHOLD


def stage_label(strip):
    mask = strip.getchannel(0).point([0] * 201 + [255] * 55)
    profile = mask.resize((40, 1), Image.Resampling.BOX).tobytes()
    score, name = min((distance(profile, ref), key) for key, ref in LABELS.items())
    if score < 35:
        return name
    bounds = mask.getbbox()
    if bounds and bounds[0] and bounds[1] and bounds[2] < strip.width and bounds[3] < strip.height:
        return "unclassified-" + hashlib.sha256(profile).hexdigest()[:8]


def visible_window(pid):
    found = []

    @WINDOW_PROC
    def visit(hwnd, _):
        owner = w.DWORD()
        USER.GetWindowThreadProcessId(hwnd, c.byref(owner))
        if owner.value == pid and USER.IsWindowVisible(hwnd):
            title = c.create_unicode_buffer(128)
            USER.GetWindowTextW(hwnd, title, len(title))
            if title.value.lower() in ("crusader kings ii", "ck2"):
                found.append((hwnd, title.value.lower() == "ck2"))
                return False
        return True

    USER.EnumWindows(visit, 0)
    return found[0] if found else (None, False)


def click(hwnd, x, y):
    point = w.POINT(x, y)
    if not USER.ClientToScreen(hwnd, c.byref(point)) or not USER.SetCursorPos(point.x, point.y):
        raise c.WinError()
    time.sleep(0.025)
    if USER.GetForegroundWindow() != hwnd or USER.WindowFromPoint(point) != hwnd:
        raise RuntimeError("目标窗口已被遮挡，停止点击")
    down = time.perf_counter_ns()
    USER.mouse_event(2, 0, 0, 0, 0)
    try:
        time.sleep(0.025)
    finally:
        USER.mouse_event(4, 0, 0, 0, 0)
    return down


def run(out: Path, variant: str) -> dict:
    out.mkdir(exist_ok=True, parents=True)
    target = out / "result.json"
    if target.exists():
        raise FileExistsError(target)
    if (USER.GetSystemMetrics(0), USER.GetSystemMetrics(1)) != (1920, 1080):
        raise RuntimeError("实机校准需要 1920×1080 主屏，无边框游戏及 1.0 倍 UI")
    if any(p.info["name"].lower() == GAME.name.lower() for p in psutil.process_iter(["name"])):
        raise RuntimeError("已有 CK2 实例，请先退出")
    docs = c.create_unicode_buffer(260)
    if c.windll.shell32.SHGetFolderPathW(None, 5, None, 0, docs):
        raise c.WinError()
    config = Path(docs.value) / "Paradox Interactive/Crusader Kings II"
    inputs = {n: hashlib.sha256((config / n).read_bytes()).hexdigest()
              for n in ("settings.txt", "dlc_signature")}
    entry = None
    requested = time.perf_counter_ns()
    if variant in {"entry-direct", "entry-direct-read"}:
        entry = subprocess.Popen([sys.executable, "-S", Path(__file__).with_name("strategies.py"),
                                  variant.removeprefix("entry-")], stdout=subprocess.PIPE)
        line = entry.stdout.readline()
        if not line:
            raise RuntimeError(f"入口未报告游戏 PID，退出码 {entry.wait()}")
        pid = int(line)
    else:
        if variant == "baseline":
            process = subprocess.Popen([GAME], cwd=GAME.parent)
        else:
            import strategies
            process = strategies.launch(variant, GAME, out)
        pid = process.pid
    stats = psutil.Process(pid)
    # 独立入口返回的是孙进程 PID，保留句柄以便它退出时仍能准确读取退出码。
    handle = _winapi.OpenProcess(_winapi.SYNCHRONIZE | 0x1000, False, pid)
    creation, end, kernel, user = (c.c_uint64() for _ in range(4))
    if not KERNEL.GetProcessTimes(w.HANDLE(handle), c.byref(creation), c.byref(end),
                                  c.byref(kernel), c.byref(user)):
        error = c.WinError()
        _winapi.CloseHandle(handle)
        raise error
    # FILETIME 与 QPC 同步一次，后续所有间隔使用单调时钟。
    now = c.c_uint64()
    mark = time.perf_counter_ns()
    KERNEL.GetSystemTimePreciseAsFileTime(c.byref(now))
    origin = (mark + time.perf_counter_ns()) // 2 - (now.value - creation.value) * 100

    def ms(timestamp):
        return round((timestamp - origin) / 1e6, 3)

    times = {"created": 0.0}
    result = dict(pid=pid, variant=variant, inputs=inputs, times_ms=times, windows={},
                  created_utc=datetime.fromtimestamp((creation.value - 116444736000000000) / 1e7,
                                                     timezone.utc).isoformat())
    frames, strips, intervals, timeline = {}, {}, [], []

    def event(name, at):
        times[name] = ms(at)
        timeline.append((name, times[name]))
        print(name, times[name], flush=True)

    hwnd = None
    previous = None
    phase = None
    try:
        while "panel" not in times:
            if _winapi.WaitForSingleObject(handle, 0) == _winapi.WAIT_OBJECT_0:
                raise RuntimeError(f"游戏提前退出 {_winapi.GetExitCodeProcess(handle)}")
            if time.perf_counter_ns() - origin > 120e9:
                raise TimeoutError(f"未能识别下一个阶段，最后事件 {timeline[-1:]}")
            if hwnd is None:
                hwnd, game = visible_window(pid)
                if not hwnd or (not game and "play" in times):
                    hwnd = None
                    time.sleep(.005)
                    continue
                event("window" if game else "launcher_window", time.perf_counter_ns())
                observation = {"unfocused_ms": 0.0, "captures": 0}
                result["windows"]["game" if game else "launcher"] = observation
                unfocused = None
                pos = w.POINT()
                USER.ClientToScreen(hwnd, c.byref(pos))
                box = None if game else (pos.x, pos.y, pos.x + 1000, pos.y + 600)
            if USER.GetForegroundWindow() != hwnd:
                if unfocused is None:
                    unfocused = time.perf_counter_ns()
                USER.SetForegroundWindow(hwnd)
                time.sleep(.005)
                continue
            if unfocused is not None or "first_foreground_ms" not in observation:
                focused = time.perf_counter_ns()
                observation.setdefault("first_foreground_ms", ms(focused))
                if unfocused is not None:
                    observation["unfocused_ms"] += round((focused - unfocused) / 1e6, 3)
                    unfocused = None
            frame = ImageGrab.grab(bbox=box)
            at = time.perf_counter_ns()
            observation["captures"] += 1
            if observation["captures"] == 1:
                observation["first_capture_ms"] = ms(at)
            if previous:
                intervals.append((at - previous) / 1e6)
            previous = at
            if not game:
                error = feature_error(frame, "launcher_frame")
                changes = observation.setdefault("play_error_changes", [])
                if not changes or error != changes[-1][1]:
                    changes.append([ms(at), error])
                if error < MATCH_THRESHOLD:
                    event("launcher_frame", at)
                    frames["launcher"] = frame
                    event("play", click(hwnd, 800, 557))
                    hwnd = previous = None
                continue
            if "first_frame" not in times and matches(frame, "first_frame"):
                event("first_frame", at)
                frames["first_frame"] = frame
                continue
            if "click" in times:
                if matches(frame, "panel"):
                    event("panel", at)
                    frames["panel"] = frame
                continue
            if "welcome" not in times and matches(frame, "welcome"):
                event("welcome", at)
                frames["welcome"] = frame
                event("dismiss", click(hwnd, 1177, 818))
            elif matches(frame, "menu"):
                event("menu", at)
                frames["menu"] = frame
                event("click", click(hwnd, 960, 527))
            elif "first_frame" in times and "welcome" not in times:
                strip = frame.crop((655, 51, 1265, 90))
                label = stage_label(strip)
                if label and label != phase:
                    phase = label
                    timeline.append((label, ms(at)))
                    strips[f"stage-{ms(at):010.3f}"] = strip

        cpu = stats.cpu_times()
        io = stats.io_counters()
        result.update(total_ms=round(times["panel"] - ms(requested), 3),
                      cpu_ms=round((cpu.user + cpu.system) * 1000, 3),
                      peak_rss_bytes=stats.memory_info().peak_wset,
                      read_bytes=io.read_bytes, write_bytes=io.write_bytes,
                      capture_interval_ms=sorted(intervals)[len(intervals) // 2],
                      max_interval_ms=max(intervals))
        if entry:
            code = entry.poll()
            if code != 0:
                raise RuntimeError("面板显示时入口仍在运行" if code is None else f"入口退出码 {code}")
            metrics = json.loads(entry.stdout.readline())
            entry.stdout.close()
            if "prefetch_end_ns" in metrics and metrics.pop("prefetch_end_ns") > at:
                raise RuntimeError("预读晚于面板显示，拒绝计入比较")
            result["strategy"] = metrics
        elif variant != "baseline":
            result["strategy"] = strategies.finish(variant, process, panel_ns=at)
        # 菜单已响应时底图可能仍是黑色，过早退出曾触发 0xC0000005。
        deadline = time.monotonic() + 15
        while True:
            frame = ImageGrab.grab()
            stamp = time.perf_counter_ns()
            # 设置面板会隐藏双方徽章。上边缘和底部提示栏都让位给地图才记 ready。
            top = frame.crop((0, 0, 1920, 25)).convert("L")
            bottom = frame.crop((940, 980, 1100, 1070)).convert("L")
            if (top.resize((1, 1)).getpixel((0, 0)) > 60
                    and bottom.resize((1, 1)).getpixel((0, 0)) > 60
                    and stage_label(frame.crop((655, 51, 1265, 90))) != "Loading Graphics"
                    and matches(frame, "panel")):
                event("ready", stamp)
                result["ready_total_ms"] = round(times["ready"] - ms(requested), 3)
                frames["ready"] = frame
                break
            if time.monotonic() > deadline:
                raise RuntimeError("未能确认设置面板下的地图，停止点击")
        time.sleep(2)
        click(hwnd, 900, 752)
        deadline = time.monotonic() + 10
        while not matches(ImageGrab.grab(), "menu"):
            if time.monotonic() > deadline:
                raise RuntimeError("未能返回菜单，停止点击")
        frames["returned_menu"] = ImageGrab.grab()
        quit_at = click(hwnd, 960, 628)
        if _winapi.WaitForSingleObject(handle, 30_000) == _winapi.WAIT_TIMEOUT:
            raise subprocess.TimeoutExpired(GAME, 30)
        result["exit_code"] = _winapi.GetExitCodeProcess(handle) if entry else process.wait()
        result["exit_ms"] = round((time.perf_counter_ns() - quit_at) / 1e6, 3)
        if result["exit_code"] != 0:
            raise RuntimeError(f"游戏退出码 {result['exit_code']}")
        if "first_frame" not in times:
            raise RuntimeError("首帧未被捕获")
    except Exception as exc:
        result["error"] = str(exc)
        if hwnd and USER.GetForegroundWindow() == hwnd:
            frames["failure"] = ImageGrab.grab(bbox=box)
        raise
    finally:
        _winapi.CloseHandle(handle)
        result["stages"] = [dict(name=name, start_ms=start, end_ms=finish)
                            for (name, start), (_, finish) in zip([("created", 0)] + timeline, timeline)]
        target.write_text(json.dumps(result, indent=2, ensure_ascii=False), encoding="utf-8")
        for key, frame in (frames | strips).items():
            frame.save(out / (key + ".png"), compress_level=1)
    return result


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--variant", default="baseline")
    run(**vars(parser.parse_args()))
