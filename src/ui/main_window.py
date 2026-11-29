"""主窗口：设备检测、固件校验、备份还原、一键刷机、双模式刷机、救砖工具。"""

from __future__ import annotations

import logging
from datetime import datetime
from pathlib import Path

from PyQt5 import QtCore
from PyQt5.QtCore import Q_ARG, Q_RETURN_ARG, Qt, pyqtSlot
from PyQt5.QtWidgets import (
    QApplication, QComboBox, QDialog, QFileDialog, QGroupBox, QHBoxLayout,
    QInputDialog, QLabel, QLineEdit, QListWidget, QMainWindow, QMessageBox,
    QProgressBar, QPushButton, QTableWidget, QTableWidgetItem, QTabWidget,
    QTextEdit, QVBoxLayout, QWidget,
)

from ..core.backup import BackupManager
from ..core.device import DeviceDetector, DeviceInfo
from ..core.flash import FlashEngine, FlashPlan
from ..core.firmware import FirmwareValidator
from ..core.safety import SafetyGuard
from ..utils import drivers, paths
from ..utils.config import Config
from ..utils.logger import get_logger
from ..utils.i18n import LANG_EN, LANG_ZH, SUPPORTED_LANGUAGES, get_language, load_from_config, set_language, tr
from .android_home import AndroidStatusBar, HomeScreen, WALLPAPER, apply_android_style
from .backdrop import BackdropWidget
from .one_tap import OneTapPage
from .widgets import DeviceCard, LogPane, QtLogHandler, TaskWorker

TAB_HOME, TAB_DEVICE, TAB_FIRMWARE, TAB_BACKUP = 0, 1, 2, 3
TAB_ONE_TAP, TAB_FLASH, TAB_TOOLS, TAB_LOG = 4, 5, 6, 7

log = get_logger("ui")


class MainWindow(QMainWindow):
    """应用主窗口。所有危险操作都通过 SafetyGuard 二次确认。"""

    def __init__(self) -> None:
        super().__init__()
        self.resize(1040, 780)
        self.setMinimumSize(900, 640)

        # 先读配置与语言，再构建界面，保证首屏即为正确语言
        self.config = Config()
        load_from_config(self.config)
        self.setWindowTitle(tr("Android Flash Tool - 无损刷机工具"))

        self.guard = SafetyGuard(self.config, confirmer=self._confirm)
        self.detector = DeviceDetector()
        self.validator = FirmwareValidator()
        self.backups = BackupManager(config=self.config)
        self.engine = FlashEngine(guard=self.guard, config=self.config, backup_manager=self.backups)

        self.device = DeviceInfo()
        self.validation = None
        self.plan: FlashPlan | None = None
        self.backup_done = False
        self._workers: list[TaskWorker] = []

        self._build_ui()
        self._install_log_bridge()
        self._update_gates()

        if self.config.get("first_run", True):
            QMessageBox.warning(
                self, tr("免责声明"),
                tr("刷机有风险，操作不当可能导致设备变砖或数据永久丢失。\n\n"
                   "本软件仅用于技术交流，作者不对任何设备损坏或数据丢失承担责任。\n"
                   "使用前请完整阅读 README.md 中的免责声明，并自行备份重要数据。"),
            )
            self.config.set("first_run", False)
            self.config.save()

    # ---------- 界面构建 ----------

    def _build_ui(self) -> None:
        tools_menu = self.menuBar().addMenu(tr("工具"))
        wizard_action = tools_menu.addAction(tr("新手引导向导"))
        wizard_action.triggered.connect(self._open_wizard)

        central = BackdropWidget(WALLPAPER, self, fallback="#14182b")
        central.setObjectName("mdCentral")
        self.setCentralWidget(central)
        apply_android_style(QApplication.instance())
        root = QVBoxLayout(central)

        # 全局状态栏：任务胶囊在所有页面实时显示任务进度
        self.global_status = AndroidStatusBar(central)
        root.addWidget(self.global_status)

        banner = QLabel(
            tr("⚠ 免责声明：刷机有风险！本软件仅作技术交流，作者不承担设备损坏与数据丢失责任。"
               "操作前请完整备份并阅读文档。")
        )
        banner.setWordWrap(True)
        banner.setObjectName("mdBanner")
        root.addWidget(banner)

        toolbar = QHBoxLayout()
        mode_label = QLabel(tr("工作模式："))
        mode_label.setObjectName("mdLabel")
        toolbar.addWidget(mode_label)
        self.mode_combo = QComboBox()
        self.mode_combo.setObjectName("mdCombo")
        self.mode_combo.addItem(tr("新手引导模式"), "beginner")
        self.mode_combo.addItem(tr("高级模式"), "advanced")
        index = self.mode_combo.findData(self.config.get("mode", "beginner"))
        self.mode_combo.setCurrentIndex(max(index, 0))
        self.mode_combo.currentIndexChanged.connect(self._on_mode_changed)
        toolbar.addWidget(self.mode_combo)
        toolbar.addStretch(1)

        # 语言切换器：置于工具栏右侧，切换后立即重建界面
        lang_label = QLabel(tr("语言") + "：")
        lang_label.setObjectName("mdLabel")
        toolbar.addWidget(lang_label)
        self.lang_combo = QComboBox()
        self.lang_combo.setObjectName("mdCombo")
        for code, label in SUPPORTED_LANGUAGES:
            self.lang_combo.addItem(label, code)
        lang_index = self.lang_combo.findData(get_language())
        self.lang_combo.setCurrentIndex(max(lang_index, 0))
        self.lang_combo.currentIndexChanged.connect(self._on_language_changed)
        toolbar.addWidget(self.lang_combo)

        refresh = QPushButton(tr("重新检测设备"))
        refresh.setObjectName("mdButton")
        refresh.clicked.connect(self._refresh_device)
        toolbar.addWidget(refresh)
        root.addLayout(toolbar)

        self.device_card = DeviceCard()
        root.addWidget(self.device_card)

        self.tabs = QTabWidget()
        self.home = HomeScreen(
            entries=[
                {"icon": "device", "label": tr("设备"), "index": TAB_DEVICE},
                {"icon": "firmware", "label": tr("固件"), "index": TAB_FIRMWARE},
                {"icon": "backup", "label": tr("备份"), "index": TAB_BACKUP},
                {"icon": "one_tap", "label": tr("一键刷机"), "index": TAB_ONE_TAP},
                {"icon": "flash", "label": tr("刷机"), "index": TAB_FLASH},
                {"icon": "rescue", "label": tr("救砖"), "index": TAB_TOOLS},
                {"icon": "log", "label": tr("日志"), "index": TAB_LOG},
                {"icon": "wizard", "label": tr("向导"), "action": "wizard"},
            ],
            status_provider=lambda: self.status.text() if hasattr(self, "status") else "",
            status_bar=self.global_status,
        )
        self.home.navigate.connect(self.tabs.setCurrentIndex)
        self.home.quick.connect(self._on_quick_action)
        self.tabs.addTab(self.home, tr("主屏幕"))
        self.tabs.addTab(self._build_device_tab(), tr("设备与环境"))
        self.tabs.addTab(self._build_firmware_tab(), tr("固件校验"))
        self.tabs.addTab(self._build_backup_tab(), tr("备份与还原"))
        self.one_tap = OneTapPage(
            self.detector, self.validator, self.backups, self.engine, self.guard
        )
        self.one_tap.device_provider = lambda: self.device
        self.one_tap.stage.connect(
            lambda title, phase, percent: self.home.set_task(title, phase, percent)
        )
        self.one_tap.task_done.connect(lambda message: self.home.clear_task(message))
        self.tabs.addTab(self.one_tap, tr("一键刷机"))
        self.tabs.addTab(self._build_flash_tab(), tr("刷机"))
        self.tabs.addTab(self._build_tools_tab(), tr("救砖与工具"))
        self.log_pane = LogPane()
        self.tabs.addTab(self.log_pane, tr("日志"))
        root.addWidget(self.tabs)
        self.tabs.currentChanged.connect(self._on_tab_changed)

        self.status = QLabel(tr("就绪"))
        root.addWidget(self.status)
        self._on_tab_changed(self.tabs.currentIndex())

    def _build_device_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        group = QGroupBox(tr("设备状态与模式切换"))
        box = QVBoxLayout(group)

        row1 = QHBoxLayout()
        for text, target in ((tr("重启开机"), "normal"), (tr("进入 Recovery"), "recovery"),
                             (tr("进入 Fastboot"), "fastboot"), (tr("进入 9008(EDL)"), "edl")):
            button = QPushButton(text)
            button.clicked.connect(lambda _=False, t=target: self._reboot(t))
            row1.addWidget(button)
        box.addLayout(row1)

        row2 = QHBoxLayout()
        drivers_button = QPushButton(tr("检测并修复驱动"))
        drivers_button.clicked.connect(self._check_drivers)
        row2.addWidget(drivers_button)
        for key, label in (("adb", tr("ADB 驱动说明")), ("qualcomm", tr("高通驱动说明")),
                           ("mediatek", tr("联发科驱动说明"))):
            button = QPushButton(label)
            button.clicked.connect(lambda _=False, k=key: drivers.open_guide(k))
            row2.addWidget(button)
        box.addLayout(row2)
        layout.addWidget(group)

        tips = QLabel(
            tr("提示：电量低于 20% 会强制禁止刷机；检测不到的设备请确认 USB 数据线、"
               "USB 调试开关与厂商驱动。EDL 模式需要高通 HS-USB QDLoader 驱动。")
        )
        tips.setWordWrap(True)
        layout.addWidget(tips)
        layout.addStretch(1)
        return widget

    def _build_firmware_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        group = QGroupBox(tr("选择固件"))
        box = QVBoxLayout(group)

        row = QHBoxLayout()
        self.firmware_edit = QLineEdit()
        self.firmware_edit.setPlaceholderText(tr("选择卡刷 ZIP / 分区 IMG / 高通 MBN"))
        browse = QPushButton(tr("浏览…"))
        browse.clicked.connect(self._browse_firmware)
        row.addWidget(self.firmware_edit)
        row.addWidget(browse)
        box.addLayout(row)

        hash_row = QHBoxLayout()
        hash_row.addWidget(QLabel(tr("官方 SHA256（可选）：")))
        self.hash_edit = QLineEdit()
        self.hash_edit.setPlaceholderText(tr("留空则读取固件同目录的 .sha256 / .md5 文件"))
        hash_row.addWidget(self.hash_edit)
        box.addLayout(hash_row)

        validate = QPushButton(tr("校验固件"))
        validate.clicked.connect(self._validate_firmware)
        box.addWidget(validate)
        layout.addWidget(group)

        self.firmware_result = QTextEdit()
        self.firmware_result.setReadOnly(True)
        self.firmware_result.setPlaceholderText(tr("校验结果、机型匹配信息与警告会显示在这里。"))
        layout.addWidget(self.firmware_result)
        return widget

    def _build_backup_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        row = QHBoxLayout()
        backup_critical = QPushButton(tr("备份关键分区"))
        backup_critical.clicked.connect(lambda: self._backup(False))
        backup_all = QPushButton(tr("备份全部分区"))
        backup_all.clicked.connect(lambda: self._backup(True))
        verify = QPushButton(tr("校验所选备份"))
        verify.clicked.connect(self._verify_backup)
        restore = QPushButton(tr("用所选备份回滚"))
        restore.clicked.connect(self._restore_backup)
        refresh = QPushButton(tr("刷新列表"))
        refresh.clicked.connect(self._refresh_backups)
        for button in (backup_critical, backup_all, verify, restore, refresh):
            row.addWidget(button)
        layout.addLayout(row)

        self.backup_list = QListWidget()
        layout.addWidget(self.backup_list)
        note = QLabel(
            tr("关键分区（EFS / 基带 / NV 等）一旦丢失通常无法软件修复。"
               "新手模式下未完成备份将禁止刷机。")
        )
        note.setWordWrap(True)
        layout.addWidget(note)
        self._refresh_backups()
        return widget

    def _build_flash_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        row = QHBoxLayout()
        prepare = QPushButton(tr("生成刷机计划"))
        prepare.clicked.connect(self._prepare_plan)
        self.start_button = QPushButton(tr("开始刷机"))
        self.start_button.clicked.connect(self._start_flash)
        resume = QPushButton(tr("断点续刷"))
        resume.clicked.connect(self._resume_flash)
        self.rollback_button = QPushButton(tr("回滚备份"))
        self.rollback_button.clicked.connect(self._restore_backup)
        for button in (prepare, self.start_button, resume, self.rollback_button):
            row.addWidget(button)
        layout.addLayout(row)

        self.gate_label = QLabel("")
        self.gate_label.setWordWrap(True)
        layout.addWidget(self.gate_label)

        self.progress = QProgressBar()
        self.progress.setValue(0)
        layout.addWidget(self.progress)

        self.plan_table = QTableWidget(0, 4)
        self.plan_table.setHorizontalHeaderLabels([tr("分区"), tr("镜像"), tr("风险"), tr("状态")])
        self.plan_table.horizontalHeader().setStretchLastSection(True)
        layout.addWidget(self.plan_table)
        return widget

    def _build_tools_tab(self) -> QWidget:
        widget = QWidget()
        layout = QVBoxLayout(widget)
        row1 = QHBoxLayout()
        wipe = QPushButton(tr("清除缓存"))
        wipe.clicked.connect(self._wipe_cache)
        format_data = QPushButton(tr("格式化 Data"))
        format_data.clicked.connect(self._format_data)
        row1.addWidget(wipe)
        row1.addWidget(format_data)
        layout.addLayout(row1)

        row2 = QHBoxLayout()
        for key, label in (("platform_tools", tr("下载 Platform Tools")),
                           ("adb", tr("ADB 驱动说明")), ("qualcomm", tr("高通驱动说明"))):
            button = QPushButton(label)
            button.clicked.connect(lambda _=False, k=key: drivers.open_guide(k))
            row2.addWidget(button)
        layout.addLayout(row2)

        index = QLabel(
            tr("救砖教程索引：请阅读 docs/使用教程.md 与 docs/常见问题.md；"
               "不同机型的线刷流程差异较大，务必以机型社区教程为准。")
        )
        index.setWordWrap(True)
        layout.addWidget(index)
        layout.addStretch(1)
        return widget

    def _install_log_bridge(self) -> None:
        root_logger = logging.getLogger("android_flash_tool")
        if getattr(self, "_log_handler", None) is None:
            handler = QtLogHandler()
            handler.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s", "%H:%M:%S"))
            root_logger.addHandler(handler)
            self._log_handler = handler
        # 重建界面后重新连接到新的日志面板
        try:
            self._log_handler.message.disconnect()
        except (TypeError, RuntimeError):
            pass
        self._log_handler.message.connect(self.log_pane.append)

    # ---------- 确认桥接 ----------

    @pyqtSlot(str, str, str, result=bool)
    def _confirm_on_ui(self, title: str, message: str, confirm_text: str) -> bool:
        if confirm_text:
            text, ok = QInputDialog.getText(self, title, f"{message}\n\n请输入：{confirm_text}")
            return bool(ok and text.strip() == confirm_text)
        answer = QMessageBox.question(
            self, title, message, QMessageBox.Yes | QMessageBox.No, QMessageBox.No
        )
        return answer == QMessageBox.Yes

    def _confirm(self, title: str, message: str, confirm_text: str = "") -> bool:
        """供核心层调用的确认器；跨线程时安全切回界面线程。"""
        return bool(self._call_ui("_confirm_on_ui", title, message, confirm_text, return_arg=bool))

    @pyqtSlot(str, int, int)
    def _on_progress_ui(self, partition: str, index: int, total: int) -> None:
        self.progress.setMaximum(max(total, 1))
        self.progress.setValue(index)
        self.status.setText(f"正在刷写 {partition}（{index}/{total}）")
        if hasattr(self, "home"):
            self.home.set_task(tr("正在刷机"), partition,
                               int(index * 100 / max(total, 1)))
        for row in range(self.plan_table.rowCount()):
            if self.plan_table.item(row, 0) and self.plan_table.item(row, 0).text() == partition:
                self.plan_table.setItem(row, 3, QTableWidgetItem(tr("进行中")))

    @pyqtSlot(str)
    def _on_pause_ui(self, message: str) -> None:
        QMessageBox.warning(self, tr("刷机已暂停"), message)

    def _call_ui(self, method: str, *args, return_arg=None):
        """从工作线程安全调用界面槽函数。"""
        if QtCore.QThread.currentThread() == self.thread():
            return getattr(self, method)(*args)
        arguments = [Q_ARG(type(value), value) for value in args]
        if return_arg is not None:
            holder = return_arg()
            QtCore.QMetaObject.invokeMethod(
                self, method, Qt.BlockingQueuedConnection, Q_RETURN_ARG(return_arg, holder), *arguments
            )
            return holder
        QtCore.QMetaObject.invokeMethod(self, method, Qt.BlockingQueuedConnection, *arguments)
        return None

    # ---------- 异步任务 ----------

    def _run(self, function, *args, on_success=None, on_error=None,
             task_title: str | None = None) -> None:
        """后台执行任务；传入 task_title 时任务胶囊会实时显示阶段与结果。"""
        if task_title and hasattr(self, "home"):
            self.home.set_task(task_title, tr("准备中"), 0)
        worker = TaskWorker(function, *args)

        def on_ok(value) -> None:
            if on_success:
                on_success(value)
            if task_title and hasattr(self, "home"):
                self.home.clear_task()

        def on_fail(message: str) -> None:
            if task_title and hasattr(self, "home"):
                self.home.clear_task(tr("任务失败"))
            self._on_error(message, on_error)

        worker.result.connect(on_ok)
        worker.error.connect(on_fail)
        worker.finished.connect(lambda: self._workers.remove(worker) if worker in self._workers else None)
        self._workers.append(worker)
        worker.start()

    def _on_error(self, message: str, callback=None) -> None:
        log.error(message)
        self.log_pane.append(message)
        if callback:
            callback(message)
        else:
            QMessageBox.warning(self, tr("操作失败"), message)

    def _on_mode_changed(self) -> None:
        self.config.set("mode", self.mode_combo.currentData())
        self.config.save()
        log.info(tr("工作模式切换为 %s"), self.mode_combo.currentData())
        self._update_gates()

    def _on_language_changed(self) -> None:
        """切换界面语言：持久化偏好并重建所有文本控件。"""
        language = self.lang_combo.currentData()
        if not language or language == get_language():
            return
        set_language(language)
        self.config.set("language", language)
        self.config.save()
        self.setWindowTitle(tr("Android Flash Tool - 无损刷机工具"))

        # 保存需要恢复的状态
        previous_tab = self.tabs.currentIndex()
        firmware_text = self.firmware_result.toPlainText()
        backup_selection = self.backup_list.currentRow()

        old_central = self.centralWidget()
        self.menuBar().clear()
        self._build_ui()
        self._install_log_bridge()

        # 恢复状态
        self.device_card.set_device(self.device)
        if firmware_text:
            self.firmware_result.setPlainText(firmware_text)
        self._refresh_backups()
        if 0 <= backup_selection < self.backup_list.count():
            self.backup_list.setCurrentRow(backup_selection)
        self._render_plan_table()
        self.tabs.setCurrentIndex(min(previous_tab, self.tabs.count() - 1))
        self._update_gates()
        if old_central is not None:
            old_central.deleteLater()

    # ---------- 设备 ----------

    def _refresh_device(self) -> None:
        self.status.setText(tr("正在检测设备…"))
        self._run(self.detector.detect, on_success=self._on_device_detected,
                  task_title=tr("检测设备"))

    def _on_device_detected(self, device: DeviceInfo) -> None:
        self.device = device
        self.device_card.set_device(device)
        self.backup_done = False
        self.status.setText(
            tr("设备已连接") if device.connected else tr("未检测到设备，请检查连接与驱动")
        )
        self._update_gates()
        if hasattr(self, "one_tap"):
            self.one_tap.refresh_compatibility()

    def _check_drivers(self) -> None:
        self._run(drivers.driver_report, on_success=self._on_driver_report,
                  task_title=tr("环境检测"))

    def _on_driver_report(self, report: dict) -> None:
        lines = []
        for key in ("adb", "fastboot", "edl"):
            lines.append(f"{key.upper()}: {report[key].get('message', '')}")
        lines.extend(report.get("advisories", []))
        text = "\n".join(lines)
        for line in lines:
            self.log_pane.append(line)
        QMessageBox.information(self, tr("环境检测"), text)

    def _reboot(self, target: str) -> None:
        if not self.guard.confirm(tr("重启设备"), f"确定要把设备重启到「{target}」模式吗？"):
            return
        if self.device.mode == "fastboot":
            function = self.engine.fastboot.reboot
            args = (target, self.device.serial)
        else:
            # adb reboot bootloader 对应 fastboot；edl 仅部分机型支持
            adb_target = {"normal": "normal", "recovery": "recovery",
                          "fastboot": "bootloader", "edl": "edl"}[target]
            function = self.detector.adb.reboot
            args = (adb_target, self.device.serial)
        self._run(function, *args, on_success=lambda _: self.status.setText(f"已发送重启指令：{target}"))

    # ---------- 固件 ----------

    def _browse_firmware(self) -> None:
        path, _ = QFileDialog.getOpenFileName(
            self, tr("选择固件"), "", tr("固件文件 (*.zip *.img *.mbn)")
        )
        if path:
            self.firmware_edit.setText(path)
            self.validation = None
            self.firmware_result.clear()
            self._update_gates()

    def _validate_firmware(self) -> None:
        path = self.firmware_edit.text().strip()
        if not path:
            QMessageBox.warning(self, tr("固件校验"), tr("请先选择固件文件"))
            return
        if not self.device.connected:
            QMessageBox.warning(self, tr("固件校验"), tr("请先检测设备，以便校验机型匹配"))
            return
        expected = self.hash_edit.text().strip()
        cache = paths.user_data_dir() / "firmware_cache" / datetime.now().strftime("%Y%m%d_%H%M%S")
        self.status.setText(tr("正在校验固件…"))
        self._run(
            self.validator.validate, Path(path), self.device, expected, cache,
            task_title=tr("校验固件"), on_success=self._on_validation_done,
        )

    def _on_validation_done(self, result) -> None:
        self.validation = result
        lines = []
        if result.info:
            lines += [
                f"文件：{result.info.path.name}",
                f"格式：{result.info.kind} | 大小：{result.info.size} 字节",
                f"声明机型：{', '.join(result.info.codenames) or tr('未知')}",
                f"校验来源：{result.info.hash_source}",
            ]
        lines += [f"[错误] {item}" for item in result.errors]
        lines += [f"[警告] {item}" for item in result.warnings]
        lines.append(tr("结论：") + (tr("通过") if result.ok else tr("未通过，禁止刷机")))
        text = "\n".join(lines)
        self.firmware_result.setPlainText(text)
        for line in lines:
            self.log_pane.append(line)
        self.status.setText(tr("固件校验完成"))
        self._update_gates()

    # ---------- 备份 ----------

    def _backup(self, all_partitions: bool) -> None:
        targets = self.device.partitions if all_partitions else self.device.critical_partitions
        if not targets:
            QMessageBox.warning(self, tr("备份"), tr("当前设备没有可备份的分区，或尚未检测到设备"))
            return
        self._run(
            self.backups.create_backup, self.device, targets,
            task_title=tr("备份分区"), on_success=self._on_backup_done,
        )

    def _on_backup_done(self, result) -> None:
        if result.ok:
            self.backup_done = True
            self._refresh_backups()
            QMessageBox.information(
                self, tr("备份完成"), f"备份目录：{result.directory}\n已备份 {len(result.entries)} 个分区"
            )
        else:
            QMessageBox.warning(self, tr("备份失败"), "\n".join(result.errors))
        self._update_gates()

    def _refresh_backups(self) -> None:
        self.backup_list.clear()
        for directory in self.backups.list_backups():
            self.backup_list.addItem(str(directory))

    def _selected_backup(self) -> Path | None:
        item = self.backup_list.currentItem()
        return Path(item.text()) if item else None

    def _verify_backup(self) -> None:
        directory = self._selected_backup()
        if not directory:
            QMessageBox.warning(self, tr("校验备份"), tr("请先选择一个备份目录"))
            return
        self._run(self.backups.verify_backup, directory, on_success=self._on_verify_done)

    def _on_verify_done(self, result) -> None:
        ok, errors = result
        if ok:
            QMessageBox.information(self, tr("备份校验"), tr("备份完整，可用于还原。"))
        else:
            QMessageBox.warning(self, tr("备份校验"), "\n".join(errors))

    def _restore_backup(self) -> None:
        directory = self._selected_backup()
        if not directory:
            QMessageBox.warning(self, tr("回滚"), tr("请先选择一个备份目录"))
            return
        if not self.guard.confirm_dangerous(tr("回滚备份到设备"), f"备份目录：{directory}"):
            return
        self._run(self.engine.rollback, self.device, directory,
                  on_success=lambda ok: QMessageBox.information(
                      self, tr("回滚"), tr("回滚完成") if ok else tr("回滚失败，请查看日志")
                  ))

    # ---------- 刷机 ----------

    def _update_gates(self) -> None:
        decision = self.guard.preflight(self.device, self.validation, self.backup_done)
        self.start_button.setEnabled(decision.allowed and self.plan is not None)
        if decision.allowed:
            self.gate_label.setText(tr("安全检查通过，可以开始刷机。请再次确认电量与固件来源。"))
            self.gate_label.setStyleSheet("color:#17632b;")
        else:
            self.gate_label.setText(tr("刷机已禁用：") + "；".join(decision.reasons))
            self.gate_label.setStyleSheet("color:#b00020;font-weight:bold;")
        if decision.warnings:
            self.status.setText(tr("提醒：") + "；".join(decision.warnings))

    def _prepare_plan(self) -> None:
        if not self.validation or not self.validation.ok or not self.validation.info:
            QMessageBox.warning(self, tr("刷机计划"), tr("请先完成固件校验"))
            return
        self._run(
            self.engine.build_plan, self.validation.info, self.device, None,
            task_title=tr("生成刷机计划"), on_success=self._on_plan_ready,
        )

    def _render_plan_table(self) -> None:
        """从 plan 对象渲染任务表；语言切换后重新调用以刷新状态列文本。"""
        self.plan_table.setRowCount(0)
        if not self.plan:
            return
        self.plan_table.setRowCount(len(self.plan.tasks))
        status_text = {
            "done": tr("已完成"), "failed": tr("失败"),
            "running": tr("进行中"), "pending": tr("待执行"),
        }
        for row, task in enumerate(self.plan.tasks):
            self.plan_table.setItem(row, 0, QTableWidgetItem(task.partition))
            self.plan_table.setItem(row, 1, QTableWidgetItem(Path(task.image).name))
            risk = QTableWidgetItem(tr("高风险") if task.risk == "high" else tr("常规"))
            if task.risk == "high":
                risk.setStyleSheet("color:#b00020;font-weight:bold;")
            self.plan_table.setItem(row, 2, risk)
            self.plan_table.setItem(row, 3,
                                    QTableWidgetItem(status_text.get(task.status, task.status)))

    def _on_plan_ready(self, plan: FlashPlan) -> None:
        self.plan = plan
        self._render_plan_table()
        self._update_gates()

    def _start_flash(self) -> None:
        if not self.plan:
            QMessageBox.warning(self, tr("刷机"), tr("请先生成刷机计划"))
            return
        if not self.guard.confirm(tr("开始刷机"), f"即将按顺序刷写 {len(self.plan.tasks)} 个分区，确认继续？"):
            return
        def on_progress(task, index: int, total: int) -> None:
            self._call_ui("_on_progress_ui", task.partition, int(index), int(total))

        def on_pause(message: str) -> None:
            self._call_ui("_on_pause_ui", str(message))

        self._run(
            self.engine.execute, self.plan, self.device,
            on_progress, on_pause,
            task_title=tr("正在刷机"), on_success=self._on_flash_done,
        )

    def _on_flash_done(self, ok: bool) -> None:
        if ok:
            self.status.setText(tr("刷机完成，建议重启设备并验证系统状态"))
            QMessageBox.information(self, tr("刷机完成"), tr("所有分区刷写成功，请手动重启设备。"))
        else:
            self.status.setText(tr("刷机失败，已保留检查点"))
        self._update_gates()

    def _resume_flash(self) -> None:
        def on_progress(task, index: int, total: int) -> None:
            self._call_ui("_on_progress_ui", task.partition, int(index), int(total))

        def on_pause(message: str) -> None:
            self._call_ui("_on_pause_ui", str(message))

        self._run(self.engine.resume, self.device, on_progress, on_pause,
                  task_title=tr("断点续刷"), on_success=self._on_flash_done)

    # ---------- 主屏快捷入口 ----------

    def _on_tab_changed(self, index: int) -> None:
        """主屏页隐藏全局设备卡片，给 Android 图标宫格留出完整空间。"""
        if hasattr(self, "device_card"):
            self.device_card.setVisible(index != 0)

    def _on_quick_action(self, action: str) -> None:
        """主屏图标与快捷控制只转发到既有功能，不改变安全门控。"""
        if action == "refresh":
            self._refresh_device()
        elif action == "drivers":
            self._check_drivers()
        elif action == "log":
            self.tabs.setCurrentIndex(TAB_LOG)
        elif action == "wizard":
            self._open_wizard()

    # ---------- 工具 ----------

    def _open_wizard(self) -> None:
        from .wizard import BeginnerWizard

        wizard = BeginnerWizard(self, self)
        wizard.finished.connect(self._on_wizard_finished)
        wizard.open()

    def _on_wizard_finished(self, result: int) -> None:
        if result != QDialog.Accepted:
            return
        self.tabs.setCurrentIndex(TAB_FLASH)
        self.device_card.set_device(self.device)
        self._update_gates()
        self._prepare_plan()

    def _wipe_cache(self) -> None:
        if not self.guard.confirm_dangerous(tr("清除缓存"), tr("将清除设备缓存分区，可能导致首次开机变慢。")):
            return
        if self.device.mode == "fastboot":
            self._run(self.engine.fastboot.erase, "cache", self.device.serial,
                      on_success=lambda _: self.status.setText(tr("缓存已清除")))
        else:
            self._run(self.detector.adb.shell, ["wipe", "cache"], self.device.serial,
                      on_success=lambda _: self.status.setText(tr("已发送清除缓存指令")))

    def _format_data(self) -> None:
        if not self.guard.confirm_dangerous(
            tr("格式化 Data"), tr("设备内部存储与所有应用数据将被永久删除，且无法恢复。")
        ):
            return
        if self.device.mode != "fastboot":
            QMessageBox.warning(self, tr("格式化 Data"), tr("请先将设备重启到 Fastboot 模式后重试"))
            return
        self._run(self.engine.fastboot.format, "userdata", self.device.serial,
                  on_success=lambda _: self.status.setText(tr("Data 分区已格式化")))
