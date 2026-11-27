"""运行期"本群启用"记录。

白名单有两种来源：配置文件里的 `group_whitelist`，以及群里管理员执行 `/openjm enable`
写入本文件。两者取并集——这样装上插件后不用改配置，群里发一条命令就能启用。
"""

from __future__ import annotations

import json
import os
import tempfile
from pathlib import Path
from typing import Set


class GroupStore:
    def __init__(self, path: Path) -> None:
        self._path = Path(path)
        self._groups: Set[str] = set()
        self._load()

    def all(self) -> Set[str]:
        return set(self._groups)

    def __contains__(self, group_id: str) -> bool:
        return str(group_id) in self._groups

    def add(self, group_id: str) -> bool:
        """返回 True 表示这次是新加的。"""
        gid = str(group_id).strip()
        if not gid or gid in self._groups:
            return False
        self._groups.add(gid)
        self._save()
        return True

    def remove(self, group_id: str) -> bool:
        gid = str(group_id).strip()
        if gid not in self._groups:
            return False
        self._groups.discard(gid)
        self._save()
        return True

    # ---------------------------------------------------------------- 落盘

    def _load(self) -> None:
        try:
            raw = self._path.read_text(encoding="utf-8")
        except (OSError, UnicodeDecodeError):
            return
        try:
            data = json.loads(raw) if raw.strip() else []
        except json.JSONDecodeError:
            return
        if isinstance(data, list):
            self._groups = {str(item).strip() for item in data if str(item).strip()}

    def _save(self) -> None:
        self._path.parent.mkdir(parents=True, exist_ok=True)
        payload = json.dumps(sorted(self._groups), ensure_ascii=False, indent=2)
        fd, tmp_name = tempfile.mkstemp(dir=str(self._path.parent), prefix=".groups-", suffix=".tmp")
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
