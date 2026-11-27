"""插件核心：与 AstrBot 无关的纯逻辑（配置、规则、去重、下载、打包、加密）。

`main.py` 只负责接事件、贴表情、发文件；这一包可以单独跑测试。
"""

from .builtin_key import BUILTIN_KEY_HEX, BUILTIN_KEY_ID, builtin_keys
from .config import PluginConfig
from .groups import GroupStore
from .pack import PackError, images_to_pdf
from .pipeline import ExportError, ExportResult, build_export, cleanup, encrypt_to_openjm, resolve_keys
from .rules import JM_ID_PATTERN, Skip, decide, parse_jm_id
from .source import Album, SourceError, download_album
from .store import SuccessStore

__all__ = [
    "BUILTIN_KEY_HEX",
    "BUILTIN_KEY_ID",
    "builtin_keys",
    "PluginConfig",
    "GroupStore",
    "PackError",
    "images_to_pdf",
    "ExportError",
    "ExportResult",
    "build_export",
    "cleanup",
    "encrypt_to_openjm",
    "resolve_keys",
    "JM_ID_PATTERN",
    "Skip",
    "decide",
    "parse_jm_id",
    "Album",
    "SourceError",
    "download_album",
    "SuccessStore",
]
