"""无损备份与还原。

关键分区一律先备份再刷机；备份完成后生成带哈希的 manifest，
还原前自动复验，防止「备份了但恢复不了」的假安全感。
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime
from pathlib import Path
from typing import Callable, Dict, List, Optional

from ..utils import checksum, paths
from ..utils.config import Config
from ..utils.logger import get_logger
from .adb import AdbWrapper
from .device import DeviceInfo, MODE_ADB, MODE_FASTBOOT, MODE_RECOVERY
from .fastboot import FastbootWrapper
from .safety import SafetyGuard
from ..utils.i18n import tr

log = get_logger("backup")

_PARTITION_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9_.-]{0,63}$")
ProgressCallback = Optional[Callable[[str, int, int], None]]


@dataclass
class BackupResult:
    """一次备份任务的产出。"""

    directory: Optional[Path] = None
    entries: Dict[str, Path] = field(default_factory=dict)
    manifest: Optional[Path] = None
    errors: List[str] = field(default_factory=list)

    @property
    def ok(self) -> bool:
        return bool(self.directory) and not self.errors


class BackupManager:
    """分区备份、校验与还原。"""

    def __init__(self, adb: Optional[AdbWrapper] = None,
                 fastboot: Optional[FastbootWrapper] = None,
                 config: Optional[Config] = None) -> None:
        self.adb = adb or AdbWrapper()
        self.fastboot = fastboot or FastbootWrapper()
        self.config = config or Config()

    def _root_dir(self) -> Path:
        custom = self.config.get("backup_dir", "")
        return Path(custom) if custom else paths.backups_dir()

    def create_backup(self, device: DeviceInfo, partitions: Optional[List[str]] = None,
                      progress_cb: ProgressCallback = None) -> BackupResult:
        """按「机型_时间戳」归档备份选定分区。"""
        result = BackupResult()
        if not device.connected:
            result.errors.append(tr("设备未连接"))
            return result
        if device.mode not in {MODE_ADB, MODE_RECOVERY}:
            result.errors.append(tr("分区备份需要在开机/Recovery 模式下进行；Fastboot/EDL 不支持回读"))
            return result
        if not self.adb.is_root(device.serial):
            result.errors.append(tr("备份分区需要 root 权限或自定义 Recovery，请先获取权限"))
            return result

        targets = partitions or device.critical_partitions
        if not targets:
            result.errors.append(tr("没有可备份的分区"))
            return result

        codename = re.sub(r"[^A-Za-z0-9_-]", "_", device.codename or "unknown")
        folder = self._root_dir() / f"{codename}_{datetime.now():%Y%m%d_%H%M%S}"
        folder.mkdir(parents=True, exist_ok=True)
        result.directory = folder

        manifest: Dict[str, object] = {
            "device": device.to_dict(),
            "created_at": datetime.now().isoformat(timespec="seconds"),
            "partitions": {},
        }
        for partition in targets:
            if not _PARTITION_RE.match(partition):
                result.errors.append(f"跳过非法分区名：{partition}")
                continue
            image_path = folder / f"{partition}.img"
            try:
                if progress_cb:
                    progress_cb(partition, 0, 1)
                result_stream = self.adb.exec_out_to_file(
                    ["dd", f"if=/dev/block/by-name/{partition}", "bs=1048576"],
                    image_path, device.serial,
                )
                if not result_stream.ok or image_path.stat().st_size == 0:
                    raise RuntimeError(result_stream.error or result_stream.first_line() or tr("回读结果为空"))
                digest = checksum.hash_file(image_path, "sha256")
                manifest["partitions"][partition] = {
                    "file": image_path.name,
                    "size": image_path.stat().st_size,
                    "sha256": digest,
                }
                result.entries[partition] = image_path
                log.info(tr("分区备份完成：%s (%s bytes)"), partition, image_path.stat().st_size)
                if progress_cb:
                    progress_cb(partition, 1, 1)
            except (OSError, RuntimeError) as exc:
                result.errors.append(f"分区 {partition} 备份失败：{exc}")
                log.error(tr("分区备份失败 %s: %s"), partition, exc)

        manifest_path = folder / "manifest.json"
        manifest_path.write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
        result.manifest = manifest_path

        if not result.entries:
            result.errors.append(tr("没有任何分区备份成功"))
        return result

    def verify_backup(self, directory: Path) -> tuple[bool, List[str]]:
        """复验备份完整性。"""
        directory = Path(directory)
        manifest_path = directory / "manifest.json"
        errors: List[str] = []
        if not manifest_path.is_file():
            return False, [tr("备份目录缺少 manifest.json")]
        try:
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
        except (OSError, json.JSONDecodeError) as exc:
            return False, [f"manifest 读取失败：{exc}"]

        for partition, entry in manifest.get("partitions", {}).items():
            image = directory / entry.get("file", "")
            if not image.is_file():
                errors.append(f"{partition}: 镜像缺失")
                continue
            if image.stat().st_size != entry.get("size"):
                errors.append(f"{partition}: 文件大小不符")
            if checksum.hash_file(image, "sha256") != entry.get("sha256"):
                errors.append(f"{partition}: SHA256 校验失败")
        return not errors, errors

    def list_backups(self) -> List[Path]:
        root = self._root_dir()
        if not root.is_dir():
            return []
        return sorted((p for p in root.iterdir() if p.is_dir()), reverse=True)

    def restore_partition(self, device: DeviceInfo, partition: str, image: Path,
                          guard: SafetyGuard) -> bool:
        """还原单个分区。每次还原都走刷写确认与 fastboot flash。"""
        if device.mode != MODE_FASTBOOT:
            log.error(tr("还原失败：设备不在 Fastboot 模式"))
            return False
        if not guard.confirm_flash(partition, str(image)):
            return False
        result = self.fastboot.flash(partition, image, device.serial, timeout=600)
        return result.ok
