"""自适应背景容器。

Qt 样式表不支持 background-size，壁纸若用 QSS 的 background-image 只能按原始
像素绘制，窗口缩放时不会跟随。这里用 QWidget 子类自行绘制：按当前控件尺寸
等比放大/缩小壁纸并居中裁剪铺满（类似 CSS background-size: cover），同时缓存
缩放结果，避免每次重绘都重新采样。
"""

from __future__ import annotations

from pathlib import Path

from PyQt5.QtCore import QEvent, QRectF, QSize, Qt
from PyQt5.QtGui import QColor, QPainter, QPixmap
from PyQt5.QtWidgets import QWidget


class BackdropWidget(QWidget):
    """随窗口尺寸自动调整壁纸大小的中央容器。"""

    def __init__(
        self,
        wallpaper: Path | str | None = None,
        parent: QWidget | None = None,
        fallback: str = "#14182b",
    ) -> None:
        super().__init__(parent)
        self._source = QPixmap()
        self._scaled = QPixmap()
        self._fallback = QColor(fallback)
        if wallpaper is not None:
            self.set_wallpaper(wallpaper)

    def set_wallpaper(self, path: Path | str | None) -> None:
        """更换壁纸；传入 None 或无效文件时退回纯色背景。"""
        if path is None:
            self._source = QPixmap()
        else:
            loaded = QPixmap(str(path))
            self._source = loaded if not loaded.isNull() else QPixmap()
        self._scaled = QPixmap()
        self.update()

    def resizeEvent(self, event: QEvent) -> None:  # type: ignore[override]
        super().resizeEvent(event)
        self._rebuild_scaled()

    def changeEvent(self, event: QEvent) -> None:  # type: ignore[override]
        super().changeEvent(event)
        ratio_change = getattr(QEvent, "DevicePixelRatioChange", None)
        if ratio_change is not None and event.type() == ratio_change:
            self._rebuild_scaled()

    def _rebuild_scaled(self) -> None:
        """按当前控件大小重新生成缓存，等比铺满且不变形。"""
        if self._source.isNull() or self.width() <= 0 or self.height() <= 0:
            self._scaled = QPixmap()
            return
        dpr = max(self.devicePixelRatioF(), 1.0)
        target = QSize(
            max(1, round(self.width() * dpr)),
            max(1, round(self.height() * dpr)),
        )
        scaled = self._source.scaled(
            target, Qt.KeepAspectRatioByExpanding, Qt.SmoothTransformation
        )
        scaled.setDevicePixelRatio(dpr)
        self._scaled = scaled

    def paintEvent(self, event: QEvent) -> None:  # type: ignore[override]
        painter = QPainter(self)
        painter.setRenderHint(QPainter.SmoothPixmapTransform, True)
        if self._scaled.isNull():
            painter.fillRect(self.rect(), self._fallback)
        else:
            # pixmap 以设备像素记录尺寸，源矩形需按 DPR 换算；目标矩形用逻辑坐标。
            dpr = self._scaled.devicePixelRatioF() or 1.0
            sw = self._scaled.width() / dpr
            sh = self._scaled.height() / dpr
            sx = max(0.0, (sw - self.width()) / 2.0) * dpr
            sy = max(0.0, (sh - self.height()) / 2.0) * dpr
            source = QRectF(sx, sy, self.width() * dpr, self.height() * dpr)
            painter.drawPixmap(QRectF(self.rect()), self._scaled, source)
        painter.end()
