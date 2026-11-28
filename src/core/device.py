"""设备状态检测：开机 / Recovery / Fastboot / 高通 9008(EDL)。

检测过程只读，不会向设备写入任何数据。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Any, Dict, List, Optional

from ..utils import drivers
from ..utils.logger import get_logger
from .adb import AdbWrapper
from .fastboot import FastbootWrapper
from ..utils.i18n import tr

log = get_logger("device")

MODE_ADB = "adb"
MODE_RECOVERY = "recovery"
MODE_FASTBOOT = "fastboot"
MODE_EDL = "edl"
MODE_UNKNOWN = "unknown"

_CRITICAL_PARTITIONS = ("efs", "modem", "persist", "nvdata", "frp", "nvram", "fsg", "mfg")


@dataclass
class DeviceInfo:
    """设备快照。所有字段均为只读检测结果。"""

    serial: str = ""
    mode: str = MODE_UNKNOWN
    codename: str = ""
    model: str = ""
    android_version: str = ""
    bootloader_locked: Optional[bool] = None
    battery: Optional[int] = None
    charging: Optional[bool] = None
    root: bool = False
    partitions: List[str] = field(default_factory=list)
    fastboot_vars: Dict[str, str] = field(default_factory=dict)
    edl_ports: List[str] = field(default_factory=list)

    @property
    def connected(self) -> bool:
        return self.mode != MODE_UNKNOWN

    @property
    def critical_partitions(self) -> List[str]:
        """设备中实际存在的关键分区，用于强制备份。"""
        present = {p.lower() for p in self.partitions}
        return [p for p in _CRITICAL_PARTITIONS if p in present]

    def to_dict(self) -> Dict[str, Any]:
        return {
            "serial": self.serial,
            "mode": self.mode,
            "codename": self.codename,
            "model": self.model,
            "android_version": self.android_version,
            "bootloader_locked": self.bootloader_locked,
            "battery": self.battery,
            "charging": self.charging,
            "root": self.root,
            "partitions": self.partitions,
            "edl_ports": self.edl_ports,
        }


class DeviceDetector:
    """组合 ADB / Fastboot / 串口检测结果，生成统一设备快照。"""

    def __init__(self, adb: Optional[AdbWrapper] = None,
                 fastboot: Optional[FastbootWrapper] = None) -> None:
        self.adb = adb or AdbWrapper()
        self.fastboot = fastboot or FastbootWrapper()

    def detect(self) -> DeviceInfo:
        adb_devices = [item for item in self.adb.devices() if item[1] == "device"]
        fastboot_devices = self.fastboot.devices()
        edl = drivers.detect_edl() if not adb_devices and not fastboot_devices else {"ready": False, "ports": []}

        info = DeviceInfo()
        if adb_devices:
            self._fill_from_adb(info, adb_devices[0][0])
        elif fastboot_devices:
            self._fill_from_fastboot(info, fastboot_devices[0])
        elif edl.get("ready"):
            info.mode = MODE_EDL
            info.edl_ports = list(edl.get("ports", []))
            info.serial = info.edl_ports[0] if info.edl_ports else ""
        else:
            log.info(tr("未检测到设备"))
            return info

        log.info(tr("设备检测完成：模式=%s 代号=%s 电量=%s"), info.mode, info.codename or tr("未知"), info.battery)
        return info

    def _fill_from_adb(self, info: DeviceInfo, serial: str) -> None:
        info.serial = serial
        bootmode = self.adb.get_prop("ro.bootmode", serial).lower()
        info.mode = MODE_RECOVERY if "recovery" in bootmode else MODE_ADB

        keys = {
            "codename": "ro.product.device",
            "codename_alt": "ro.build.product",
            "board": "ro.product.board",
            "model": "ro.product.model",
            "android_version": "ro.build.version.release",
            "flash_locked": "ro.boot.flash.locked",
            "verified_boot": "ro.boot.verifiedbootstate",
        }
        props = self.adb.get_props(keys.values(), serial)
        info.codename = props.get("ro.product.device") or props.get("ro.build.product") or props.get("ro.product.board") or ""
        info.model = props.get("ro.product.model", "")
        info.android_version = props.get("ro.build.version.release", "")

        locked = props.get("ro.boot.flash.locked", "")
        verified = props.get("ro.boot.verifiedbootstate", "").lower()
        if locked == "1" or verified == "green":
            info.bootloader_locked = True
        elif locked == "0" or verified in {"orange", "yellow"}:
            info.bootloader_locked = False

        battery = self.adb.battery(serial)
        if "level" in battery:
            info.battery = int(battery["level"])
        info.charging = bool(battery.get("usb_powered") or battery.get("ac_powered"))
        info.root = self.adb.is_root(serial)
        info.partitions = self.adb.list_partitions(serial)

    def _fill_from_fastboot(self, info: DeviceInfo, serial: str) -> None:
        info.serial = serial
        info.mode = MODE_FASTBOOT
        info.fastboot_vars = self.fastboot.getvar_all(serial)
        variables = info.fastboot_vars
        info.codename = variables.get("product", "")
        info.bootloader_locked = (
            variables.get("unlocked", "").lower() == "no"
            if "unlocked" in variables else None
        )
        info.partitions = sorted(
            key.split(":", 1)[1]
            for key in variables
            if key.startswith("partition-size:") and ":" in key
        )
