"""ADB 命令封装。

设备号、属性名等一律作为参数数组传递，绝不使用 shell 拼接。
"""

from __future__ import annotations

import re
from pathlib import Path
from typing import Dict, List, Optional, Sequence, Tuple

from ..utils import paths
from ..utils.logger import get_logger
from .command import CommandResult, CommandRunner, stream_to_file
from ..utils.i18n import tr

log = get_logger("adb")

_SERIAL_RE = re.compile(r"^[A-Za-z0-9_.:-]+$")
_PROP_RE = re.compile(r"^[A-Za-z0-9._/-]+$")


class AdbWrapper:
    """ADB 命令的最小可靠封装。"""

    def __init__(self, binary: Optional[Path] = None, runner: Optional[CommandRunner] = None) -> None:
        self.binary = Path(binary) if binary else paths.executable("adb")
        self.runner = runner or CommandRunner(timeout=60)

    def available(self) -> bool:
        return self.binary.is_file()

    def _base(self, serial: Optional[str] = None) -> List[str]:
        cmd = [str(self.binary)]
        if serial:
            if not _SERIAL_RE.match(serial):
                raise ValueError(f"非法设备号：{serial}")
            cmd += ["-s", serial]
        return cmd

    def devices(self) -> List[Tuple[str, str]]:
        """返回 [(序列号, 状态)]，状态通常为 device / unauthorized / offline。"""
        if not self.available():
            return []
        result = self.runner.run(self._base() + ["devices"])
        devices: List[Tuple[str, str]] = []
        for line in result.stdout.splitlines()[1:]:
            parts = line.split()
            if len(parts) >= 2:
                devices.append((parts[0], parts[1]))
        return devices

    def shell(self, args: Sequence[str], serial: Optional[str] = None,
              timeout: int = 60) -> CommandResult:
        """执行 adb shell <args...>。"""
        if not self.available():
            return CommandResult([], -1, "", "", 0.0, tr("adb 不存在"))
        return self.runner.run(self._base(serial) + ["shell", *[str(a) for a in args]], timeout)

    def get_prop(self, key: str, serial: Optional[str] = None) -> str:
        """读取单个 system property。"""
        if not _PROP_RE.match(key):
            raise ValueError(f"非法属性名：{key}")
        result = self.shell(["getprop", key], serial, timeout=20)
        return result.stdout.strip() if result.ok else ""

    def get_props(self, keys: Sequence[str], serial: Optional[str] = None) -> Dict[str, str]:
        result: Dict[str, str] = {}
        for key in keys:
            value = self.get_prop(key, serial)
            if value:
                result[key] = value
        return result

    def battery(self, serial: Optional[str] = None) -> Dict[str, object]:
        """读取电量与充电状态，解析失败返回空字典。"""
        result = self.shell(["dumpsys", "battery"], serial, timeout=20)
        info: Dict[str, object] = {}
        if not result.ok:
            return info
        for line in result.stdout.splitlines():
            match = re.match(r"\s*level:\s*(\d+)", line)
            if match:
                info["level"] = int(match.group(1))
            match = re.match(r"\s*USB powered:\s*(true|false)", line, re.I)
            if match:
                info["usb_powered"] = match.group(1).lower() == "true"
            match = re.match(r"\s*AC powered:\s*(true|false)", line, re.I)
            if match:
                info["ac_powered"] = match.group(1).lower() == "true"
        return info

    def is_root(self, serial: Optional[str] = None) -> bool:
        return "uid=0" in self.shell(["id"], serial, timeout=20).stdout

    def list_partitions(self, serial: Optional[str] = None) -> List[str]:
        """列出 /dev/block/by-name 下的分区（需 root 或 recovery）。"""
        result = self.shell(["ls", "/dev/block/by-name"], serial, timeout=20)
        if not result.ok:
            return []
        return [line.strip() for line in result.stdout.splitlines() if line.strip()]

    def reboot(self, target: str = "normal", serial: Optional[str] = None) -> CommandResult:
        """target: normal / recovery / bootloader / fastboot / edl。"""
        allowed = {"normal": "", "recovery": "recovery", "bootloader": "bootloader",
                   "fastboot": "fastboot", "edl": "edl"}
        if target not in allowed:
            raise ValueError(f"不支持的重启目标：{target}")
        args = ["reboot"] + ([allowed[target]] if allowed[target] else [])
        log.info(tr("重启设备到 %s"), target)
        return self.runner.run(self._base(serial) + args, timeout=30)

    def push(self, local: Path, remote: str, serial: Optional[str] = None) -> CommandResult:
        return self.runner.run(self._base(serial) + ["push", str(local), remote], timeout=600)

    def pull(self, remote: str, local: Path, serial: Optional[str] = None) -> CommandResult:
        return self.runner.run(self._base(serial) + ["pull", remote, str(local)], timeout=900)

    def exec_out_to_file(self, remote_args: Sequence[str], output: Path,
                         serial: Optional[str] = None, timeout: int = 900) -> CommandResult:
        """把 adb exec-out 的二进制输出直接落盘。"""
        return stream_to_file(
            self._base(serial) + ["exec-out", *[str(a) for a in remote_args]],
            output, timeout,
        )
