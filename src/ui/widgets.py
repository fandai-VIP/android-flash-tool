"""可复用界面控件与线程工具。"""

from __future__ import annotations

import logging
from pathlib import Path
from typing import Callable

from PyQt5.QtCore import QObject, QThread, pyqtSignal
from PyQt5.QtWidgets import (
    QFileDialog, QFormLayout, QGroupBox, QHBoxLayout, QLabel,
    QPlainTextEdit, QPushButton, QVBoxLayout, QWidget,
)

from ..utils.logger import export_diagnostics
from ..utils.i18n import tr

def mode_text(mode: str) -> str:
    """设备模式显示名；每次调用时按当前语言翻译。"""
    mapping = {
        "adb": tr("开机模式 (ADB)"),
        "recovery": tr("Recovery"),
        "fastboot": tr("Fastboot"),
        "edl": tr("高通 9008 (EDL)"),
        "unknown": tr("未连接"),
    }
    return mapping.get(mode, mode)


class TaskWorker(QThread):
    """在后台线程执行耗时函数，避免界面卡死。"""

    result = pyqtSignal(object)
    error = pyqtSignal(str)
    message = pyqtSignal(str)

    def __init__(self, function: Callable, *args, parent=None, **kwargs) -> None:
        super().__init__(parent)
        self._function = function
        self._args = args
        self._kwargs = kwargs

    def run(self) -> None:
        try:
            value = self._function(*self._args, **self._kwargs)
            self.result.emit(value)
        except Exception as exc:  # 统一转成界面可读错误
            self.error.emit(f"{type(exc).__name__}: {exc}")


class QtLogHandler(logging.Handler, QObject):
    """把 Python 日志转发到界面日志面板。"""

    message = pyqtSignal(str)

    def __init__(self) -> None:
        logging.Handler.__init__(self)
        QObject.__init__(self)

    def emit(self, record: logging.LogRecord) -> None:
        try:
            self.message.emit(self.format(record))
        except Exception:  # 界面销毁时忽略
            pass


class LogPane(QWidget):
    """日志显示 + 一键导出诊断包。"""

    def __init__(self, parent=None) -> None:
        super().__init__(parent)
        self.view = QPlainTextEdit(self)
        self.view.setReadOnly(True)
        self.view.setMaximumBlockCount(3000)
        self.view.setPlaceholderText(tr("运行日志会显示在这里，导出诊断包可提交到 GitHub Issue。"))

        clear_button = QPushButton(tr("清空显示"), self)
        clear_button.clicked.connect(self.view.clear)
        export_button = QPushButton(tr("导出诊断包…"), self)
        export_button.clicked.connect(self._export)

        actions = QHBoxLayout()
        actions.addStretch(1)
        actions.addWidget(clear_button)
        actions.addWidget(export_button)

        layout = QVBoxLayout(self)
        layout.addWidget(self.view)
        layout.addLayout(actions)

    def append(self, text: str) -> None:
        self.view.appendPlainText(text)

    def _export(self) -> None:
        target, _ = QFileDialog.getSaveFileName(
            self, tr("导出诊断包"), "aft-diagnostics.zip", tr("Zip 文件 (*.zip)")
        )
        if not target:
            return
        try:
            export_diagnostics(Path(target))
            self.append(f"诊断包已导出：{target}")
        except OSError as exc:
            self.append(f"诊断包导出失败：{exc}")


class DeviceCard(QGroupBox):
    """设备状态卡片。"""

    def __init__(self, parent=None) -> None:
        super().__init__(tr("设备状态"), parent)
        self._mode = QLabel(tr("未连接"))
        self._serial = QLabel("-")
        self._model = QLabel("-")
        self._codename = QLabel("-")
        self._android = QLabel("-")
        self._bootloader = QLabel("-")
        self._battery = QLabel("-")
        self._partitions = QLabel("-")

        form = QFormLayout(self)
        form.addRow(tr("连接状态"), self._mode)
        form.addRow(tr("设备号"), self._serial)
        form.addRow(tr("机型"), self._model)
        form.addRow(tr("代号"), self._codename)
        form.addRow(tr("安卓版本"), self._android)
        form.addRow(tr("BL 锁状态"), self._bootloader)
        form.addRow(tr("电量"), self._battery)
        form.addRow(tr("分区数量"), self._partitions)

    def set_device(self, info) -> None:
        """info 为 DeviceInfo 实例。"""
        self._mode.setText(mode_text(info.mode))
        self._serial.setText(info.serial or "-")
        self._model.setText(info.model or "-")
        self._codename.setText(info.codename or "-")
        self._android.setText(info.android_version or "-")
        if info.bootloader_locked is None:
            self._bootloader.setText(tr("未知"))
        else:
            self._bootloader.setText(tr("已锁定") if info.bootloader_locked else tr("已解锁"))
        if info.battery is None:
            self._battery.setText(tr("未知"))
        else:
            suffix = tr("（充电中）") if info.charging else ""
            self._battery.setText(f"{info.battery}% {suffix}")
        self._partitions.setText(str(len(info.partitions)))


class SectionTitle(QLabel):
    """轻量分组标题。"""

    def __init__(self, text: str, parent=None) -> None:
        super().__init__(f"<b>{text}</b>", parent)
        self.setStyleSheet("padding: 6px 0px 2px 0px;")
