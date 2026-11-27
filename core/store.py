"""成功记录：某个 JM 号在 N 天内成功发过文件，就不再重复解析。

只记"成功发出文件"的号——失败的不记，用户重发时应该还能再试。
数据是一个 JSON 文件：`{"1234567": 1795797849}`（值为发送时的 Unix 秒）。
"""

from __future__ import annotations

import json
import os
import tempfile
import time
from pathlib import Path
from typing import Any, Dict

DEFAULT_TTL_DAYS = 7


class SuccessStore:
    def __init__(self, path: Path, ttl_days: int = DEFAULT_TTL_DAYS) -> None:
        self._path = Path(path)
        self._ttl_days = max(0, int(ttl_days))
        self._records: Dict[str, int] = {}
        self._load()

    # ---------------------------------------------------------------- 查询

    def is_recent(self, jm_id: str, *, now: float | None = None) -> bool:
        """该 JM 号是否在 TTL 内成功发送过。TTL 为 0 时永远返回 False。"""
        if self._ttl_days <= 0:
            return False
        sent_at = self._records.get(str(jm_id))
        if sent_at is None:
            return False
        current = time.time() if now is None else now
        return current - sent_at < self._ttl_days * 86400

    # ---------------------------------------------------------------- 写入

    def mark(self, jm_id: str, *, now: float | None = None) -> None:
        self.prune(now=now)
        self._records[str(jm_id)] = int(time.time() if now is None else now)
        self._save()

    def prune(self, *, now: float | None = None) -> int:
        """清掉过期记录，返回删除条数。"""
        if self._ttl_days <= 0:
            removed = len(self._records)
            self._records.clear()
            return removed
        current = time.time() if now is None else now
        deadline = current - self._ttl_days * 86400
        stale = [key for key, ts in self._records.items() if ts <= deadline]
        for key in stale:
            del self._records[key]
        return len(stale)

    # ---------------------------------------------------------------- 落盘

    def _load(self) -> None:
        try:
            raw = self._path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return
        try:
            data: Any = json.loads(raw) if raw.strip() else {}
        except json.JSONDecodeError:
            return
        if not isinstance(data, dict):
            return
        for key, value in data.items():
            try:
                self._records[str(key)] = int(value)
            except (TypeError, ValueError):
                continue

    def _save(self) -> None:
        """原子写：先写同目录临时文件再替换，避免半个 JSON。"""
        self._path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(self._records, ensure_ascii=False, sort_keys=True)
        fd, tmp_name = tempfile.mkstemp(dir=str(self._path.parent), prefix=".success-", suffix=".tmp")
        try:
            with os.fdopen(fd, "w", encoding="utf-8") as handle:
                handle.write(payload)
            os.replace(tmp_name, self._path)
        except BaseException:
            try:
                os.unlink(tmp_name)
            except OSError:
                pass
            raise
