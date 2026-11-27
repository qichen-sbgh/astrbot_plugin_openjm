"""纯规则判断：什么消息算 JM 号、在哪个群、要不要跳过。

这一层不依赖 AstrBot，也不碰网络和磁盘，方便单测。
「7 天内发过就不再解析」属于状态，放在 `store.py`，这里只做无状态判断。
"""

from __future__ import annotations

import re
import unicodedata
from enum import Enum

#: JM 号：5-9 位纯数字。太短容易撞日期/楼层号，太长不是有效编号。
#: 只认 ASCII 数字，但校验前会先做 NFKC 归一化——中文输入法打出的全角「１２３４５」也能用。
JM_ID_PATTERN = re.compile(r"^[0-9]{5,9}$")


class Skip(str, Enum):
    """不看这条消息的原因（用于日志，不发给用户）。"""

    NONE = ""
    GROUP_NOT_WHITELISTED = "group_not_whitelisted"
    NOT_A_JM_ID = "not_a_jm_id"
    JM_BLACKLISTED = "jm_blacklisted"

    @property
    def should_skip(self) -> bool:
        return self is not Skip.NONE


def parse_jm_id(text: str | None) -> str | None:
    """整条消息就是纯数字（5-9 位）时才返回；带任何其它字符都不算。

    先做 NFKC 归一化：全角数字转半角，避免用户用中文输入法打出来就识别不了。
    """
    if not text:
        return None
    candidate = unicodedata.normalize("NFKC", text).strip()
    if not JM_ID_PATTERN.fullmatch(candidate):
        return None
    return candidate


def decide(
    *,
    message_text: str | None,
    group_id: str | None,
    whitelist: set[str],
    blacklist: set[str],
) -> tuple[Skip, str | None]:
    """返回 (跳过原因, JM 号)。

    顺序有意为之：先判群（最便宜的排除），再判格式，最后判黑名单。
    """
    group = (group_id or "").strip()
    if not group or group not in whitelist:
        return Skip.GROUP_NOT_WHITELISTED, None

    jm_id = parse_jm_id(message_text)
    if jm_id is None:
        return Skip.NOT_A_JM_ID, None

    if jm_id in blacklist:
        return Skip.JM_BLACKLISTED, jm_id

    return Skip.NONE, jm_id
