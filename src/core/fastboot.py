"""Fastboot 命令封装。

所有刷写动作都经过显式方法，便于安全门控统一拦截。
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, List, Optional

from ..utils import paths
from ..utils.logger import get_logger
from .command import CommandResult, CommandRunner
from ..utils.i18n import tr

log = get_logger("fastboot")

_PARTITION_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9_.-]{0,63}$")


class FastbootWrapper:
    """Fastboot 命令的最小可靠封装。"""

    def __init__(self, binary: Optional[Path] = None, runner: Optional[CommandRunner] = None) -> None:
        self.binary = Path(binary) if binary else paths.executable("fastboot")
        self.runner = runner or CommandRunner(timeout=60)

    def available(self) -> bool:
        return self.binary.is_file()

    def _base(self, serial: Optional[str] = None) -> List[str]:
        cmd = [str(self.binary)]
        if serial:
            if not _PARTITION_RE.match(serial):
                raise ValueError(f"非法设备号：{serial}")
            cmd += ["-s", serial]
        return cmd

    @staticmethod
    def validate_partition(name: str) -> str:
        if not _PARTITION_RE.match(name):
            raise ValueError(f"非法分区名：{name}")
        return name

    def devices(self) -> List[str]:
        if not self.available():
            return []
        result = self.runner.run(self._base() + ["devices"], timeout=20)
        return [line.split()[0] for line in result.stdout.splitlines() if line.strip()]

    def getvar(self, name: str, serial: Optional[str] = None, timeout: int = 20) -> str:
        """读取单个 getvar 变量。"""
        self.validate_partition(name)
        result = self.runner.run(self._base(serial) + ["getvar", name], timeout)
        for line in result.stdout.splitlines():
            if line.startswith(f"{name}: "):
                return line.split(": ", 1)[1].strip()
        return ""

    def getvar_all(self, serial: Optional[str] = None) -> Dict[str, str]:
        """解析 fastboot getvar all 的完整变量表。"""
        result = self.runner.run(self._base(serial) + ["getvar", "all"], timeout=30)
        variables: Dict[str, str] = {}
        for line in result.stdout.splitlines():
            clean = re.sub(r"^\(bootloader\)\s*", "", line.strip())
            if ": " in clean and not clean.startswith("OKAY") and not clean.startswith("FAIL"):
                key, value = clean.split(": ", 1)
                variables[key.strip()] = value.strip()
        return variables

    def flash(self, partition: str, image: Path, serial: Optional[str] = None,
              timeout: int = 300) -> CommandResult:
        """刷写单个分区。调用方必须已通过安全门控。"""
        self.validate_partition(partition)
        image = Path(image)
        if not image.is_file():
            return CommandResult([], -1, "", "", 0.0, f"镜像不存在：{image}")
        log.warning(tr("准备刷写分区 %s <- %s"), partition, image.name)
        return self.runner.run(self._base(serial) + ["flash", partition, str(image)], timeout)

    def erase(self, partition: str, serial: Optional[str] = None) -> CommandResult:
        self.validate_partition(partition)
        log.warning(tr("准备擦除分区 %s"), partition)
        return self.runner.run(self._base(serial) + ["erase", partition], timeout=120)

    def format(self, partition: str, serial: Optional[str] = None) -> CommandResult:
        self.validate_partition(partition)
        log.warning(tr("准备格式化分区 %s"), partition)
        return self.runner.run(self._base(serial) + ["format", partition], timeout=180)

    def boot(self, image: Path, serial: Optional[str] = None) -> CommandResult:
        image = Path(image)
        if not image.is_file():
            return CommandResult([], -1, "", "", 0.0, f"镜像不存在：{image}")
        return self.runner.run(self._base(serial) + ["boot", str(image)], timeout=180)

    def set_active(self, slot: str, serial: Optional[str] = None) -> CommandResult:
        if slot not in {"a", "b"}:
            raise ValueError(f"非法槽位：{slot}")
        return self.runner.run(self._base(serial) + ["set_active", slot], timeout=60)

    def reboot(self, target: str = "normal", serial: Optional[str] = None) -> CommandResult:
        args = [] if target == "normal" else ([target] if target in {"bootloader", "recovery", "fastboot"} else [])
        if target not in {"normal", "bootloader", "recovery", "fastboot"}:
            raise ValueError(f"不支持的重启目标：{target}")
        log.info("Fastboot 重启到 %s", target)
        return self.runner.run(self._base(serial) + ["reboot", *args], timeout=60)
