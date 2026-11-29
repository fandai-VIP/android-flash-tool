"""Android 版本目录与设备兼容性判定。

只做只读判断，不执行刷机。判断依据来自设备检测快照：当前系统版本、
Bootloader 状态、电量、设备模式，以及固件声明的机型。最终是否放行仍由
SafetyGuard 决定；本模块用于一键刷机前的明确提示。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import List, Optional

from ..utils.i18n import LANG_EN, get_language, tr

# (数据值, 中文标签, 英文标签, API 等级, 发布年份)
ANDROID_VERSIONS: tuple[tuple[str, str, str, int, int], ...] = (
    ("latest", "最新版（自动识别）", "Latest (auto)", 37, 2026),
    ("17", "Android 17（API 37）", "Android 17 (API 37)", 37, 2026),
    ("16", "Android 16（API 36）", "Android 16 (API 36)", 36, 2025),
    ("15", "Android 15（API 35）", "Android 15 (API 35)", 35, 2024),
    ("14", "Android 14（API 34）", "Android 14 (API 34)", 34, 2023),
    ("13", "Android 13（API 33）", "Android 13 (API 33)", 33, 2022),
    ("12L", "Android 12L（API 32）", "Android 12L (API 32)", 32, 2022),
    ("12", "Android 12（API 31）", "Android 12 (API 31)", 31, 2021),
    ("11", "Android 11（API 30）", "Android 11 (API 30)", 30, 2020),
    ("10", "Android 10（API 29）", "Android 10 (API 29)", 29, 2019),
    ("9", "Android 9 Pie（API 28）", "Android 9 Pie (API 28)", 28, 2018),
    ("8.1", "Android 8.1 Oreo（API 27）", "Android 8.1 Oreo (API 27)", 27, 2017),
    ("8", "Android 8 Oreo（API 26）", "Android 8 Oreo (API 26)", 26, 2017),
    ("7.1", "Android 7.1 Nougat（API 25）", "Android 7.1 Nougat (API 25)", 25, 2016),
    ("7", "Android 7 Nougat（API 24）", "Android 7 Nougat (API 24)", 24, 2016),
    ("6", "Android 6 Marshmallow（API 23）", "Android 6 Marshmallow (API 23)", 23, 2015),
    ("5.1", "Android 5.1 Lollipop（API 22）", "Android 5.1 Lollipop (API 22)", 22, 2015),
    ("5", "Android 5 Lollipop（API 21）", "Android 5 Lollipop (API 21)", 21, 2014),
    ("4.4", "Android 4.4 KitKat（API 19）", "Android 4.4 KitKat (API 19)", 19, 2013),
    ("4.3", "Android 4.3 Jelly Bean（API 18）", "Android 4.3 Jelly Bean (API 18)", 18, 2013),
    ("4.2", "Android 4.2 Jelly Bean（API 17）", "Android 4.2 Jelly Bean (API 17)", 17, 2012),
    ("4.1", "Android 4.1 Jelly Bean（API 16）", "Android 4.1 Jelly Bean (API 16)", 16, 2012),
    ("4", "Android 4 Ice Cream Sandwich（API 14）", "Android 4 Ice Cream Sandwich (API 14)", 14, 2011),
    ("3.2", "Android 3.2 Honeycomb（API 13）", "Android 3.2 Honeycomb (API 13)", 13, 2011),
    ("3.1", "Android 3.1 Honeycomb（API 12）", "Android 3.1 Honeycomb (API 12)", 12, 2011),
    ("3", "Android 3 Honeycomb（API 11）", "Android 3 Honeycomb (API 11)", 11, 2011),
    ("2.3", "Android 2.3 Gingerbread（API 9）", "Android 2.3 Gingerbread (API 9)", 9, 2010),
    ("2.2", "Android 2.2 Froyo（API 8）", "Android 2.2 Froyo (API 8)", 8, 2010),
    ("2.1", "Android 2.1 Eclair（API 7）", "Android 2.1 Eclair (API 7)", 7, 2010),
    ("2", "Android 2 Eclair（API 5）", "Android 2 Eclair (API 5)", 5, 2009),
    ("1.6", "Android 1.6 Donut（API 4）", "Android 1.6 Donut (API 4)", 4, 2009),
    ("1.5", "Android 1.5 Cupcake（API 3）", "Android 1.5 Cupcake (API 3)", 3, 2009),
    ("1.1", "Android 1.1（API 2）", "Android 1.1 (API 2)", 2, 2008),
    ("1", "Android 1.0（API 1）", "Android 1.0 (API 1)", 1, 2008),
)


@dataclass
class CompatResult:
    """兼容性结论：blockers 非空即不可刷；warnings 仅提示。"""

    ok: bool
    level: str                      # ok / warn / block
    blockers: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    summary: str = ""

    @property
    def text(self) -> str:
        parts = list(self.blockers) + list(self.warnings)
        return "；".join(parts) if parts else self.summary


def version_label(value: str) -> str:
    for item in ANDROID_VERSIONS:
        if item[0] == value:
            return item[2] if get_language() == LANG_EN else item[1]
    return value


def version_api(value: str) -> Optional[int]:
    for item in ANDROID_VERSIONS:
        if item[0] == value:
            return item[3]
    return None


def parse_current(version: str) -> Optional[int]:
    """把 `14`、`14.0.1`、`13 (API 33)` 等字符串归一到主版本 API。"""
    if not version:
        return None
    digits = "".join(ch for ch in str(version).split()[0] if ch.isdigit() or ch == ".")
    if not digits:
        return None
    major = digits.split(".")[0]
    try:
        number = int(major)
    except ValueError:
        return None
    if number > 30:                # 已经直接给出 API 等级
        return number
    for item in ANDROID_VERSIONS:
        if item[0].split(".")[0] == str(number):
            return item[3]
    return None


def check_device(device, target: str, firmware_codename: str = "") -> CompatResult:
    """根据设备快照判断是否可以刷入目标 Android 版本。"""
    blockers: List[str] = []
    warnings: List[str] = []
    target_api = version_api(target)
    label = version_label(target)

    if target_api is None:
        blockers.append(tr("未知的目标版本，请重新选择。"))
        target_api = 0

    if not device.connected:
        blockers.append(tr("未检测到设备，请先连接设备。"))

    current_text = getattr(device, "android_version", "") or ""
    current_api = parse_current(current_text)
    if current_api and current_api > target_api:
        blockers.append(
            tr("目标版本低于当前系统 Android %s，可能被防回滚机制阻止。") % current_text
        )
    elif current_api and target_api - current_api >= 3:
        warnings.append(tr("跨多个大版本升级，请确认固件与当前底层版本兼容。"))

    if getattr(device, "mode", "") not in ("adb", "fastboot", "recovery"):
        blockers.append(tr("当前设备模式不支持刷机，请重启到 Fastboot 模式。"))

    if getattr(device, "bootloader_locked", None) is True:
        blockers.append(tr("Bootloader 处于锁定状态，无法刷入镜像。"))

    battery = getattr(device, "battery", None)
    if battery is not None and battery < 20:
        blockers.append(tr("电量低于 20%，请先充电后再刷机。"))

    codename = (getattr(device, "codename", "") or "").lower()
    declared = (firmware_codename or "").lower()
    if declared and codename and declared not in codename and codename not in declared:
        blockers.append(
            tr("固件声明机型 %s 与检测到的 %s 不一致。") % (firmware_codename, device.codename)
        )
    elif not codename:
        warnings.append(tr("无法读取完整机型信息，请人工核对固件是否匹配。"))

    if battery is None:
        warnings.append(tr("无法读取电量，请自行确认电量充足。"))

    current = current_text or tr("未知")
    if get_language() == LANG_EN:
        summary = f"Detected Android {current} · target {label} · API {target_api}"
    else:
        summary = f"检测到 Android {current} · 目标 {label} · API {target_api}"

    if blockers:
        level = "block"
    elif warnings:
        level = "warn"
    else:
        level = "ok"
    return CompatResult(
        ok=not blockers, level=level, blockers=blockers,
        warnings=warnings, summary=summary,
    )
