"""成功记录的单元测试：TTL、跨实例持久化、原子写。"""

import json

from core.store import SuccessStore

DAY = 86400


def test_mark_then_recent(tmp_path):
    store = SuccessStore(tmp_path / "sent.json", ttl_days=7)
    assert not store.is_recent("1234567")

    store.mark("1234567", now=1_000_000)
    assert store.is_recent("1234567", now=1_000_000 + DAY)
    assert not store.is_recent("1234567", now=1_000_000 + 8 * DAY)


def test_survives_new_instance(tmp_path):
    path = tmp_path / "sent.json"
    SuccessStore(path, ttl_days=7).mark("1234567", now=1_000_000)

    reopened = SuccessStore(path, ttl_days=7)
    assert reopened.is_recent("1234567", now=1_000_000 + DAY)
    assert json.loads(path.read_text(encoding="utf-8"))["1234567"] == 1_000_000


def test_zero_ttl_never_dedupes(tmp_path):
    store = SuccessStore(tmp_path / "sent.json", ttl_days=0)
    store.mark("1234567", now=1_000_000)
    assert not store.is_recent("1234567", now=1_000_000)


def test_prune_drops_only_expired(tmp_path):
    path = tmp_path / "sent.json"
    store = SuccessStore(path, ttl_days=7)
    store.mark("111111", now=1_000_000)
    store.mark("222222", now=1_000_000 + 6 * DAY)

    removed = store.prune(now=1_000_000 + 7 * DAY)
    assert removed == 1
    assert not store.is_recent("111111", now=1_000_000 + 7 * DAY)
    assert store.is_recent("222222", now=1_000_000 + 7 * DAY)


def test_broken_json_degrades_to_empty(tmp_path):
    path = tmp_path / "sent.json"
    path.write_text("{ 这不是 JSON", encoding="utf-8")
    store = SuccessStore(path, ttl_days=7)
    assert not store.is_recent("1234567")
    store.mark("1234567", now=1_000_000)
    assert SuccessStore(path, ttl_days=7).is_recent("1234567", now=1_000_000)
