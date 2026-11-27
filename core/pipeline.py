"""一条龙：JM 号 → 下载图片 → 合成 PDF → openjm 加密成 .jm。

刻意不依赖 AstrBot：这样这条链路可以脱离机器人框架单测（用假图片跑通打包与加密）。
"""

from __future__ import annotations

import os
import shutil
from dataclasses import dataclass
from pathlib import Path
from typing import Dict, Tuple

from .builtin_key import builtin_keys
from .config import PluginConfig
from .pack import images_to_pdf
from .source import Album, download_album


class ExportError(RuntimeError):
    """导出失败：缺依赖、密钥不对、打包失败等。"""


@dataclass
class ExportResult:
    jm_path: Path
    album_title: str
    work_dir: Path


def resolve_keys(cfg: PluginConfig) -> Tuple[Dict[int, bytes], str]:
    """返回 (根密钥表, 来源说明)。

    优先级：配置里的 `openjm_key_file` > 环境变量 `OPENJM_KEY_FILE` > 内置密钥。
    内置密钥与正式版 App 一致，所以默认就是能用的。
    """
    candidate = (cfg.openjm_key_file or os.environ.get("OPENJM_KEY_FILE", "") or "").strip()
    if not candidate:
        return builtin_keys(), "内置密钥（与正式版 App 一致）"

    if not Path(candidate).is_file():
        raise ExportError(f"openjm 根密钥文件不存在：{candidate}")

    try:
        from openjm import load_root_keys
    except ImportError as exc:  # pragma: no cover - 只在缺少依赖时触发
        raise ExportError("缺少 openjm SDK，请 `pip install openjm @ git+https://github.com/qichen-sbgh/openjm-sdk@sdk-v0.1.0`") from exc

    return load_root_keys(candidate), f"配置文件 {candidate}"


def encrypt_to_openjm(pdf_path: Path, keys: Dict[int, bytes]) -> Path:
    """用 openjm 把 PDF 封成 .jm；输出文件名由 SDK 脱敏成 doc_日期_随机.jm。"""
    try:
        from openjm import JMCrypto
    except ImportError as exc:  # pragma: no cover - 只在缺少依赖时触发
        raise ExportError("缺少 openjm SDK，请 `pip install openjm @ git+https://github.com/qichen-sbgh/openjm-sdk@sdk-v0.1.0`") from exc

    crypto = JMCrypto(keys)
    result = crypto.encrypt_file(str(pdf_path), mask_name=True)
    return Path(result.output_path)


def build_export(jm_id: str, cfg: PluginConfig, data_dir: Path) -> ExportResult:
    """下载 + 打包 + 加密。阻塞调用，调用方自行丢线程池。"""
    keys, _source = resolve_keys(cfg)
    work_root = Path(cfg.work_dir) if cfg.work_dir else Path(data_dir) / "work"
    work_dir = work_root / str(jm_id)
    shutil.rmtree(work_dir, ignore_errors=True)
    work_dir.mkdir(parents=True, exist_ok=True)

    album: Album = download_album(
        jm_id,
        option_file=cfg.jmcomic_option_file,
        work_dir=work_dir,
        max_images=cfg.max_images,
    )

    pdf_path = images_to_pdf(album.images, work_dir / f"{album.album_id}.pdf")
    jm_path = encrypt_to_openjm(pdf_path, keys)
    if not jm_path.is_file():
        raise ExportError("加密产物不存在，openjm SDK 可能写到了别处")
    return ExportResult(jm_path=jm_path, album_title=album.title, work_dir=work_dir)


def cleanup(work_dir: Path) -> None:
    """删掉这次任务的工作目录（图片 + PDF + 中间产物）。"""
    shutil.rmtree(Path(work_dir), ignore_errors=True)
