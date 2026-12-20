"""实验用启动进程，仅在启动期间调度到性能核。"""

import atexit
from pathlib import Path
import subprocess

import psutil

from environment import cpu_topology


class PcoreProcess(subprocess.Popen):
    def __init__(self, game: Path, arguments=()):
        cpus = cpu_topology()
        classes = {cpu["efficiency_class"] for cpu in cpus}
        if len(classes) < 2 or any(cpu["group"] != 0 for cpu in cpus):
            raise RuntimeError("性能核对照需要单处理器组的混合架构 CPU")
        fastest = max(classes)
        pcores = {cpu["logical"] for cpu in cpus if cpu["efficiency_class"] == fastest}
        super().__init__([game, *arguments], cwd=game.parent)
        self._game = psutil.Process(self.pid)
        self._before = self._game.cpu_affinity()
        self._startup = sorted(pcores.intersection(self._before))
        if not self._startup or self._startup == self._before:
            raise RuntimeError("游戏可用处理器中无法形成性能核对照")
        self._game.cpu_affinity(self._startup)
        # 计时中断时游戏可能仍在运行，退出计时进程前也要恢复调度。
        atexit.register(self.restore)

    def restore(self) -> dict:
        if self.poll() is not None:
            return {"exit_code": self.returncode}
        self._game.cpu_affinity(self._before)
        atexit.unregister(self.restore)
        return dict(arguments=self.args[1:], affinity_before=self._before, affinity_startup=self._startup,
                    affinity_restored=self._game.cpu_affinity())
