"""Android Flash Tool 程序入口。

运行方式：
    python -m src.main
或
    python src/main.py
"""

from __future__ import annotations

import sys
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
    from src.ui.main_window import MainWindow  # type: ignore[no-redef]
    from src.utils import paths  # type: ignore[no-redef]
    from src.utils import i18n  # type: ignore[no-redef]
else:
    from .ui.main_window import MainWindow
    from .utils import paths
    from .utils import i18n


def main() -> int:
    """初始化环境并启动 Qt 事件循环。"""
    paths.ensure_dirs()

    from PyQt5.QtCore import Qt
    from PyQt5.QtWidgets import QApplication

    QApplication.setAttribute(Qt.AA_EnableHighDpiScaling, True)
    QApplication.setAttribute(Qt.AA_UseHighDpiPixmaps, True)

    app = QApplication(sys.argv)
    app.setApplicationName(i18n.tr("Android Flash Tool - 无损刷机工具"))
    app.setOrganizationName("OpenSource")

    window = MainWindow()
    window.show()
    return app.exec_()


if __name__ == "__main__":
    sys.exit(main())
