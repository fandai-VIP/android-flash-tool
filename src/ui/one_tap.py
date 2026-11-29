"""Android 一键刷机（Android 1 ~ 最新版）。

用户选择目标 Android 版本并提供对应官方固件，工具自动完成：
设备检测 → 兼容性判断 → 固件校验 → 关键分区备份 → 生成计划 → 安全门控 → 刷机。
不下载第三方 ROM；所有擦写仍经过 SafetyGuard 二次确认。
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Callable, List, Optional

from PyQt5.QtCore import QThread, pyqtSignal
from PyQt5.QtWidgets import (
    QCheckBox, QComboBox, QFileDialog, QHBoxLayout, QLabel, QLineEdit,
    QListWidget, QProgressBar, QPushButton, QVBoxLayout, QWidget,
)

from ..core.backup import BackupManager
from ..core.compatibility import ANDROID_VERSIONS, CompatResult, check_device, version_label
from ..core.device import DeviceDetector, DeviceInfo
from ..core.flash import FlashEngine
from ..core.firmware import FirmwareValidator
from ..core.safety import SafetyGuard
from ..utils import paths
from ..utils.i18n import LANG_EN, get_language, tr

DEVICE_KINDS = ("device", "firmware", "backup", "one_tap", "flash", "rescue", "log", "wizard")


class PipelineWorker(QThread):
    """后台串行执行一键刷机流程。"""

    stage = pyqtSignal(str, str, int)
    finished_ok = pyqtSignal(str)
    failed = pyqtSignal(str)

    def __init__(
        self,
        detector: DeviceDetector,
        validator: FirmwareValidator,
        backups: BackupManager,
        engine: FlashEngine,
        guard: SafetyGuard,
        *,
        target: str,
        firmware_path: Path,
        expected_hash: str,
        backup: bool,
        battery_ack: bool,
    ) -> None:
        super().__init__()
        self.detector = detector
        self.validator = validator
        self.backups = backups
        self.engine = engine
        self.guard = guard
        self.target = target
        self.firmware_path = firmware_path
        self.expected_hash = expected_hash
        self.backup = backup
        self.battery_ack = battery_ack

    def _emit(self, title: str, phase: str = "", percent: int | None = None) -> None:
        self.stage.emit(title, phase, -1 if percent is None else int(percent))

    def _progress(self, task, index: int, total: int) -> None:
        self._emit(tr("正在刷机"), task.partition, int(index * 100 / max(total, 1)))

    def _pause(self, message: str) -> None:
        self._emit(tr("刷机已暂停"), message.splitlines()[0] if message else "")

    def run(self) -> None:
        try:
            self._emit(tr("检测设备"), tr("读取设备信息"), 5)
            device = self.detector.detect()
            if not device.connected:
                raise RuntimeError(tr("未检测到设备，请先连接设备。"))
            self._emit(tr("检测设备"), device.model or device.codename or device.serial, 12)

            compat = check_device(device, self.target)
            if not compat.ok:
                raise RuntimeError(tr("设备不兼容：") + compat.text)
            for warning in compat.warnings:
                self._emit(tr("兼容性提示"), warning, -1)

            self._emit(tr("校验固件"), tr("解析固件与校验完整性"), 25)
            cache = paths.user_data_dir() / "firmware_cache" / datetime.now().strftime("%Y%m%d_%H%M%S")
            validation = self.validator.validate(
                Path(self.firmware_path), device, self.expected_hash, cache
            )
            if not validation.ok:
                raise RuntimeError("；".join(validation.errors) or tr("固件校验失败"))
            codename = validation.info.codenames[0] if validation.info and validation.info.codenames else ""
            compat = check_device(device, self.target, codename)
            if not compat.ok:
                raise RuntimeError(tr("设备不兼容：") + compat.text)

            backup_done = True
            if self.backup and device.critical_partitions:
                self._emit(tr("备份分区"), ", ".join(device.critical_partitions), 40)
                result = self.backups.create_backup(device, device.critical_partitions)
                backup_done = bool(result.ok)
                if not backup_done:
                    raise RuntimeError("；".join(result.errors) or tr("备份失败，已中止一键刷机。"))

            decision = self.guard.preflight(device, validation, backup_done)
            if not decision.allowed:
                raise RuntimeError(tr("安全门控拦截：") + "；".join(decision.reasons))

            self._emit(tr("生成刷机计划"), version_label(self.target), 55)
            plan = self.engine.build_plan(validation.info, device, None)
            self._emit(tr("正在刷机"), f"{len(plan.tasks)} {tr('个分区')}", 60)
            ok = self.engine.execute(plan, device, self._progress, self._pause)
            if not ok:
                raise RuntimeError(tr("刷机失败，已保留检查点。"))

            self._emit(tr("一键刷机完成"), tr("请手动重启设备"), 100)
            self.finished_ok.emit(tr("一键刷机完成，请手动重启设备并验证系统状态。"))
        except Exception as exc:
            self.failed.emit(f"{type(exc).__name__}: {exc}")


class OneTapPage(QWidget):
    """一键刷机页面：选择版本与固件，实时展示兼容性和阶段进度。"""

    stage = pyqtSignal(str, str, int)
    task_done = pyqtSignal(str)

    def __init__(
        self,
        detector: DeviceDetector,
        validator: FirmwareValidator,
        backups: BackupManager,
        engine: FlashEngine,
        guard: SafetyGuard,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self.detector = detector
        self.validator = validator
        self.backups = backups
        self.engine = engine
        self.guard = guard
        self.device_provider: Callable[[], DeviceInfo] | None = None
        self._worker: Optional[PipelineWorker] = None
        self._compat: Optional[CompatResult] = None

        root = QVBoxLayout(self)
        root.setContentsMargins(18, 14, 18, 14)
        root.setSpacing(9)

        title = QLabel(tr("一键刷 Android"))
        title.setStyleSheet("color:#ffffff;font-size:20px;font-weight:bold;")
        root.addWidget(title)

        intro = QLabel(
            tr("从 Android 1 到最新版选择目标系统，工具会根据设备信息判断能否刷入。请选择与该版本一致的官方固件；本工具不下载第三方 ROM。")
        )
        intro.setWordWrap(True)
        intro.setObjectName("mdLabel")
        root.addWidget(intro)

        version_row = QHBoxLayout()
        self.version_label = QLabel(tr("目标 Android 版本"))
        self.version_label.setObjectName("mdLabel")
        self.version_combo = QComboBox()
        self.version_combo.setObjectName("mdCombo")
        self._fill_versions()
        self.version_combo.currentIndexChanged.connect(self.refresh_compatibility)
        version_row.addWidget(self.version_label)
        version_row.addWidget(self.version_combo, 1)
        root.addLayout(version_row)

        firmware_row = QHBoxLayout()
        self.firmware_label = QLabel(tr("官方固件包"))
        self.firmware_label.setObjectName("mdLabel")
        self.firmware_edit = QLineEdit()
        self.firmware_edit.setPlaceholderText(tr("选择卡刷 ZIP / 分区 IMG / 高通 MBN"))
        browse = QPushButton(tr("浏览…"))
        browse.setObjectName("mdButton")
        browse.clicked.connect(self._browse)
        firmware_row.addWidget(self.firmware_label)
        firmware_row.addWidget(self.firmware_edit, 1)
        firmware_row.addWidget(browse)
        root.addLayout(firmware_row)

        hash_row = QHBoxLayout()
        self.hash_label = QLabel(tr("官方 SHA256（可选）"))
        self.hash_label.setObjectName("mdLabel")
        self.hash_edit = QLineEdit()
        self.hash_edit.setPlaceholderText(tr("留空则读取固件同目录的 .sha256 / .md5 文件"))
        hash_row.addWidget(self.hash_label)
        hash_row.addWidget(self.hash_edit, 1)
        root.addLayout(hash_row)

        self.compat_label = QLabel(tr("等待设备检测结果"))
        self.compat_label.setWordWrap(True)
        self.compat_label.setObjectName("mdLabel")
        root.addWidget(self.compat_label)

        options = QHBoxLayout()
        self.backup_check = QCheckBox(tr("刷机前自动备份关键分区（推荐）"))
        self.backup_check.setChecked(True)
        self.backup_check.setObjectName("mdLabel")
        self.battery_check = QCheckBox(tr("我已确认电量充足"))
        self.battery_check.setObjectName("mdLabel")
        options.addWidget(self.backup_check)
        options.addWidget(self.battery_check)
        root.addLayout(options)

        self.start_button = QPushButton(tr("开始一键刷机"))
        self.start_button.setObjectName("mdButton")
        self.start_button.setMinimumHeight(38)
        self.start_button.clicked.connect(self.start)
        root.addWidget(self.start_button)

        self.progress = QProgressBar()
        self.progress.setRange(0, 100)
        root.addWidget(self.progress)

        self.stage_title = QLabel(tr("阶段进度"))
        self.stage_title.setObjectName("mdLabel")
        root.addWidget(self.stage_title)
        self.stage_list = QListWidget()
        self.stage_list.setMaximumHeight(130)
        root.addWidget(self.stage_list)

    # ---------- 文案与兼容性 ----------

    def _fill_versions(self) -> None:
        current = self.version_combo.currentData()
        english = get_language() == LANG_EN
        self.version_combo.blockSignals(True)
        self.version_combo.clear()
        for value, zh, en, _api, _year in ANDROID_VERSIONS:
            self.version_combo.addItem(en if english else zh, value)
        index = self.version_combo.findData(current)
        self.version_combo.setCurrentIndex(max(index, 0))
        self.version_combo.blockSignals(False)

    def retranslate(self) -> None:
        self._fill_versions()
        self.version_label.setText(tr("目标 Android 版本"))
        self.firmware_label.setText(tr("官方固件包"))
        self.hash_label.setText(tr("官方 SHA256（可选）"))
        self.backup_check.setText(tr("刷机前自动备份关键分区（推荐）"))
        self.battery_check.setText(tr("我已确认电量充足"))
        self.start_button.setText(tr("开始一键刷机"))
        self.stage_title.setText(tr("阶段进度"))
        self.refresh_compatibility()

    def _browse(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, tr("选择固件"), "", tr("固件文件 (*.zip *.img *.mbn)")
        )
        if path:
            self.firmware_edit.setText(path)
            self.refresh_compatibility()

    def refresh_compatibility(self) -> None:
        """用主窗口最近一次检测结果刷新兼容性显示。"""
        device = self.device_provider() if self.device_provider else None
        codename = ""
        path = self.firmware_edit.text().strip()
        if path and Path(path).is_file():
            try:
                info = self.validator.parser.parse(Path(path))
                codename = info.codenames[0] if info.codenames else ""
            except Exception:
                codename = ""
        result = check_device(device, self.version_combo.currentData(), codename) if device else None
        self._compat = result
        if result is None:
            self.compat_label.setText(tr("等待设备检测结果"))
            self.compat_label.setStyleSheet("color:#c8d6f5;")
        else:
            self.compat_label.setText(tr("兼容性：") + result.text)
            colors = {"ok": "#a8dfb6", "warn": "#ffd98a", "block": "#ff9d9d"}
            self.compat_label.setStyleSheet(f"color:{colors.get(result.level, '#ffffff')};font-weight:bold;")

    # ---------- 流程 ----------

    def start(self) -> None:
        if self._worker is not None and self._worker.isRunning():
            return
        path = self.firmware_edit.text().strip()
        if not path or not Path(path).is_file():
            self.task_done.emit(tr("请先选择官方固件包"))
            return
        if not self.battery_check.isChecked():
            self.task_done.emit(tr("请先确认设备电量充足"))
            return
        if self._compat is not None and not self._compat.ok:
            self.task_done.emit(tr("设备不兼容：") + self._compat.text)
            return

        target = version_label(self.version_combo.currentData())
        message = tr("即将自动检测设备并刷入 %s，过程中请勿断开 USB。") % target
        if not self.guard.confirm(tr("一键刷机"), message, tr("确认执行")):
            return

        self.stage_list.clear()
        self.progress.setValue(0)
        self.start_button.setEnabled(False)
        worker = PipelineWorker(
            self.detector, self.validator, self.backups, self.engine, self.guard,
            target=self.version_combo.currentData(),
            firmware_path=Path(path),
            expected_hash=self.hash_edit.text().strip(),
            backup=self.backup_check.isChecked(),
            battery_ack=self.battery_check.isChecked(),
        )
        worker.stage.connect(self._on_stage)
        worker.finished_ok.connect(lambda message: self._finish(message))
        worker.failed.connect(lambda message: self._finish(tr("任务失败") + "：" + message))
        self._worker = worker
        worker.finished.connect(lambda: self._clear_worker(worker))
        worker.start()

    def _on_stage(self, title: str, phase: str, percent: int) -> None:
        text = " · ".join(part for part in (title, phase) if part)
        self.stage_list.addItem(text)
        self.stage_list.scrollToBottom()
        if percent >= 0:
            self.progress.setValue(percent)
        self.stage.emit(title, phase, -1 if percent < 0 else percent)

    def _finish(self, message: str) -> None:
        self.start_button.setEnabled(True)
        self.stage_list.addItem(message)
        self.stage_list.scrollToBottom()
        self.task_done.emit(message)

    def _clear_worker(self, worker: PipelineWorker) -> None:
        if self._worker is worker:
            self._worker = None
