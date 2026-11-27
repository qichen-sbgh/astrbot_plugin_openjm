"""插件核心：与 AstrBot 无关的纯逻辑（配置、规则、去重、下载、打包、加密）。

`main.py` 只负责接事件、贴表情、发文件；这一包可以单独跑测试。
"""

from .config import PluginConfig
from .pack import PackError, images_to_pdf
from .pipeline import ExportError, ExportResult, build_export, cleanup, encrypt_to_openjm, resolve_key_file
from .rules import JM_ID_PATTERN, Skip, decide, parse_jm_id
from .source import Album, SourceError, download_album
from .store import SuccessStore

__all__ = [
    "PluginConfig",
    "PackError",
    "images_to_pdf",
    "ExportError",
    "ExportResult",
    "build_export",
    "cleanup",
    "encrypt_to_openjm",
    "resolve_key_file",
    "JM_ID_PATTERN",
    "Skip",
    "decide",
    "parse_jm_id",
    "Album",
    "SourceError",
    "download_album",
    "SuccessStore",
]
