"""日志系统：滚动文件日志 + 控制台输出 + 一键导出诊断包。

所有敏感操作（确认、刷写、回滚）都会写入日志，便于社区复现问题。
日志不会主动上传，保护用户隐私。
"""

from __future__ import annotations

import logging
import zipfile
from datetime import datetime
from logging.handlers import RotatingFileHandler
from pathlib import Path
from typing import Iterable, Optional

from . import paths
from .i18n import tr

_LOGGER_NAME = "android_flash_tool"
_configured = False


def setup_logging(level: int = logging.INFO) -> logging.Logger:
    """初始化全局日志器，重复调用安全。"""
    global _configured
    logger = logging.getLogger(_LOGGER_NAME)
    if _configured:
        return logger

    logger.setLevel(level)
    logger.propagate = False
    paths.logs_dir().mkdir(parents=True, exist_ok=True)

    formatter = logging.Formatter(
        fmt="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    file_handler = RotatingFileHandler(
        paths.logs_dir() / "aft.log",
        maxBytes=5 * 1024 * 1024,
        backupCount=5,
        encoding="utf-8",
    )
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    console_handler = logging.StreamHandler()
    console_handler.setFormatter(formatter)
    console_handler.setLevel(logging.WARNING)
    logger.addHandler(console_handler)

    _configured = True
    logger.info(tr("日志系统已初始化，目录：%s"), paths.logs_dir())
    return logger


def get_logger(name: Optional[str] = None) -> logging.Logger:
    """获取子日志器。"""
    setup_logging()
    if not name:
        return logging.getLogger(_LOGGER_NAME)
    return logging.getLogger(f"{_LOGGER_NAME}.{name}")


def export_diagnostics(output_path: Path, extra_files: Optional[Iterable[Path]] = None) -> Path:
    """把日志、配置及附加文件打包成 zip，供用户手动提交 Issue。"""
    setup_logging()
    output_path = Path(output_path)
    output_path.parent.mkdir(parents=True, exist_ok=True)

    files = [p for p in paths.logs_dir().glob("*.log") if p.is_file()]
    config = paths.config_path()
    if config.is_file():
        files.append(config)
    if extra_files:
        files.extend(Path(p) for p in extra_files if Path(p).is_file())

    with zipfile.ZipFile(output_path, "w", zipfile.ZIP_DEFLATED) as archive:
        for file_path in files:
            archive.write(file_path, arcname=f"diagnostics/{file_path.name}")
        archive.writestr(
            "diagnostics/README.txt",
            tr("Android Flash Tool 诊断包。提交 Issue 前请自行检查并删除隐私信息。\n")
            + f"生成时间：{datetime.now().isoformat(timespec='seconds')}\n",
        )
    get_logger("diagnostics").info(tr("诊断包已导出：%s"), output_path)
    return output_path
