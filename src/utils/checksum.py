"""文件完整性校验工具。

采用流式读取，可校验数 GB 的分区镜像而不会撑爆内存。
"""

from __future__ import annotations

import hashlib
import hmac
import re
from pathlib import Path
from typing import Callable, Optional, Tuple

ProgressCallback = Optional[Callable[[int, int], None]]
_CHUNK_SIZE = 1024 * 1024
_SUPPORTED = {"md5", "sha1", "sha256", "sha512"}


def hash_file(path: Path, algorithm: str = "sha256", progress_cb: ProgressCallback = None) -> str:
    """计算文件哈希。algorithm 支持 md5/sha1/sha256/sha512。"""
    algorithm = algorithm.lower()
    if algorithm not in _SUPPORTED:
        raise ValueError(f"不支持的哈希算法：{algorithm}")

    path = Path(path)
    total = path.stat().st_size
    digest = hashlib.new(algorithm)
    read = 0
    with path.open("rb") as stream:
        while True:
            chunk = stream.read(_CHUNK_SIZE)
            if not chunk:
                break
            digest.update(chunk)
            read += len(chunk)
            if progress_cb:
                progress_cb(read, total)
    return digest.hexdigest()


def parse_checksum_file(sidecar: Path) -> Tuple[str, str, Optional[str]]:
    """解析 md5sum / sha256sum 风格的校验文件。

    返回 (算法, 期望值, 目标文件名)。解析失败抛出 ValueError。
    """
    sidecar = Path(sidecar)
    algorithm = sidecar.suffix.lstrip(".").lower()
    if algorithm not in _SUPPORTED:
        algorithm = "md5"
    text = sidecar.read_text(encoding="utf-8", errors="ignore").strip()
    if not text:
        raise ValueError("校验文件为空")

    # 兼容 "0123  file.img" 与 "MD5 (file.img) = 0123" 两种格式
    match = re.match(r"^([0-9a-fA-F]{32,128})\s+[*]?(.+)$", text.splitlines()[0])
    if match:
        return algorithm, match.group(1).lower(), Path(match.group(2).strip()).name

    match = re.match(r"^[A-Za-z0-9]+\s*\(([^)]+)\)\s*=\s*([0-9a-fA-F]{32,128})$", text.splitlines()[0])
    if match:
        return algorithm, match.group(2).lower(), Path(match.group(1).strip()).name
    raise ValueError("无法识别的校验文件格式")


def verify_against_sidecar(path: Path, sidecar: Path, progress_cb: ProgressCallback = None) -> Tuple[bool, str]:
    """用同目录校验文件验证目标文件。"""
    path = Path(path)
    algorithm, expected, target = parse_checksum_file(sidecar)
    if target and target != path.name:
        return False, f"校验文件指向 {target}，与目标 {path.name} 不一致"
    actual = hash_file(path, algorithm, progress_cb)
    ok = hmac.compare_digest(actual, expected)
    return ok, f"{algorithm.upper()}：期望 {expected}，实际 {actual}"


def verify_hash(path: Path, expected: str, algorithm: str = "sha256",
                progress_cb: ProgressCallback = None) -> Tuple[bool, str]:
    """比对用户提供的官方校验码。"""
    actual = hash_file(path, algorithm, progress_cb)
    ok = hmac.compare_digest(actual, expected.strip().lower())
    return ok, f"{algorithm.upper()}：期望 {expected.strip().lower()}，实际 {actual}"
