"""安全门控：不可突破的红线都集中在这里。

原则：
1. 任何擦除/刷写必须有显式确认，且高风险操作需手动输入「确认执行」。
2. 机型不匹配、固件校验失败、电量不足 —— 一律禁止刷机。
3. 没有确认器（例如被脚本直接调用）时默认拒绝，绝不静默放行。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from typing import Callable, List, Optional

from ..utils.config import Config
from ..utils.logger import get_logger
from .device import DeviceInfo, MODE_EDL, MODE_UNKNOWN
from .firmware import ValidationResult
from ..utils.i18n import tr

log = get_logger("safety")

def confirm_text() -> str:
    """当前语言下的手动确认文字（安全红线：必须原样输入）。"""
    return tr("确认执行")


ConfirmCallback = Callable[[str, str, str], bool]


class SafetyError(RuntimeError):
    """安全门控拒绝操作时抛出。"""


@dataclass
class SafetyDecision:
    """预检结论。"""

    allowed: bool
    reasons: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)

    def raise_if_blocked(self) -> None:
        if not self.allowed:
            raise SafetyError("；".join(self.reasons))


class SafetyGuard:
    """所有危险操作的统一守门人。"""

    def __init__(self, config: Optional[Config] = None,
                 confirmer: Optional[ConfirmCallback] = None) -> None:
        self.config = config or Config()
        self._confirmer = confirmer

    def set_confirmer(self, callback: ConfirmCallback) -> None:
        """由界面层注入弹窗确认器。"""
        self._confirmer = callback

    def preflight(self, device: DeviceInfo,
                  validation: Optional[ValidationResult] = None,
                  backup_done: bool = False,
                  mode: Optional[str] = None) -> SafetyDecision:
        """刷机前预检。返回被拒绝的原因列表，界面据此禁用按钮。"""
        reasons: List[str] = []
        warnings: List[str] = []
        current_mode = mode or self.config.get("mode", "beginner")

        if not device.connected or device.mode == MODE_UNKNOWN:
            reasons.append(tr("未检测到设备"))
        if validation is None:
            reasons.append(tr("尚未选择并校验固件"))
        else:
            if not validation.ok:
                reasons.extend(validation.errors)
            if not validation.verified and current_mode == "beginner":
                reasons.append(tr("固件未通过完整性校验，新手模式禁止刷机"))
            elif not validation.verified:
                warnings.append(tr("固件未通过完整性校验，请确认来源可靠"))

        minimum = int(self.config.get("min_battery", 20))
        if device.battery is not None:
            if device.battery < minimum:
                reasons.append(f"电量不足：当前 {device.battery}%，低于安全阈值 {minimum}%")
            elif device.battery < minimum + 10:
                warnings.append(f"电量偏低（{device.battery}%），建议充电后再刷机")
        elif device.mode != MODE_EDL:
            warnings.append(tr("无法读取电量，请确认设备电量充足"))

        if validation and validation.info and validation.info.kind == "mbn":
            if device.mode != MODE_EDL:
                reasons.append(tr("MBN 固件仅允许在 9008(EDL) 模式下刷写"))
        elif device.mode == MODE_EDL:
            reasons.append(tr("设备处于 9008 模式，普通 ADB/Fastboot 固件无法刷写"))

        if (current_mode == "beginner" and self.config.get("auto_backup_critical", True)
                and device.critical_partitions and not backup_done):
            reasons.append(tr("新手模式必须先备份关键分区：") + ", ".join(device.critical_partitions))

        if device.bootloader_locked is True and validation and validation.info:
            if validation.info.kind == "zip":
                warnings.append(tr("Bootloader 处于锁定状态，卡刷包可能无法刷入"))

        decision = SafetyDecision(allowed=not reasons, reasons=reasons, warnings=warnings)
        log.info(tr("刷机预检：%s | 拒绝=%s"), tr("通过") if decision.allowed else tr("拦截"),
                 "；".join(reasons) or tr("无"))
        return decision

    def confirm(self, title: str, message: str, confirm_text: str = "") -> bool:
        """通用二次确认。无确认器时默认拒绝（fail-closed）。"""
        if self._confirmer is None:
            log.error(tr("未注册确认器，操作被拒绝：%s"), title)
            return False
        try:
            approved = bool(self._confirmer(title, message, confirm_text))
        except Exception as exc:  # 界面回调异常同样视为拒绝
            log.exception(tr("确认回调异常：%s"), exc)
            return False
        log.info(tr("确认结果：%s -> %s"), title, tr("同意") if approved else tr("拒绝"))
        return approved

    def confirm_dangerous(self, operation: str, details: str) -> bool:
        """高风险操作：必须手动输入「确认执行」。"""
        token = confirm_text()
        message = (
            tr("高风险操作：") + operation + "\n\n" + details + "\n\n"
            + tr("此操作不可撤销，可能导致设备变砖或数据永久丢失。\n如确认继续，请在下方输入：")
            + token
        )
        return self.confirm(tr("危险操作确认 - ") + operation, message, token)

    def confirm_flash(self, partition: str, image: str) -> bool:
        """每一次刷写都要单独确认，禁止批量静默刷写。"""
        message = (
            tr("即将刷写分区：") + partition + "\n" + tr("镜像文件：") + image + "\n\n"
            + tr("刷写过程中请勿断开 USB 或关闭程序。确认继续吗？")
        )
        return self.confirm(tr("刷写确认"), message, "")
