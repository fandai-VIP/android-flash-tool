"""新手引导向导：一步一步走完检测 -> 校验 -> 备份 -> 确认 -> 刷机。

向导只开放安全选项，高风险分区与格式化操作不会出现在向导里。
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path

from PyQt5.QtWidgets import (
    QCheckBox, QFileDialog, QLabel, QLineEdit, QPushButton,
    QTextEdit, QVBoxLayout, QWizard, QWizardPage,
)

from ..utils import paths
from ..utils.logger import get_logger
from ..utils.i18n import tr

log = get_logger("wizard")


class IntroPage(QWizardPage):
    """免责声明确认页。"""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setTitle(tr("第 1 步：阅读免责声明"))
        text = QLabel(
            tr("刷机有风险，操作不当可能导致设备变砖或数据永久丢失。\n\n"
               "本软件仅用于技术交流，作者不对设备损坏与数据丢失承担责任。\n"
               "请确认你已自行备份重要资料，并了解机型对应的刷机流程。")
        )
        text.setWordWrap(True)
        self.agree = QCheckBox(tr("我已阅读并理解上述免责声明"))
        self.registerField("disclaimer", self.agree)
        layout = QVBoxLayout(self)
        layout.addWidget(text)
        layout.addWidget(self.agree)

    def nextId(self) -> int:
        return 1 if self.field("disclaimer") else -1


class DevicePage(QWizardPage):
    """设备检测页。"""

    def __init__(self, controller, parent=None) -> None:
        super().__init__(parent)
        self.controller = controller
        self.setTitle(tr("第 2 步：检测设备"))
        self.info = QTextEdit()
        self.info.setReadOnly(True)
        button = QPushButton(tr("重新检测"))
        button.clicked.connect(self._detect)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(tr("请将设备连接到电脑，并根据提示进入对应模式。")))
        layout.addWidget(button)
        layout.addWidget(self.info)
        self._complete = False

    def _detect(self) -> None:
        try:
            device = self.controller.detector.detect()
        except Exception as exc:
            self.info.setPlainText(f"检测失败：{exc}")
            self._complete = False
            return
        self.controller._on_device_detected(device)
        self.info.setPlainText(
            tr("状态：") + device.mode + "\n"
            + tr("型号：") + (device.model or tr("未知")) + "\n"
            + tr("代号：") + (device.codename or tr("未知")) + "\n"
            + tr("电量：") + (str(device.battery) + "%" if device.battery is not None else tr("未知"))
        )
        self._complete = device.connected
        self.completeChanged.emit()

    def isComplete(self) -> bool:
        return self._complete


class FirmwarePage(QWizardPage):
    """固件选择与校验页。"""

    def __init__(self, controller, parent=None) -> None:
        super().__init__(parent)
        self.controller = controller
        self.setTitle(tr("第 3 步：选择并校验固件"))
        self.path_edit = QLineEdit()
        self.path_edit.setPlaceholderText(tr("选择官方或可信来源的卡刷 ZIP / IMG"))
        browse = QPushButton(tr("浏览…"))
        browse.clicked.connect(self._browse)
        validate = QPushButton(tr("校验固件"))
        validate.clicked.connect(self._validate)
        self.result = QTextEdit()
        self.result.setReadOnly(True)

        layout = QVBoxLayout(self)
        layout.addWidget(self.path_edit)
        layout.addWidget(browse)
        layout.addWidget(validate)
        layout.addWidget(self.result)
        self._complete = False

    def _browse(self) -> None:
        path, _ = QFileDialog.getOpenFileName(self, tr("选择固件"), "", tr("固件 (*.zip *.img *.mbn)"))
        if path:
            self.path_edit.setText(path)
            self._complete = False
            self.completeChanged.emit()

    def _validate(self) -> None:
        path = self.path_edit.text().strip()
        if not path or not self.controller.device.connected:
            self.result.setPlainText(tr("请先连接设备并选择固件"))
            return
        cache = paths.user_data_dir() / "firmware_cache" / datetime.now().strftime("%Y%m%d_%H%M%S")
        try:
            validation = self.controller.validator.validate(Path(path), self.controller.device, "", cache)
        except Exception as exc:
            self.result.setPlainText(f"校验异常：{exc}")
            return
        self.controller._on_validation_done(validation)
        lines = [f"[错误] {item}" for item in validation.errors]
        lines += [f"[警告] {item}" for item in validation.warnings]
        lines.append(tr("结论：") + (tr("通过") if validation.ok else tr("未通过")))
        self.result.setPlainText("\n".join(lines))
        self._complete = bool(validation.ok and validation.info)
        self.completeChanged.emit()

    def isComplete(self) -> bool:
        return self._complete


class BackupPage(QWizardPage):
    """强制备份页。"""

    def __init__(self, controller, parent=None) -> None:
        super().__init__(parent)
        self.controller = controller
        self.setTitle(tr("第 4 步：备份关键分区"))
        self.info = QTextEdit()
        self.info.setReadOnly(True)
        button = QPushButton(tr("立即备份关键分区"))
        button.clicked.connect(self._backup)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(tr("EFS、基带等分区无法软件修复，刷机前必须备份。")))
        layout.addWidget(button)
        layout.addWidget(self.info)
        self._complete = False

    def _backup(self) -> None:
        targets = self.controller.device.critical_partitions
        if not targets:
            self.info.setPlainText(tr("未检测到可备份的关键分区；若设备已 root，请回主界面执行全分区备份。"))
            return
        try:
            result = self.controller.backups.create_backup(self.controller.device, targets)
        except Exception as exc:
            self.info.setPlainText(f"备份异常：{exc}")
            return
        self.controller._on_backup_done(result)
        if result.ok:
            self._complete = True
            self.info.setPlainText(f"备份完成：{result.directory}")
        else:
            self.info.setPlainText("\n".join(result.errors))
        self.completeChanged.emit()

    def isComplete(self) -> bool:
        return self._complete


class ConfirmPage(QWizardPage):
    """手动输入确认文字页。"""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.setTitle(tr("第 5 步：最终确认"))
        self.edit = QLineEdit()
        self.edit.setPlaceholderText(tr("在此输入：确认执行"))
        self.edit.textChanged.connect(self.completeChanged.emit)
        self.registerField("confirmText", self.edit)
        layout = QVBoxLayout(self)
        layout.addWidget(QLabel(
            tr("接下来将进入 Fastboot 模式并按计划刷机。刷写过程中请勿断开 USB。\n"
               "请输入「确认执行」以继续：")
        ))
        layout.addWidget(self.edit)

    def isComplete(self) -> bool:
        return self.edit.text().strip() == tr("确认执行")


class BeginnerWizard(QWizard):
    """新手向导主对象。完成后由主窗口接管刷机执行。"""

    def __init__(self, controller, parent=None) -> None:
        super().__init__(parent)
        self.setWindowTitle(tr("新手刷机引导"))
        self.setWizardStyle(QWizard.ModernStyle)
        self.controller = controller
        self.addPage(IntroPage())
        self.addPage(DevicePage(controller))
        self.addPage(FirmwarePage(controller))
        self.addPage(BackupPage(controller))
        self.addPage(ConfirmPage())
        log.info(tr("新手引导向导已打开"))
