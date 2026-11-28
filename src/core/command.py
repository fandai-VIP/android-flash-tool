"""子进程命令统一封装。

所有命令均不使用 shell=True，避免固件文件名被当作命令执行。
"""

from __future__ import annotations

import os
import subprocess
import time
from dataclasses import dataclass, field
from pathlib import Path
from typing import List

from ..utils.logger import get_logger
from ..utils.i18n import tr

log = get_logger("command")


@dataclass
class CommandResult:
    """一次命令执行的结果。"""

    args: List[str]
    returncode: int
    stdout: str
    stderr: str
    duration: float = 0.0
    error: str = ""

    @property
    def ok(self) -> bool:
        return self.returncode == 0 and not self.error

    @property
    def output(self) -> str:
        return (self.stdout or "") + ("\n" + self.stderr if self.stderr else "")

    def first_line(self) -> str:
        for line in self.output.splitlines():
            if line.strip():
                return line.strip()
        return ""


@dataclass
class CommandRunner:
    """带超时的命令执行器。"""

    timeout: int = 60
    last_result: CommandResult = field(default=None, repr=False)  # type: ignore[assignment]

    def run(self, args: List[str], timeout: int | None = None) -> CommandResult:
        args = [str(arg) for arg in args]
        started = time.monotonic()
        kwargs = {}
        if os.name == "nt":
            kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
        try:
            proc = subprocess.run(
                args,
                capture_output=True,
                text=True,
                encoding="utf-8",
                errors="replace",
                timeout=timeout or self.timeout,
                **kwargs,
            )
            result = CommandResult(
                args=args,
                returncode=proc.returncode,
                stdout=proc.stdout,
                stderr=proc.stderr,
                duration=time.monotonic() - started,
            )
        except FileNotFoundError:
            result = CommandResult(args, -1, "", "", time.monotonic() - started,
                                   f"可执行文件不存在：{args[0]}")
        except subprocess.TimeoutExpired:
            result = CommandResult(args, -2, "", "", time.monotonic() - started,
                                   f"命令超时：{' '.join(args)}")
        except OSError as exc:
            result = CommandResult(args, -3, "", "", time.monotonic() - started, str(exc))

        self.last_result = result
        log.debug(tr("命令 %s -> rc=%s (%.2fs)"), " ".join(args), result.returncode, result.duration)
        if not result.ok:
            log.warning(tr("命令失败：%s | %s"), " ".join(args), result.error or result.first_line())
        return result


def stream_to_file(args: List[str], output: Path, timeout: int = 900) -> CommandResult:
    """把命令 stdout 流式写入文件（用于 dd 回读分区，避免内存爆炸）。"""
    output = Path(output)
    output.parent.mkdir(parents=True, exist_ok=True)
    started = time.monotonic()
    kwargs = {}
    if os.name == "nt":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    try:
        with output.open("wb") as sink:
            proc = subprocess.run(
                [str(a) for a in args], stdout=sink, stderr=subprocess.PIPE,
                timeout=timeout, **kwargs
            )
        result = CommandResult(
            [str(a) for a in args], proc.returncode, "",
            proc.stderr.decode("utf-8", errors="replace") if proc.stderr else "",
            time.monotonic() - started,
        )
    except (OSError, subprocess.TimeoutExpired) as exc:
        result = CommandResult([str(a) for a in args], -1, "", "",
                               time.monotonic() - started, str(exc))
    log.debug(tr("流式命令 -> rc=%s (%.2fs)"), result.returncode, result.duration)
    return result
