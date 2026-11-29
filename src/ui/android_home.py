"""Android Material You 主屏组件。

完全弃用 iOS 视觉元素：没有灵动岛、没有 iPhone 壁纸、没有 emoji 图标。
使用 Android 状态栏、任务胶囊、Material You 配色和自绘自适应图标。
只负责界面表现，所有点击通过信号交给主窗口，不触碰刷机逻辑。
"""

from __future__ import annotations

from datetime import datetime
from pathlib import Path
from typing import Callable, Iterable, Mapping

from PyQt5.QtCore import QPoint, QSize, Qt, QTimer, pyqtSignal
from PyQt5.QtGui import QColor, QIcon, QPainter, QPen, QPixmap
from PyQt5.QtWidgets import (
    QApplication, QFrame, QGridLayout, QHBoxLayout, QLabel, QPushButton,
    QSizePolicy, QToolButton, QVBoxLayout, QWidget,
)

from ..utils.i18n import tr

ROOT = Path(__file__).resolve().parents[2]
WALLPAPER = ROOT / "assets" / "wallpaper.png"

ACCENT = "#a8c7fa"
ACCENT_DARK = "#1b1b1f"


def apply_android_style(app: QApplication | None) -> None:
    """给整个应用套上 Android Material You 深色主题。"""
    if app is None:
        return
    # 壁纸由 BackdropWidget 按窗口尺寸自绘，样式表只保留兜底底色。
    app.setStyleSheet(f"""
        * {{
            font-family: "Microsoft YaHei", "Segoe UI", Arial, sans-serif;
            font-size: 13px;
        }}
        QWidget#mdCentral {{
            background-color: #14182b;
            color: #f2ecff;
        }}
        /* Android 状态栏 */
        QFrame#mdStatusBar {{
            background: rgba(13, 18, 34, 0.55);
            border-radius: 18px;
        }}
        QLabel#mdStatusTime {{
            color: #ffffff;
            font-size: 15px;
            font-weight: 600;
        }}
        QLabel#mdStatusRight {{
            color: #dce7ff;
            font-size: 12px;
        }}
        QFrame#mdTaskChip {{
            background: rgba(12, 18, 34, 0.88);
            border: 1px solid rgba(168, 199, 250, 0.42);
            border-radius: 16px;
        }}
        QLabel#mdTaskDot, QLabel#mdTaskDotActive {{
            min-width: 9px; max-width: 9px; min-height: 9px; max-height: 9px;
            border-radius: 5px;
        }}
        QLabel#mdTaskDot {{ background: #7a8496; }}
        QLabel#mdTaskDotActive {{ background: #a8c7fa; }}
        QLabel#mdTaskTitle {{
            color: #ffffff;
            font-size: 12px;
            font-weight: 600;
        }}
        QLabel#mdTaskPercent {{
            color: #a8c7fa;
            font-size: 11px;
            font-weight: bold;
            min-width: 34px;
            qproperty-alignment: AlignRight;
        }}
        QLabel#mdLabel {{ color: #ffffff; background: transparent; }}
        QLabel#mdBanner {{
            background: rgba(255, 183, 77, 0.20);
            color: #ffe0a3;
            border: 1px solid rgba(255, 183, 77, 0.38);
            border-radius: 12px;
            padding: 8px 10px;
            font-weight: bold;
        }}
        /* Material You 顶部控件 */
        QComboBox#mdCombo, QPushButton#mdButton {{
            background: rgba(168, 199, 250, 0.16);
            border: 1px solid rgba(168, 199, 250, 0.38);
            border-radius: 18px;
            color: #ffffff;
            padding: 5px 14px;
            min-height: 18px;
            selection-background-color: rgba(168, 199, 250, 0.36);
        }}
        QComboBox#mdCombo:hover, QPushButton#mdButton:hover {{
            background: rgba(168, 199, 250, 0.28);
        }}
        QPushButton#mdButton:pressed {{ background: rgba(168, 199, 250, 0.40); }}
        QComboBox#mdCombo QListView {{
            background: rgba(30, 34, 46, 0.97);
            color: #ffffff;
            border: 1px solid rgba(168, 199, 250, 0.32);
            border-radius: 10px;
            padding: 4px;
        }}
        QComboBox#mdCombo::item {{ padding: 6px 10px; }}
        /* 主屏小组件 */
        QFrame#mdWidget {{
            background: rgba(36, 42, 60, 0.58);
            border: 1px solid rgba(168, 199, 250, 0.22);
            border-radius: 24px;
        }}
        QLabel#mdClock {{
            color: #ffffff;
            font-size: 32px;
            font-weight: bold;
        }}
        QLabel#mdWidgetCaption {{
            color: #c8d6f5;
            font-size: 12px;
        }}
        QLabel#mdWidgetStatus {{
            color: #ffffff;
            font-size: 14px;
            font-weight: 600;
        }}
        QPushButton {{
            background: #f2f2f7;
            color: #1c1c1e;
            border: 1px solid rgba(0, 0, 0, 0.06);
            border-radius: 12px;
            padding: 7px 12px;
        }}
        QPushButton:hover {{ background: #ffffff; }}
        QPushButton:pressed {{ background: #d9d9de; }}
        /* Android 自适应图标 */
        QToolButton#mdIcon {{
            background: transparent;
            border: none;
            color: #ffffff;
            font-size: 12px;
            padding-top: 2px;
        }}
        QToolButton#mdIcon:hover {{ background: rgba(255, 255, 255, 0.10); border-radius: 14px; }}
        QToolButton#mdTile {{
            background: rgba(168, 199, 250, 0.16);
            border: 1px solid rgba(168, 199, 250, 0.30);
            border-radius: 20px;
            color: #ffffff;
            font-size: 12px;
        }}
        QToolButton#mdTile:hover {{ background: rgba(168, 199, 250, 0.30); }}
        QComboBox, QLineEdit {{
            background: #ffffff;
            color: #1c1c1e;
            border: 1px solid #c9d2e3;
            border-radius: 10px;
            padding: 5px 8px;
            min-height: 18px;
        }}
        QGroupBox {{
            color: #ffffff;
            border: 1px solid rgba(168, 199, 250, 0.26);
            border-radius: 16px;
            background: rgba(30, 36, 52, 0.55);
            margin-top: 12px;
        }}
        QGroupBox::title {{
            subcontrol-origin: margin;
            left: 12px;
            padding: 0 5px;
            color: #ffffff;
            font-weight: bold;
        }}
        QTabWidget::pane {{
            border: 1px solid rgba(168, 199, 250, 0.22);
            border-radius: 20px;
            background: rgba(26, 32, 48, 0.58);
            margin-top: 4px;
        }}
        QTabBar::tab {{
            background: rgba(255, 255, 255, 0.10);
            color: #e6e1e5;
            border-radius: 14px;
            padding: 7px 13px;
            margin: 2px;
        }}
        QTabBar::tab:selected {{
            background: {ACCENT};
            color: {ACCENT_DARK};
            font-weight: bold;
        }}
        QTextEdit, QPlainTextEdit, QListWidget, QTableWidget {{
            background: #ffffff;
            color: #1c1c1e;
            border: 1px solid #c9d2e3;
            border-radius: 10px;
        }}
        QTableWidget::item {{ padding: 4px; }}
        QHeaderView::section {{
            background: #e3e8f2;
            color: #1c1c1e;
            border: none;
            padding: 5px;
        }}
        QProgressBar {{
            background: rgba(255, 255, 255, 0.16);
            border-radius: 10px;
            text-align: center;
            color: #ffffff;
        }}
        QProgressBar::chunk {{ background: {ACCENT}; border-radius: 10px; }}
        QMenuBar {{ background: #171b2b; color: #ffffff; }}
        QMenuBar::item:selected {{ background: rgba(168, 199, 250, 0.28); }}
        QToolButton#mdIcon {{
            text-align: center;
        }}
        QMenu {{ background: #f2f2f7; color: #1c1c1e; border-radius: 10px; }}
    """)


class TaskPill(QFrame):
    """Android 任务胶囊：空闲显示状态，任务运行时实时显示阶段与进度。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("mdTaskChip")
        self.setFixedSize(326, 34)

        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 0, 12, 0)
        layout.setSpacing(8)

        self.dot = QLabel()
        self.dot.setObjectName("mdTaskDot")
        layout.addWidget(self.dot)

        self.title = QLabel(tr("等待任务"))
        self.title.setObjectName("mdTaskTitle")
        self.title.setAlignment(Qt.AlignCenter)
        layout.addWidget(self.title, 1)

        self.percent = QLabel("")
        self.percent.setObjectName("mdTaskPercent")
        layout.addWidget(self.percent)

        self._idle_text = tr("等待任务")
        self._pulse_on = False
        self._timer = QTimer(self)
        self._timer.timeout.connect(self._pulse)

    def set_idle_text(self, text: str) -> None:
        self._idle_text = text or tr("等待任务")
        if not self._timer.isActive():
            self.title.setText(self._idle_text)

    def set_task(self, title: str, phase: str = "", percent: int | None = None) -> None:
        parts = [part for part in (title, phase) if part]
        self.title.setText(" · ".join(parts) if parts else self._idle_text)
        self.percent.setText(f"{max(0, min(100, int(percent)))}%" if percent is not None else "")
        self.dot.setObjectName("mdTaskDotActive")
        self.dot.style().unpolish(self.dot)
        self.dot.style().polish(self.dot)
        if not self._timer.isActive():
            self._timer.start(650)

    def clear_task(self, text: str | None = None) -> None:
        self._timer.stop()
        self.title.setText(text or self._idle_text)
        self.percent.setText("")
        self.dot.setObjectName("mdTaskDot")
        self.dot.setStyleSheet("")
        self.dot.style().unpolish(self.dot)
        self.dot.style().polish(self.dot)

    def _pulse(self) -> None:
        self._pulse_on = not self._pulse_on
        self.dot.setStyleSheet(
            "background: #a8c7fa;" if self._pulse_on else "background: #5b78a8;"
        )


class AndroidStatusBar(QWidget):
    """Android 状态栏：时间 + 居中任务胶囊 + 网络电量。"""

    def __init__(self, parent: QWidget | None = None) -> None:
        super().__init__(parent)
        self.setObjectName("mdStatusBar")
        layout = QHBoxLayout(self)
        layout.setContentsMargins(12, 2, 12, 2)

        self.time_label = QLabel()
        self.time_label.setObjectName("mdStatusTime")
        layout.addWidget(self.time_label)

        layout.addStretch(1)
        self.task_pill = TaskPill(self)
        layout.addWidget(self.task_pill)
        layout.addStretch(1)

        right = QLabel("5G  ▂▄▆  WiFi  87%")
        right.setObjectName("mdStatusRight")
        layout.addWidget(right)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(1000)
        self._tick()

    def _tick(self) -> None:
        self.time_label.setText(datetime.now().strftime("%H:%M"))


def _icon(kind: str, color: str) -> QIcon:
    """自绘 Android 自适应图标，不依赖任何 emoji 或第三方图标字体。"""
    size = 96
    pixmap = QPixmap(size, size)
    pixmap.fill(Qt.transparent)
    painter = QPainter(pixmap)
    painter.setRenderHint(QPainter.Antialiasing)

    base = QColor(color)
    painter.setBrush(base)
    painter.setPen(Qt.NoPen)
    painter.drawRoundedRect(4, 4, size - 8, size - 8, 22, 22)

    painter.setPen(QPen(QColor("#ffffff"), 5, Qt.SolidLine, Qt.RoundCap, Qt.RoundJoin))
    painter.setBrush(Qt.NoBrush)
    center = size / 2

    if kind == "device":
        painter.drawRoundedRect(32, 17, 32, 62, 6, 6)
        painter.drawLine(44, 23, 52, 23)
        painter.drawEllipse(45, 71, 6, 6)
    elif kind == "firmware":
        painter.drawRect(26, 26, 44, 44)
        painter.drawLine(26, 40, 70, 40)
        painter.drawLine(35, 52, 61, 52)
        painter.drawLine(35, 61, 52, 61)
    elif kind == "backup":
        for dy in (0, 10, 20):
            painter.drawEllipse(28, 24 + dy, 40, 15)
        painter.drawLine(30, 32, 30, 54)
        painter.drawLine(66, 32, 66, 54)
    elif kind in ("flash", "one_tap"):
        painter.setBrush(QColor("#ffffff"))
        painter.setPen(Qt.NoPen)
        painter.drawPolygon([
            QPoint(54, 14),
            QPoint(30, 52),
            QPoint(46, 52),
            QPoint(40, 82),
            QPoint(68, 42),
            QPoint(52, 42),
        ])
    elif kind == "rescue":
        painter.drawEllipse(25, 25, 26, 26)
        painter.drawLine(44, 44, 72, 72)
        painter.drawLine(66, 66, 78, 54)
    elif kind == "log":
        for y in (28, 45, 62):
            painter.drawLine(27, y, 69, y)
        painter.drawEllipse(22, 25, 6, 6)
        painter.drawEllipse(22, 42, 6, 6)
        painter.drawEllipse(22, 59, 6, 6)
    elif kind == "wizard":
        painter.drawEllipse(23, 23, 50, 50)
        painter.setBrush(QColor("#ffffff"))
        painter.setPen(Qt.NoPen)
        painter.drawPolygon([
            QPoint(54, 31),
            QPoint(44, 48),
            QPoint(62, 65),
            QPoint(52, 49),
        ])
    elif kind == "detect":
        painter.drawEllipse(26, 22, 34, 34)
        painter.drawLine(52, 50, 71, 72)
    elif kind == "drivers":
        painter.drawEllipse(33, 33, 30, 30)
        for angle in range(0, 360, 45):
            import math
            rad = angle * math.pi / 180
            x1 = center + math.cos(rad) * 18
            y1 = center + math.sin(rad) * 18
            x2 = center + math.cos(rad) * 29
            y2 = center + math.sin(rad) * 29
            painter.drawLine(int(x1), int(y1), int(x2), int(y2))
    else:
        painter.drawEllipse(28, 28, 40, 40)

    painter.end()
    return QIcon(pixmap)


ICON_COLORS = {
    "device": "#3b82c4",
    "firmware": "#7b61c9",
    "backup": "#2f9c8e",
    "flash": "#d4762f",
    "one_tap": "#b4477d",
    "rescue": "#c25353",
    "log": "#5b7089",
    "wizard": "#3d7ea6",
    "detect": "#2f8fbf",
    "drivers": "#6d6ac2",
}


class HomeScreen(QWidget):
    """Android Material You 主屏幕。按钮只发射信号，不执行业务操作。"""

    navigate = pyqtSignal(int)
    quick = pyqtSignal(str)

    def __init__(
        self,
        entries: Iterable[Mapping[str, object]],
        status_provider: Callable[[], str] | None = None,
        parent: QWidget | None = None,
        status_bar: AndroidStatusBar | None = None,
    ) -> None:
        super().__init__(parent)
        self.setObjectName("mdHome")
        self._status_provider = status_provider

        root = QVBoxLayout(self)
        root.setContentsMargins(12, 8, 12, 10)
        root.setSpacing(8)

        if status_bar is None:
            self._status_bar = AndroidStatusBar(self)
            root.addWidget(self._status_bar)
        else:
            self._status_bar = status_bar

        widgets = QHBoxLayout()
        widgets.setSpacing(8)

        clock = QFrame()
        clock.setObjectName("mdWidget")
        clock.setFixedHeight(92)
        clock_layout = QVBoxLayout(clock)
        clock_layout.setContentsMargins(16, 10, 16, 8)
        self.clock_label = QLabel()
        self.clock_label.setObjectName("mdClock")
        self.clock_caption = QLabel(tr("时钟"))
        self.clock_caption.setObjectName("mdWidgetCaption")
        clock_layout.addWidget(self.clock_caption)
        clock_layout.addWidget(self.clock_label)
        widgets.addWidget(clock, 1)

        status_widget = QFrame()
        status_widget.setObjectName("mdWidget")
        status_widget.setFixedHeight(92)
        status_layout = QVBoxLayout(status_widget)
        status_layout.setContentsMargins(16, 10, 16, 8)
        self.status_caption = QLabel(tr("系统状态"))
        self.status_caption.setObjectName("mdWidgetCaption")
        self.status_label = QLabel(tr("就绪"))
        self.status_label.setObjectName("mdWidgetStatus")
        self.status_label.setWordWrap(True)
        status_layout.addWidget(self.status_caption)
        status_layout.addWidget(self.status_label)
        widgets.addWidget(status_widget, 2)
        root.addLayout(widgets)

        self._entries = list(entries)
        self._grid = QGridLayout()
        self._grid.setSpacing(10)
        root.addLayout(self._grid)
        self._rebuild_icons()
        root.addStretch(1)

        control = QHBoxLayout()
        control.setSpacing(10)
        self.quick_caption = QLabel(tr("快捷开关"))
        self.quick_caption.setObjectName("mdLabel")
        control.addWidget(self.quick_caption)
        self._quick_buttons: dict[str, tuple[QPushButton, str]] = {}
        for action, kind, label in (
            ("refresh", "detect", tr("检测")),
            ("drivers", "drivers", tr("驱动")),
            ("log", "log", tr("日志")),
        ):
            button = QToolButton()
            button.setText(label)
            button.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            button.setObjectName("mdTile")
            button.setIcon(_icon(kind, ICON_COLORS[kind]))
            button.setIconSize(QSize(30, 30))
            button.setFixedSize(74, 70)
            button.clicked.connect(lambda _=False, a=action: self.quick.emit(a))
            self._quick_buttons[action] = (button, kind)
            control.addWidget(button)
        control.addStretch(1)
        root.addLayout(control)

        self._timer = QTimer(self)
        self._timer.timeout.connect(self._tick)
        self._timer.start(1000)
        self._tick()

    # ---------- 任务显示接口 ----------

    @property
    def task_pill(self) -> TaskPill:
        return self._status_bar.task_pill

    @property
    def island(self) -> TaskPill:
        """兼容旧调用名；视觉与语义均为 Android 任务胶囊。"""
        return self.task_pill

    def set_task(self, title: str, phase: str = "", percent: int | None = None) -> None:
        self.task_pill.set_task(title, phase, percent)

    def clear_task(self, text: str | None = None) -> None:
        self.task_pill.clear_task(text)

    def set_entries(self, entries: Iterable[Mapping[str, object]]) -> None:
        self._entries = list(entries)
        self._rebuild_icons()

    def set_quick_labels(self, labels: Mapping[str, str]) -> None:
        for action, (button, _kind) in self._quick_buttons.items():
            button.setText(labels.get(action, ""))

    def retranslate(
        self,
        *,
        entries: Iterable[Mapping[str, object]],
        captions: Mapping[str, str] | None = None,
        quick_labels: Mapping[str, str] | None = None,
        status_provider: Callable[[], str] | None = None,
    ) -> None:
        if status_provider is not None:
            self._status_provider = status_provider
        values = captions or {}
        self.clock_caption.setText(values.get("clock", tr("时钟")))
        self.status_caption.setText(values.get("status", tr("系统状态")))
        self.quick_caption.setText(values.get("quick", tr("快捷开关")))
        self.task_pill.set_idle_text(values.get("task", tr("等待任务")))
        self.set_entries(entries)
        self.set_quick_labels(quick_labels or {})
        self._tick()

    def _rebuild_icons(self) -> None:
        while self._grid.count():
            item = self._grid.takeAt(0)
            widget = item.widget()
            if widget is not None:
                widget.setParent(None)
                widget.deleteLater()
        for i, entry in enumerate(self._entries):
            kind = str(entry.get("icon", entry.get("glyph", "device")))
            button = QToolButton()
            button.setText(str(entry["label"]))
            button.setToolButtonStyle(Qt.ToolButtonTextUnderIcon)
            button.setObjectName("mdIcon")
            button.setIcon(_icon(kind, ICON_COLORS.get(kind, "#3b82c4")))
            button.setIconSize(QSize(58, 58))
            button.setFixedSize(92, 96)
            button.setSizePolicy(QSizePolicy.Fixed, QSizePolicy.Fixed)
            action = entry.get("action")
            if action:
                button.clicked.connect(
                    lambda _=False, a=str(action): self.quick.emit(a)
                )
            else:
                button.clicked.connect(
                    lambda _=False, idx=int(entry["index"]): self.navigate.emit(idx)
                )
            self._grid.addWidget(button, i // 4, i % 4, Qt.AlignHCenter)

    def _tick(self) -> None:
        self.clock_label.setText(datetime.now().strftime("%H:%M:%S"))
        text = ""
        if self._status_provider is not None:
            try:
                text = self._status_provider() or ""
            except Exception:
                text = ""
        self.status_label.setText(text or tr("就绪"))
