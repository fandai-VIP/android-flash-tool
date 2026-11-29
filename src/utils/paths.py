"""路径解析工具。

统一处理「开发运行」与 PyInstaller 单文件运行两种场景下的路径，
避免刷机工具在不同目录中找不到 bin / 备份 / 日志。
"""

from __future__ import annotations

import os
import sys
from pathlib import Path

APP_NAME = "AndroidFlashTool"


def app_root() -> Path:
    """返回程序根目录。开发态为项目根目录，打包态为 exe 所在目录。"""
    if getattr(sys, "frozen", False):
        return Path(sys.executable).resolve().parent
    return Path(__file__).resolve().parents[2]


def src_root() -> Path:
    """返回源码目录。"""
    return Path(__file__).resolve().parents[1]


def bin_dir() -> Path:
    """返回内置 platform-tools 目录。"""
    return app_root() / "bin"


def executable(name: str) -> Path:
    """返回 adb / fastboot 可执行文件绝对路径（自动补 Windows 后缀）。"""
    suffix = ".exe" if os.name == "nt" else ""
    return bin_dir() / f"{name}{suffix}"


def user_data_dir() -> Path:
    """返回可写用户数据目录。"""
    if os.name == "nt":
        base = os.environ.get("APPDATA") or str(Path.home() / "AppData" / "Roaming")
        return Path(base) / APP_NAME
    return Path.home() / f".{APP_NAME.lower()}"


def logs_dir() -> Path:
    return user_data_dir() / "logs"


def backups_dir() -> Path:
    custom = os.environ.get("AFT_BACKUP_DIR")
    return Path(custom) if custom else user_data_dir() / "backups"


def checkpoints_dir() -> Path:
    return user_data_dir() / "checkpoints"


def config_path() -> Path:
    return user_data_dir() / "config.json"


def docs_dir() -> Path:
    return app_root() / "docs"


def resource_path(relative: str) -> Path:
    """获取随程序分发的资源路径。"""
    return app_root() / relative


def ensure_dirs() -> None:
    """确保所有运行时目录存在。"""
    for directory in (logs_dir(), backups_dir(), checkpoints_dir(), bin_dir()):
        directory.mkdir(parents=True, exist_ok=True)
