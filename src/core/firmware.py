"""固件识别与多重校验。

支持卡刷 ZIP、分区 IMG、高通 MBN；校验码、机型、格式三重把关。
"""

from __future__ import annotations

import re
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Dict, List, Optional

from ..utils import checksum
from ..utils.logger import get_logger
from .device import DeviceInfo
from ..utils.i18n import tr

log = get_logger("firmware")

_SUPPORTED_SUFFIXES = {".zip", ".img", ".mbn"}
_SPARSE_MAGIC = bytes.fromhex("3aff26ed")
_BOARD_RE = re.compile(r"require\s+board=([\w,.-]+)", re.I)
_PRE_DEVICE_RE = re.compile(r"^pre-device=(.+)$", re.I | re.M)


@dataclass
class FirmwareInfo:
    """固件元信息。"""

    path: Path
    kind: str = "unknown"                 # zip / img / mbn / unknown
    codenames: List[str] = field(default_factory=list)
    files: List[Path] = field(default_factory=list)
    size: int = 0
    hashes: Dict[str, str] = field(default_factory=dict)
    expected_hash: str = ""
    hash_source: str = "none"             # sidecar / user / none
    metadata: Dict[str, str] = field(default_factory=dict)

    @property
    def integrity_verified(self) -> bool:
        return self.hash_source in {"sidecar", "user"}


@dataclass
class ValidationResult:
    """校验结论。errors 非空或 verified=False 时禁止刷机。"""

    ok: bool
    verified: bool
    errors: List[str] = field(default_factory=list)
    warnings: List[str] = field(default_factory=list)
    info: Optional[FirmwareInfo] = None


class FirmwareParser:
    """解析固件格式、机型信息和校验文件。"""

    def parse(self, path: Path) -> FirmwareInfo:
        path = Path(path)
        if not path.is_file():
            raise FileNotFoundError(f"固件不存在：{path}")
        suffix = path.suffix.lower()
        if suffix not in _SUPPORTED_SUFFIXES:
            raise ValueError(f"不支持的固件格式：{suffix or tr('(无后缀)')}")

        info = FirmwareInfo(path=path, size=path.stat().st_size)
        info.kind = suffix.lstrip(".")
        if info.kind == "zip":
            self._parse_zip(info)
        elif info.kind == "img":
            self._parse_img(info)
        else:
            self._parse_mbn(info)

        self._load_sidecar(info)
        return info

    def _parse_zip(self, info: FirmwareInfo) -> None:
        with zipfile.ZipFile(info.path) as archive:
            names = archive.namelist()
            info.metadata["entries"] = str(len(names))
            for name in names:
                lower = name.lower()
                if lower.endswith((".img", ".mbn")):
                    info.files.append(Path(name))

                if lower.endswith("android-info.txt"):
                    text = archive.read(name).decode("utf-8", errors="ignore")
                    for match in _BOARD_RE.finditer(text):
                        info.codenames.extend(
                            part.strip() for part in match.group(1).split(",") if part.strip()
                        )
                if lower.endswith("metadata"):
                    text = archive.read(name).decode("utf-8", errors="ignore")
                    for line in text.splitlines():
                        if "=" in line:
                            key, value = line.split("=", 1)
                            info.metadata[key.strip()] = value.strip()
                    pre_device = _PRE_DEVICE_RE.search(text)
                    if pre_device:
                        info.codenames.extend(
                            part.strip() for part in pre_device.group(1).split(",") if part.strip()
                        )
        info.codenames = sorted(set(info.codenames))

    def _parse_img(self, info: FirmwareInfo) -> None:
        with info.path.open("rb") as stream:
            magic = stream.read(4)
        info.metadata["layout"] = "sparse" if magic == _SPARSE_MAGIC else "raw"
        info.metadata["partition_hint"] = info.path.stem.lower()
        info.files = [info.path]

    def _parse_mbn(self, info: FirmwareInfo) -> None:
        info.metadata["layout"] = "qualcomm-mbn"
        info.files = [info.path]

    def _load_sidecar(self, info: FirmwareInfo) -> None:
        """优先查找 <固件名>.sha256 / .md5，以及同名 _sha256.txt。"""
        candidates = [
            info.path.with_suffix(info.path.suffix + ".sha256"),
            info.path.with_suffix(info.path.suffix + ".md5"),
            info.path.with_name(f"{info.path.stem}_sha256.txt"),
            info.path.with_name(f"{info.path.stem}.md5"),
        ]
        for candidate in candidates:
            if candidate.is_file():
                try:
                    algorithm, expected, _ = checksum.parse_checksum_file(candidate)
                    info.expected_hash = expected
                    info.hash_source = "sidecar"
                    info.metadata["checksum_file"] = candidate.name
                    info.hashes[algorithm] = expected
                    return
                except ValueError as exc:
                    log.warning(tr("校验文件 %s 解析失败：%s"), candidate.name, exc)

    def extract(self, info: FirmwareInfo, output_dir: Path) -> List[Path]:
        """安全解压 ZIP 内的 img/mbn（拒绝路径穿越），返回实际文件列表。"""
        output_dir = Path(output_dir)
        output_dir.mkdir(parents=True, exist_ok=True)
        if info.kind != "zip":
            return [info.path]

        extracted: List[Path] = []
        with zipfile.ZipFile(info.path) as archive:
            for member in archive.namelist():
                if not member.lower().endswith((".img", ".mbn")):
                    continue
                name = Path(member).name
                if not name or name in {".", ".."}:
                    continue
                target = output_dir / name
                with archive.open(member) as source, target.open("wb") as sink:
                    while True:
                        chunk = source.read(1024 * 1024)
                        if not chunk:
                            break
                        sink.write(chunk)
                extracted.append(target)
        info.files = extracted
        log.info(tr("固件已解压到 %s，共 %d 个镜像"), output_dir, len(extracted))
        return extracted


class FirmwareValidator:
    """按「完整性 -> 机型 -> 格式」顺序校验固件。"""

    def __init__(self, parser: Optional[FirmwareParser] = None) -> None:
        self.parser = parser or FirmwareParser()

    def validate(self, path: Path, device: DeviceInfo,
                 expected_hash: str = "", extract_dir: Optional[Path] = None,
                 progress_cb=None) -> ValidationResult:
        errors: List[str] = []
        warnings: List[str] = []

        try:
            info = self.parser.parse(Path(path))
        except (OSError, ValueError, zipfile.BadZipFile) as exc:
            return ValidationResult(ok=False, verified=False, errors=[f"固件解析失败：{exc}"])

        if expected_hash:
            info.expected_hash = expected_hash.strip().lower()
            info.hash_source = "user"

        if info.hash_source != "none":
            ok, detail = checksum.verify_hash(
                info.path, info.expected_hash, "sha256", progress_cb
            )
            info.hashes["sha256_actual"] = detail.split(tr("实际 "))[-1] if tr("实际 ") in detail else ""
            if not ok:
                errors.append(f"固件校验码不匹配（{detail}）")
            else:
                log.info(tr("固件完整性校验通过：%s"), info.path.name)
        else:
            warnings.append(tr("未找到校验文件，无法验证固件完整性；建议放入同目录 .sha256 文件。"))

        if extract_dir and info.kind == "zip":
            try:
                self.parser.extract(info, extract_dir)
            except (OSError, zipfile.BadZipFile) as exc:
                errors.append(f"固件解压失败：{exc}")
        if not info.files:
            errors.append(tr("固件中没有可刷写的镜像文件。"))

        device_codename = (device.codename or "").strip().lower()
        if info.codenames:
            candidates = {name.strip().lower() for name in info.codenames}
            if device_codename and device_codename not in candidates:
                errors.append(
                    f"机型不匹配：设备为 {device.codename}，固件为 {', '.join(info.codenames)}"
                )
            elif not device_codename:
                warnings.append(tr("无法读取设备代号，请手动确认固件是否对应本机。"))
        else:
            warnings.append(tr("固件未声明适配机型，请确认来源可靠。"))

        if info.kind == "mbn":
            warnings.append(tr("MBN 属于高通底层固件，仅建议在 EDL 模式下由线刷工具使用。"))

        verified = info.integrity_verified and not any(tr("校验码不匹配") in e for e in errors)
        return ValidationResult(
            ok=not errors,
            verified=verified,
            errors=errors,
            warnings=warnings,
            info=info,
        )
