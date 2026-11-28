"""驱动检测与引导。

仅做「只读检测 + 打开官方说明页」，不会静默安装任何驱动。
"""

from __future__ import annotations

import os
import subprocess
import webbrowser
from typing import Dict, List

from . import paths
from .i18n import tr
from .logger import get_logger

log = get_logger("drivers")

DRIVER_GUIDES: Dict[str, str] = {
    "adb": "https://developer.android.com/studio/run/win-usb",
    "qualcomm": "https://www.qualcomm.com/developer/software/usb-drivers",
    "mediatek": "https://www.mediatek.com/developers",
    "platform_tools": "https://developer.android.com/tools/releases/platform-tools",
}

_EDL_KEYWORDS = ("qualcomm", "9008", "qdl", "hs-usb", "diag")


def _run(cmd: List[str], timeout: int = 20) -> subprocess.CompletedProcess:
    kwargs = {}
    if os.name == "nt":
        kwargs["creationflags"] = getattr(subprocess, "CREATE_NO_WINDOW", 0)
    return subprocess.run(
        cmd, capture_output=True, text=True, encoding="utf-8", errors="replace",
        timeout=timeout, **kwargs
    )


def _binary_ready(name: str) -> bool:
    return paths.executable(name).is_file()


def detect_adb() -> Dict[str, object]:
    """检测 ADB 可执行文件与在线设备。"""
    result: Dict[str, object] = {"ready": False, "devices": [], "message": ""}
    if not _binary_ready("adb"):
        result["message"] = tr("未找到 bin/adb.exe，请先把官方 Platform Tools 放入 bin 目录。")
        return result
    try:
        proc = _run([str(paths.executable("adb")), "devices"])
    except (OSError, subprocess.TimeoutExpired) as exc:
        result["message"] = f"adb 执行失败：{exc}"
        return result

    devices = []
    for line in proc.stdout.splitlines()[1:]:
        parts = line.split()
        if len(parts) >= 2 and parts[1] == "device":
            devices.append(parts[0])
    result["ready"] = bool(devices)
    result["devices"] = devices
    result["message"] = tr("ADB 正常") if devices else tr("未检测到处于开机/Recovery 的设备")
    log.info(tr("ADB 检测：%s"), result["message"])
    return result


def detect_fastboot() -> Dict[str, object]:
    """检测 Fastboot 可执行文件与在线设备。"""
    result: Dict[str, object] = {"ready": False, "devices": [], "message": ""}
    if not _binary_ready("fastboot"):
        result["message"] = tr("未找到 bin/fastboot.exe。")
        return result
    try:
        proc = _run([str(paths.executable("fastboot")), "devices"])
    except (OSError, subprocess.TimeoutExpired) as exc:
        result["message"] = f"fastboot 执行失败：{exc}"
        return result

    devices = [line.split()[0] for line in proc.stdout.splitlines() if line.strip()]
    result["ready"] = bool(devices)
    result["devices"] = devices
    result["message"] = "Fastboot 正常" if devices else tr("未检测到 Fastboot 设备")
    log.info("Fastboot 检测：%s", result["message"])
    return result


def detect_serial_ports() -> List[str]:
    """枚举 Windows 串口设备描述，用于识别 EDL(9008) / MTK 端口。"""
    if os.name != "nt":
        return []
    try:
        proc = _run(["pnputil", "/enum-devices", "/connected", "/class", "Ports"])
    except (OSError, subprocess.TimeoutExpired) as exc:
        log.warning(tr("串口枚举失败：%s"), exc)
        return []

    ports: List[str] = []
    for line in proc.stdout.splitlines():
        if "Instance ID" in line or "Device Description" in line or tr("端口") in line:
            value = line.split(":", 1)[-1].strip()
            if value:
                ports.append(value)
    return ports


def detect_edl() -> Dict[str, object]:
    """检测高通 9008 端口（EDL）。"""
    ports = detect_serial_ports()
    matches = [
        port for port in ports
        if any(keyword in port.lower() for keyword in _EDL_KEYWORDS)
    ]
    return {
        "ready": bool(matches),
        "ports": matches,
        "message": tr("检测到 9008 端口") if matches else tr("未检测到 9008 端口"),
    }


def driver_report() -> Dict[str, object]:
    """汇总环境报告，给出可执行的修复建议。"""
    adb = detect_adb()
    fastboot = detect_fastboot()
    edl = detect_edl()
    advisories: List[str] = []

    if not _binary_ready("adb") or not _binary_ready("fastboot"):
        advisories.append(tr("bin 目录缺少官方 Platform Tools，请从 Google 官网下载后解压到 bin。"))
    if not adb["ready"] and not fastboot["ready"] and not edl["ready"]:
        advisories.append(tr("未发现任何设备：请确认 USB 线支持数据传输、已开启 USB 调试，并安装对应驱动。"))
    if edl["ready"]:
        advisories.append(tr("设备处于 9008 模式，需安装高通 HS-USB QDLoader 驱动后才能使用线刷工具。"))

    return {
        "adb": adb,
        "fastboot": fastboot,
        "edl": edl,
        "advisories": advisories,
        "guides": DRIVER_GUIDES,
    }


def open_guide(key: str) -> bool:
    """在默认浏览器打开官方驱动/工具说明页。"""
    url = DRIVER_GUIDES.get(key)
    if not url:
        log.warning(tr("未知引导项：%s"), key)
        return False
    webbrowser.open(url)
    return True
