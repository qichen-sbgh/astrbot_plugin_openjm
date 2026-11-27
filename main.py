"""openjm AstrBot 插件。

在群里发一条 5-9 位的纯数字消息时：
1. 贴一个「处理中」表情；
2. 把它当 JM 号下载 → 合成 PDF → 用 openjm SDK 加密成 `.jm`；
3. 只把 `.jm` 文件发回群里（不附带任何文字，不暴露标题等信息）；
4. 失败时贴一个「失败」表情；成功过的号在 N 天内不再重复处理。

**装上就能用**：根密钥内置（与正式版 App 一致），群里管理员发一次
`/openjm enable` 开启本群即可，不需要改配置文件。只处理群聊，私聊不管。

业务逻辑都在 `core/` 里，本文件只做 AstrBot 侧的接线（事件、表情、发文件）。
"""

from __future__ import annotations

import asyncio
from pathlib import Path
from typing import Dict, Set

import astrbot.api.message_components as Comp
from astrbot.api import AstrBotConfig, logger
from astrbot.api.event import AstrMessageEvent, filter
from astrbot.api.star import Context, Star, StarTools, register

from .core import (
    GroupStore,
    PluginConfig,
    SuccessStore,
    build_export,
    cleanup,
    decide,
    resolve_keys,
)
from .core.pipeline import ExportError
from .core.source import SourceError

PLUGIN_NAME = "astrbot_plugin_openjm"
PLUGIN_VERSION = "0.2.0"
PLUGIN_REPO = "https://github.com/qichen-sbgh/astrbot_plugin_openjm"

#: 发完文件后多久清理工作目录：给上传留足时间，又不会把临时文件一直堆着
CLEANUP_DELAY_SECONDS = 600


@register(
    PLUGIN_NAME,
    "qichen-sbgh",
    "群里的 JM 号 → PDF → openjm 加密成 .jm 发回群里",
    PLUGIN_VERSION,
    PLUGIN_REPO,
)
class OpenJmPlugin(Star):
    def __init__(self, context: Context, config: AstrBotConfig = None):
        super().__init__(context)
        self.cfg = PluginConfig.from_mapping(config or {})

        try:
            self.data_dir = Path(StarTools.get_data_dir(PLUGIN_NAME))
        except Exception:  # 老版本 AstrBot 没有 StarTools 时退回插件目录
            self.data_dir = Path(__file__).parent / "data"
        self.data_dir.mkdir(parents=True, exist_ok=True)

        self.store = SuccessStore(self.data_dir / "sent.json", ttl_days=self.cfg.dedupe_days)
        self.groups = GroupStore(self.data_dir / "groups.json")
        self._semaphore = asyncio.Semaphore(self.cfg.concurrency)
        self._locks: Dict[str, asyncio.Lock] = {}
        self._background: Set[asyncio.Task] = set()

        logger.info(
            f"[openjm] 已加载：配置白名单 {len(self.cfg.group_whitelist)} 个群，"
            f"运行期启用 {len(self.groups.all())} 个群，黑名单 {len(self.cfg.jm_blacklist)} 个号，"
            f"重复窗口 {self.cfg.dedupe_days} 天"
        )
        if not self._effective_whitelist():
            logger.warning("[openjm] 还没有任何群启用：在目标群发一次 /openjm enable 即可")

    # ------------------------------------------------------------------ 事件

    @filter.event_message_type(filter.EventMessageType.GROUP_MESSAGE)
    async def on_group_message(self, event: AstrMessageEvent):
        group_id = self._group_id(event)
        skip, jm_id = decide(
            message_text=event.message_str,
            group_id=group_id,
            whitelist=self._effective_whitelist(),
            blacklist=self.cfg.jm_blacklist,
        )
        if skip.should_skip or not jm_id:
            return

        if self.store.is_recent(jm_id):
            logger.debug(f"[openjm] {jm_id} 在 {self.cfg.dedupe_days} 天内发过，跳过")
            return

        lock = self._locks.setdefault(jm_id, asyncio.Lock())
        async with self._semaphore, lock:
            # 排队期间可能已经有别的群友触发过同一个号
            if self.store.is_recent(jm_id):
                return

            await self._react(event, self.cfg.emoji_processing)

            try:
                result = await asyncio.to_thread(build_export, jm_id, self.cfg, self.data_dir)
            except (SourceError, ExportError) as exc:
                logger.warning(f"[openjm] {jm_id} 解析失败：{exc}")
                await self._react(event, self.cfg.emoji_failed)
                return
            except Exception:
                logger.exception(f"[openjm] {jm_id} 解析出现未预期异常")
                await self._react(event, self.cfg.emoji_failed)
                return

            # 只发文件：不带文字，不透露标题、页数、来源
            yield event.chain_result(
                [Comp.File(name=result.jm_path.name, file=str(result.jm_path))]
            )

            self.store.mark(jm_id)
            logger.info(f"[openjm] 已发送 {jm_id} → {result.jm_path.name}")
            self._schedule_cleanup(result.work_dir)

    # ------------------------------------------------------------------ 指令

    @filter.command("openjm")
    @filter.permission_type(filter.PermissionType.ADMIN)
    async def openjm_command(self, event: AstrMessageEvent):
        """`/openjm` 看状态；`/openjm enable` / `/openjm disable` 开关本群。"""
        group_id = self._group_id(event)
        parts = (event.message_str or "").split()
        action = parts[1].lower() if len(parts) > 1 else ""

        if action in {"enable", "on", "开", "开启"}:
            if not group_id:
                yield event.plain_result("这个命令要在群里使用。")
                return
            added = self.groups.add(group_id)
            yield event.plain_result(
                f"本群已启用（{group_id}）。发 5-9 位数字即可。" if added else f"本群本来就是启用的（{group_id}）。"
            )
            return

        if action in {"disable", "off", "关", "关闭"}:
            removed = self.groups.remove(group_id) if group_id else False
            yield event.plain_result("本群已关闭。" if removed else "本群本来就没启用。")
            return

        # 没带子命令：只给管理员看状态，不涉及任何内容
        try:
            _keys, key_source = resolve_keys(self.cfg)
        except ExportError as exc:
            key_source = f"未就绪（{exc}）"
        enabled = "是" if group_id in self._effective_whitelist() else "否"
        yield event.plain_result(
            f"openjm v{PLUGIN_VERSION}\n"
            f"本群是否启用：{enabled}\n"
            f"配置白名单：{len(self.cfg.group_whitelist)} 个群\n"
            f"运行期启用：{len(self.groups.all())} 个群\n"
            f"黑名单号：{len(self.cfg.jm_blacklist)} 个\n"
            f"重复窗口：{self.cfg.dedupe_days} 天\n"
            f"密钥来源：{key_source}"
        )

    async def terminate(self):
        """插件卸载/重载时收掉后台清理任务。"""
        for task in list(self._background):
            task.cancel()
        self._background.clear()

    # ------------------------------------------------------------------ 内部

    def _effective_whitelist(self) -> Set[str]:
        """配置白名单 ∪ 运行期 `/openjm enable` 的群。"""
        return set(self.cfg.group_whitelist) | self.groups.all()

    def _schedule_cleanup(self, work_dir: Path) -> None:
        """延迟清理：文件刚发出去，别立刻删。"""

        async def _later() -> None:
            try:
                await asyncio.sleep(CLEANUP_DELAY_SECONDS)
                await asyncio.to_thread(cleanup, work_dir)
            except asyncio.CancelledError:  # pragma: no cover
                raise
            except Exception as exc:  # pragma: no cover
                logger.debug(f"[openjm] 清理 {work_dir} 失败：{exc}")

        try:
            task = asyncio.create_task(_later())
        except RuntimeError:  # 没有事件循环（理论上不会发生）
            cleanup(work_dir)
            return
        self._background.add(task)
        task.add_done_callback(self._background.discard)

    async def _react(self, event: AstrMessageEvent, emoji_id: str) -> None:
        """给原消息贴表情。尽力而为：贴不上只记 debug，不影响主流程。"""
        emoji_id = (emoji_id or "").strip()
        if not emoji_id:
            return
        message_id = self._message_id(event)
        if message_id is None:
            return

        payload = {"message_id": message_id, "emoji_id": emoji_id}
        for client in self._api_clients(event):
            call_action = getattr(client, "call_action", None)
            if call_action is None:
                continue
            try:
                await call_action("set_msg_emoji_like", **payload)
                return
            except Exception as exc:
                logger.debug(f"[openjm] set_msg_emoji_like 失败（{type(client).__name__}）：{exc}")

    @staticmethod
    def _api_clients(event: AstrMessageEvent):
        """按兼容顺序给出可能支持 call_action 的客户端对象。"""
        bot = getattr(event, "bot", None)
        if bot is None:
            return []
        api = getattr(bot, "api", None)
        return [client for client in (api, bot) if client is not None]

    @staticmethod
    def _message_id(event: AstrMessageEvent):
        raw = getattr(getattr(event, "message_obj", None), "message_id", None)
        if raw is None or str(raw).strip() == "":
            return None
        text = str(raw).strip()
        return int(text) if text.isdigit() else text

    @staticmethod
    def _group_id(event: AstrMessageEvent) -> str:
        getter = getattr(event, "get_group_id", None)
        if callable(getter):
            value = getter()
            if value:
                return str(value).strip()
        return str(getattr(getattr(event, "message_obj", None), "group_id", "") or "").strip()
