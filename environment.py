"""Windows 10 x64 CK2 实验环境。只在测量批次之外调用 snapshot()。"""

import argparse
import ctypes as ct
import hashlib
import json
import mmap
import re
import struct
import sys
import time
import uuid
import winreg
from pathlib import Path

import psutil


GAME = Path(r"C:\Program Files (x86)\Steam\steamapps\common\Crusader Kings II")
kernel = ct.WinDLL("kernel32", use_last_error=True)
advapi = ct.WinDLL("advapi32", use_last_error=True)
ntdll = ct.WinDLL("ntdll")
SYSTEM_FILE_CACHE_INFORMATION = 21
SYSTEM_MEMORY_LIST_INFORMATION = 80
MEMORY_PURGE_STANDBY_LIST = 4


def _check_nt(status):
    if status < 0:
        raise ct.WinError(ntdll.RtlNtStatusToDosError(status))


def cache_state():
    """不访问游戏文件。物理磁盘读写计数包括本机其他进程。"""
    # phnt/ntexapi.h 的 SYSTEM_MEMORY_LIST_INFORMATION 和 SYSTEM_FILECACHE_INFORMATION。
    pages = (ct.c_size_t * 22)()
    cache = ct.create_string_buffer(64)
    for kind, buffer in ((SYSTEM_MEMORY_LIST_INFORMATION, pages),
                         (SYSTEM_FILE_CACHE_INFORMATION, cache)):
        _check_nt(ntdll.NtQuerySystemInformation(kind, buffer, ct.sizeof(buffer), None))
    disk = psutil.disk_io_counters(nowrap=False)
    return {
        "time_ns": time.time_ns(),
        "standby_bytes": sum(pages[5:13]) * mmap.PAGESIZE,
        "file_cache_bytes": ct.c_size_t.from_buffer(cache).value,
        "physical_read_bytes": disk.read_bytes,
        "physical_write_bytes": disk.write_bytes,
        "physical_read_count": disk.read_count,
    }


def prepare_cold(*, authorized: bool):
    """仅释放系统文件缓存和待机页。保留应用工作集、脏页和缓存限制。"""
    if authorized is not True:
        raise PermissionError("冷测前须明确允许释放全系统文件缓存和待机页")

    start = time.perf_counter()
    before = cache_state()
    # TOKEN_PRIVILEGES 中每项为 LUID (2 x DWORD) 和 Attributes。
    requested = (ct.c_uint32 * 7)(2, 0, 0, 2, 0, 0, 2)
    previous = type(requested)()
    for index, name in ((1, "SeIncreaseQuotaPrivilege"), (4, "SeProfileSingleProcessPrivilege")):
        if not advapi.LookupPrivilegeValueW(None, name, ct.byref(requested, index * 4)):
            raise ct.WinError(ct.get_last_error())
    token = ct.c_void_p()
    if not advapi.OpenProcessToken(ct.c_void_p(-1), 0x20 | 0x08, ct.byref(token)):
        raise ct.WinError(ct.get_last_error())
    try:
        ok = advapi.AdjustTokenPrivileges(token, False, requested, ct.sizeof(previous),
                                          previous, ct.byref(ct.c_uint32()))
        error = ct.get_last_error()
        if not ok or error:
            raise ct.WinError(error)
        flush = ct.c_size_t(-1)
        if not kernel.SetSystemFileCacheSize(flush, flush, 0):
            raise ct.WinError(ct.get_last_error())
        command = ct.c_uint32(MEMORY_PURGE_STANDBY_LIST)
        _check_nt(ntdll.NtSetSystemInformation(SYSTEM_MEMORY_LIST_INFORMATION,
                                               ct.byref(command), ct.sizeof(command)))
    finally:
        try:
            if previous[0]:
                ok = advapi.AdjustTokenPrivileges(token, False, previous, 0, None, None)
                if not ok or ct.get_last_error():
                    raise ct.WinError(ct.get_last_error())
        finally:
            kernel.CloseHandle(token)
    return {"before": before, "after": cache_state(), "elapsed_s": time.perf_counter() - start}


def cpu_topology():
    """按 Windows CPU Set 枚举。数值较大的 efficiency_class 表示较高性能。"""
    length = ct.c_uint32()
    kernel.GetSystemCpuSetInformation(None, 0, ct.byref(length), None, 0)
    if not length.value:
        raise ct.WinError(ct.get_last_error())
    buffer = ct.create_string_buffer(length.value)
    if not kernel.GetSystemCpuSetInformation(buffer, length, ct.byref(length), None, 0):
        raise ct.WinError(ct.get_last_error())
    cpus = []
    offset = 0
    while offset < length.value:
        size, kind = struct.unpack_from("<II", buffer, offset)
        if kind == 0:
            cpu_id, group, logical, core, efficiency, flags = struct.unpack_from(
                "<IHBB2xBB", buffer, offset + 8
            )
            cpus.append(dict(group=group, logical=logical, core=core, cpu_set_id=cpu_id,
                             efficiency_class=efficiency, parked=bool(flags & 1)))
        offset += size
    return cpus


def _sha256(path):
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()


def _inventory(folder, extension):
    descriptors = sorted(folder.glob("*." + extension))
    manifest = hashlib.sha256()
    for descriptor in descriptors:
        manifest.update(descriptor.name.encode("utf-8") + b"\0")
        manifest.update(bytes.fromhex(_sha256(descriptor)))
    archives = list(folder.glob("*.zip"))
    return {"descriptors": len(descriptors), "descriptor_manifest_sha256": manifest.hexdigest(),
            "archives": len(archives), "archive_bytes": sum(p.stat().st_size for p in archives)}


def snapshot():
    """返回可公开的环境信息。描述文件盘点不等同于实际启用数量。"""
    folder = ct.create_unicode_buffer(260)
    ct.OleDLL("shell32").SHGetFolderPathW(None, 5, None, 0, folder)
    docs = Path(folder.value) / "Paradox Interactive" / "Crusader Kings II"
    settings = docs / "settings.txt"
    fields = re.findall(r"^\s*(\w+)\s*=\s*([\w.]+)\s*$", settings.read_text("utf-8"), re.M)
    public = {"x", "y", "language", "fullScreen", "borderless", "gui_scale", "vsync",
              "shadows", "multi_sampling", "anisotropic_filtering", "low_res_textures"}
    with (docs / "logs/setup.log").open(encoding="utf-8", errors="replace") as log:
        version = re.search(r"^Version: (.+)$", log.read(512), re.M).group(1)
    graphics = (docs / "logs/system.log").read_text("utf-8", errors="replace")
    config = {
        "setup_log_version": version,
        "exe_sha256": _sha256(GAME / "CK2game.exe"),
        "settings_sha256": _sha256(settings),
        "settings": {k: v for k, v in fields if k in public or k.startswith("draw_") or k.endswith("_volume")},
        "dlc_signature_sha256": _sha256(docs / "dlc_signature"),
        "dlc": _inventory(GAME / "dlc", "dlc"),
        "mod_install": _inventory(GAME / "mod", "mod"),
        "mod_documents": _inventory(docs / "mod", "mod"),
    }
    scheme = ct.c_void_p()
    error = ct.WinDLL("powrprof").PowerGetActiveScheme(None, ct.byref(scheme))
    if error:
        raise ct.WinError(error)
    try:
        guid = str(uuid.UUID(bytes_le=ct.string_at(scheme, 16)))
    finally:
        kernel.LocalFree(scheme)
    with winreg.OpenKey(winreg.HKEY_LOCAL_MACHINE, r"HARDWARE\DESCRIPTION\System\CentralProcessor\0") as key:
        model = winreg.QueryValueEx(key, "ProcessorNameString")[0].strip()
    battery = psutil.sensors_battery()
    return {
        "config": config,
        "windows": ".".join(map(str, sys.getwindowsversion()[:3])),
        "python": sys.version.split()[0],
        "psutil": psutil.__version__,
        "total_ram_bytes": psutil.virtual_memory().total,
        "cpu": model,
        "cpu_topology": cpu_topology(),
        "os_reported_mhz": psutil.cpu_freq()._asdict(),
        "power_scheme": guid,
        "power_plugged": battery.power_plugged if battery else None,
        "gpu_log": dict(re.findall(r"(Graphics device|Graphics driver|Driver version): (.+)", graphics)),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("operation", choices=("snapshot", "state", "cold"))
    parser.add_argument("--authorize", action="store_true", help="允许释放全系统文件缓存和待机页")
    args = parser.parse_args()
    if args.operation == "cold":
        result = prepare_cold(authorized=args.authorize)
    elif args.operation == "state":
        result = cache_state()
    else:
        result = snapshot()
    print(json.dumps(result, indent=2))
