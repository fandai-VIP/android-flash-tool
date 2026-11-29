"""用户配置持久化。

配置只包含界面偏好与安全阈值，不保存任何设备隐私数据。
"""

from __future__ import annotations

import json
import threading
from typing import Any, Dict

from . import paths

DEFAULT_CONFIG: Dict[str, Any] = {
    "mode": "beginner",              # beginner / advanced
    "min_battery": 20,               # 低于该电量强制禁止刷机
    "auto_backup_critical": True,    # 新手模式强制备份关键分区
    "verify_after_flash": True,      # 刷完后尝试回读校验
    "backup_dir": "",                # 为空则使用默认目录
    "language": "zh-CN",
    "first_run": True,
    "last_firmware": "",
    "theme": "light",
}


class Config:
    """线程安全的 JSON 配置对象。"""

    def __init__(self, path=None) -> None:
        self._path = path or paths.config_path()
        self._lock = threading.RLock()
        self._data = dict(DEFAULT_CONFIG)
        self.load()

    def load(self) -> None:
        with self._lock:
            if self._path.is_file():
                try:
                    loaded = json.loads(self._path.read_text(encoding="utf-8"))
                    if isinstance(loaded, dict):
                        self._data.update(loaded)
                except (OSError, json.JSONDecodeError):
                    # 配置损坏时回退默认值，不阻断启动
                    pass

    def save(self) -> None:
        with self._lock:
            self._path.parent.mkdir(parents=True, exist_ok=True)
            tmp = self._path.with_suffix(".json.tmp")
            tmp.write_text(json.dumps(self._data, ensure_ascii=False, indent=2), encoding="utf-8")
            tmp.replace(self._path)

    def get(self, key: str, default=None):
        with self._lock:
            return self._data.get(key, default)

    def set(self, key: str, value: Any) -> None:
        with self._lock:
            self._data[key] = value

    def as_dict(self) -> Dict[str, Any]:
        with self._lock:
            return dict(self._data)

    def reset(self) -> None:
        with self._lock:
            self._data = dict(DEFAULT_CONFIG)
            self.save()
