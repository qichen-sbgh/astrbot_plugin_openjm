"""插件配置：把 AstrBot 的 config dict 归一化成一个不可变对象。

AstrBot 的配置来自 WebUI 生成的 `_conf_schema.json`，值可能是 str/int/list 的混合，
这里统一成集合/整数/去空字符串的形式，后续判断就不用到处做类型兜底。
"""

from __future__ import annotations

from dataclasses import dataclass
from typing import Any, Iterable, Mapping

DEFAULT_EMOJI_PROCESSING = "324"
DEFAULT_EMOJI_FAILED = "5"


def _as_str_set(value: Any) -> set[str]:
    if value is None:
        return set()
    if isinstance(value, (str, int)):
        value = [value]
    if not isinstance(value, Iterable):
        return set()
    out: set[str] = set()
    for item in value:
        if item is None:
            continue
        text = str(item).strip()
        if text:
            out.add(text)
    return out


def _as_int(value: Any, default: int, *, minimum: int = 0, maximum: int | None = None) -> int:
    try:
        number = int(str(value).strip())
    except (TypeError, ValueError):
        return default
    if number < minimum:
        return minimum
    if maximum is not None and number > maximum:
        return maximum
    return number


def _as_text(value: Any, default: str = "") -> str:
    """None（没这个配置）才用默认值；显式留空就是空——表情留空意味着"不贴"。"""
    if value is None:
        return default
    return str(value).strip()


@dataclass(frozen=True)
class PluginConfig:
    """一次加载后就不再变化的配置快照。"""

    group_whitelist: set[str]
    jm_blacklist: set[str]
    dedupe_days: int
    openjm_key_file: str
    work_dir: str
    jmcomic_option_file: str
    emoji_processing: str
    emoji_failed: str
    concurrency: int
    max_images: int

    @classmethod
    def from_mapping(cls, raw: Mapping[str, Any] | None) -> "PluginConfig":
        raw = raw or {}
        return cls(
            group_whitelist=_as_str_set(raw.get("group_whitelist")),
            jm_blacklist=_as_str_set(raw.get("jm_blacklist")),
            dedupe_days=_as_int(raw.get("dedupe_days"), 7, minimum=0, maximum=3650),
            openjm_key_file=_as_text(raw.get("openjm_key_file")),
            work_dir=_as_text(raw.get("work_dir")),
            jmcomic_option_file=_as_text(raw.get("jmcomic_option_file")),
            emoji_processing=_as_text(raw.get("emoji_processing"), DEFAULT_EMOJI_PROCESSING),
            emoji_failed=_as_text(raw.get("emoji_failed"), DEFAULT_EMOJI_FAILED),
            concurrency=_as_int(raw.get("concurrency"), 2, minimum=1, maximum=8),
            max_images=_as_int(raw.get("max_images"), 0, minimum=0),
        )
