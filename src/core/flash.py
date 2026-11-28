"""双模式刷机引擎：原子化刷写 + 断点续刷 + 失败回滚。

设计要点：
- 每个分区是一个原子任务，成功才写检查点；失败立即暂停而不是继续硬刷。
- 检查点保存完整任务表与镜像路径，重连设备后可原样续刷。
- 所有刷写都经过 SafetyGuard 逐项确认，引擎本身不具备静默刷写能力。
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
from .backup import BackupManager
from .device import DeviceInfo
from .fastboot import FastbootWrapper
from .firmware import FirmwareInfo
from .safety import SafetyGuard
from ..utils.i18n import tr

log = get_logger("flash")

SAFE_PARTITIONS = {
    "boot", "init_boot", "recovery", "vendor_boot", "vbmeta", "vbmeta_system",
    "vbmeta_vendor", "dtbo", "system", "system_ext", "product", "vendor", "odm",
}
DANGEROUS_PARTITIONS = {
    "efs", "modem", "persist", "nvdata", "frp", "nvram", "fsg", "mfg",
    "partition", "gpt", "misc", "metadata",
}
_PARTITION_RE = re.compile(r"^[a-zA-Z][a-zA-Z0-9_.-]{0,63}$")
STATUS_DONE = "done"
STATUS_FAILED = "failed"
STATUS_PENDING = "pending"


class FlashError(RuntimeError):
    """刷机流程异常。"""


@dataclass
class FlashTask:
    """单个原子刷写任务。"""

    partition: str
    image: str
    action: str = "flash"
    risk: str = "normal"
    status: str = STATUS_PENDING
    sha256: str = ""

    def to_dict(self) -> Dict[str, str]:
        return {
            "partition": self.partition,
            "image": self.image,
            "action": self.action,
            "risk": self.risk,
            "status": self.status,
            "sha256": self.sha256,
        }

    @classmethod
    def from_dict(cls, data: Dict[str, str]) -> "FlashTask":
        return cls(**{key: data.get(key, "") for key in
                      ("partition", "image", "action", "risk", "status", "sha256")})


@dataclass
class FlashPlan:
    """一次刷机任务表。"""

    plan_id: str
    source: str
    tasks: List[FlashTask] = field(default_factory=list)
    created_at: str = field(default_factory=lambda: datetime.now().isoformat(timespec="seconds"))
    status: str = STATUS_PENDING

    def to_dict(self) -> Dict[str, object]:
        return {
            "plan_id": self.plan_id,
            "source": self.source,
            "created_at": self.created_at,
            "status": self.status,
            "tasks": [task.to_dict() for task in self.tasks],
        }

    @classmethod
    def from_dict(cls, data: Dict[str, object]) -> "FlashPlan":
        return cls(
            plan_id=str(data.get("plan_id", "")),
            source=str(data.get("source", "")),
            created_at=str(data.get("created_at", "")),
            status=str(data.get("status", STATUS_PENDING)),
            tasks=[FlashTask.from_dict(item) for item in data.get("tasks", [])],  # type: ignore[arg-type]
        )


class FlashEngine:
    """刷机执行器。"""

    def __init__(self, fastboot: Optional[FastbootWrapper] = None,
                 guard: Optional[SafetyGuard] = None,
                 config: Optional[Config] = None,
                 backup_manager: Optional[BackupManager] = None) -> None:
        self.fastboot = fastboot or FastbootWrapper()
        self.guard = guard or SafetyGuard()
        self.config = config or Config()
        self.backups = backup_manager or BackupManager()
        self.current_plan: Optional[FlashPlan] = None
        self.aborted = False

    # ---------- 计划构建 ----------

    def build_plan(self, info: FirmwareInfo, device: DeviceInfo,
                   selected: Optional[List[str]] = None,
                   mode: Optional[str] = None) -> FlashPlan:
        """根据固件与设备生成任务表。"""
        current_mode = mode or self.config.get("mode", "beginner")
        if not info.files:
            raise FlashError(tr("固件尚未解压，无法生成刷机计划"))
        if device.mode != "fastboot":
            raise FlashError(tr("刷机前请先将设备重启到 Fastboot 模式"))

        selected_set = {name.lower() for name in selected} if selected else None
        tasks: List[FlashTask] = []
        for file_path in info.files:
            file_path = Path(file_path)
            partition = file_path.stem.lower()
            if not _PARTITION_RE.match(partition):
                log.warning(tr("跳过无法识别的镜像：%s"), file_path.name)
                continue
            if selected_set and partition not in selected_set:
                continue
            if partition in DANGEROUS_PARTITIONS:
                if current_mode == "beginner":
                    raise FlashError(f"新手模式禁止刷写高风险分区：{partition}")
                risk = "high"
            elif partition in SAFE_PARTITIONS:
                risk = "normal"
            elif current_mode == "beginner":
                raise FlashError(f"新手模式不支持未知分区：{partition}")
            else:
                risk = "high"

            digest = checksum.hash_file(file_path, "sha256") if file_path.is_file() else ""
            tasks.append(FlashTask(partition=partition, image=str(file_path), risk=risk, sha256=digest))

        if not tasks:
            raise FlashError(tr("刷机计划为空，请检查固件或分区选择"))

        plan = FlashPlan(
            plan_id=f"{datetime.now():%Y%m%d_%H%M%S}_{re.sub(r'[^A-Za-z0-9_-]', '_', device.codename or 'device')}",
            source=str(info.path),
            tasks=tasks,
        )
        log.info(tr("刷机计划已生成：%d 个任务，模式=%s"), len(tasks), current_mode)
        return plan

    # ---------- 检查点 ----------

    def _checkpoint_path(self, plan_id: str) -> Path:
        return paths.checkpoints_dir() / f"{plan_id}.json"

    def save_checkpoint(self, plan: FlashPlan) -> None:
        path = self._checkpoint_path(plan.plan_id)
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(plan.to_dict(), ensure_ascii=False, indent=2), encoding="utf-8")
        log.debug(tr("检查点已保存：%s"), path)

    def load_checkpoint(self, plan_id: str) -> FlashPlan:
        path = self._checkpoint_path(plan_id)
        if not path.is_file():
            raise FlashError(f"检查点不存在：{path}")
        try:
            return FlashPlan.from_dict(json.loads(path.read_text(encoding="utf-8")))
        except (OSError, json.JSONDecodeError, TypeError) as exc:
            raise FlashError(f"检查点损坏：{exc}") from exc

    def list_checkpoints(self) -> List[FlashPlan]:
        directory = paths.checkpoints_dir()
        if not directory.is_dir():
            return []
        plans: List[FlashPlan] = []
        for path in sorted(directory.glob("*.json")):
            try:
                plans.append(self.load_checkpoint(path.stem))
            except FlashError:
                continue
        return plans

    # ---------- 执行 ----------

    def execute(self, plan: FlashPlan, device: DeviceInfo,
                progress_cb: Optional[Callable[[FlashTask, int, int], None]] = None,
                pause_cb: Optional[Callable[[str], None]] = None) -> bool:
        """按计划逐项刷写；任一失败立即暂停并保留检查点。"""
        if device.mode != "fastboot":
            raise FlashError(tr("设备必须处于 Fastboot 模式才能刷机"))
        self.current_plan = plan
        self.aborted = False
        total = len(plan.tasks)

        for index, task in enumerate(plan.tasks):
            if self.aborted:
                log.warning(tr("用户中止刷机，已保留检查点"))
                return False
            if task.status == STATUS_DONE:
                continue
            if progress_cb:
                progress_cb(task, index + 1, total)

            try:
                self._execute_task(task, device)
            except FlashError as exc:
                task.status = STATUS_FAILED
                plan.status = "paused"
                self.save_checkpoint(plan)
                message = (
                    f"第 {index + 1}/{total} 步失败：{task.partition}\n{exc}\n\n"
                    + tr("刷机已暂停，未刷写的分区保持原状。\n")
                    + tr("请检查 USB 连接后选择「续刷」，或使用备份执行回滚。")
                )
                log.error(message)
                if pause_cb:
                    pause_cb(message)
                return False

            task.status = STATUS_DONE
            self.save_checkpoint(plan)

        plan.status = "completed"
        self.save_checkpoint(plan)
        log.info(tr("刷机计划完成：%s"), plan.plan_id)
        return True

    def _execute_task(self, task: FlashTask, device: DeviceInfo) -> None:
        image = Path(task.image)
        if not image.is_file():
            raise FlashError(f"镜像文件不存在：{image}")
        if task.sha256 and checksum.hash_file(image, "sha256") != task.sha256:
            raise FlashError(f"镜像在执行前发生变化：{image.name}")

        if task.risk == "high":
            if not self.guard.confirm_dangerous(
                f"刷写高风险分区 {task.partition}",
                f"该分区包含设备身份、校准或引导数据，刷错将导致设备无法恢复。镜像：{image.name}",
            ):
                raise FlashError(tr("用户拒绝高风险分区确认"))
        if not self.guard.confirm_flash(task.partition, image.name):
            raise FlashError(tr("用户拒绝刷写确认"))

        result = self.fastboot.flash(task.partition, image, device.serial)
        if not result.ok:
            raise FlashError(result.error or result.first_line() or "fastboot 返回失败")
        log.info(tr("分区刷写成功：%s"), task.partition)

    def resume(self, device: DeviceInfo,
               progress_cb: Optional[Callable[[FlashTask, int, int], None]] = None,
               pause_cb: Optional[Callable[[str], None]] = None) -> bool:
        """从最近一个未完成检查点续刷。"""
        plans = [p for p in self.list_checkpoints() if p.status != "completed"]
        if not plans:
            raise FlashError(tr("没有可续刷的任务"))
        plan = plans[-1]
        for task in plan.tasks:
            if task.status == STATUS_FAILED:
                task.status = STATUS_PENDING
        log.info(tr("恢复检查点：%s"), plan.plan_id)
        return self.execute(plan, device, progress_cb, pause_cb)

    def rollback(self, device: DeviceInfo, backup_dir: Path) -> bool:
        """用已验证备份回滚全部分区。"""
        ok, errors = self.backups.verify_backup(backup_dir)
        if not ok:
            log.error(tr("备份校验失败，拒绝回滚：%s"), errors)
            return False
        if device.mode != "fastboot":
            log.error(tr("回滚要求设备处于 Fastboot 模式"))
            return False

        manifest = json.loads((Path(backup_dir) / "manifest.json").read_text(encoding="utf-8"))
        for partition, entry in manifest.get("partitions", {}).items():
            image = Path(backup_dir) / entry["file"]
            if not self.backups.restore_partition(device, partition, image, self.guard):
                log.error(tr("回滚在分区 %s 失败"), partition)
                return False
        return True
