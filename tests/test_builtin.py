"""内置密钥与运行期启用群的单元测试。"""

from core.builtin_key import BUILTIN_KEY_HEX, BUILTIN_KEY_ID, builtin_keys
from core.groups import GroupStore


class TestBuiltinKey:
    def test_is_32_bytes_hex(self):
        assert len(BUILTIN_KEY_HEX) == 64
        int(BUILTIN_KEY_HEX, 16)  # 非 hex 会抛异常
        assert BUILTIN_KEY_ID == 1

    def test_returns_key_id_one(self):
        keys = builtin_keys()
        assert list(keys) == [1]
        assert len(keys[1]) == 32

    def test_openjm_can_use_it(self):
        from openjm import JMCrypto

        crypto = JMCrypto(builtin_keys())
        assert crypto is not None


class TestGroupStore:
    def test_add_is_idempotent(self, tmp_path):
        store = GroupStore(tmp_path / "groups.json")
        assert store.add("111")
        assert not store.add("111")
        assert store.all() == {"111"}

    def test_remove(self, tmp_path):
        store = GroupStore(tmp_path / "groups.json")
        store.add("111")
        assert store.remove("111")
        assert not store.remove("111")
        assert store.all() == set()

    def test_survives_new_instance(self, tmp_path):
        path = tmp_path / "groups.json"
        GroupStore(path).add("111")
        GroupStore(path).add("222")

        reopened = GroupStore(path)
        assert reopened.all() == {"111", "222"}
        assert "111" in reopened

    def test_blank_values_ignored(self, tmp_path):
        store = GroupStore(tmp_path / "groups.json")
        assert not store.add("  ")
        assert store.all() == set()

    def test_broken_json_degrades_to_empty(self, tmp_path):
        path = tmp_path / "groups.json"
        path.write_text("不是 JSON", encoding="utf-8")
        store = GroupStore(path)
        assert store.all() == set()
        assert store.add("111")
