"""配置归一化的单元测试：WebUI 传来的值类型五花八门，这里负责收口。"""

from core.config import PluginConfig


def test_defaults_are_safe():
    cfg = PluginConfig.from_mapping({})
    assert cfg.group_whitelist == set()  # 空白名单 = 不启用，安全默认
    assert cfg.jm_blacklist == set()
    assert cfg.dedupe_days == 7
    assert cfg.concurrency == 2
    assert cfg.max_images == 0
    assert cfg.emoji_processing == "324"
    assert cfg.emoji_failed == "5"


def test_list_values_normalized_to_str_set():
    cfg = PluginConfig.from_mapping({"group_whitelist": [111, " 222 ", "", None], "jm_blacklist": ["999999"]})
    assert cfg.group_whitelist == {"111", "222"}
    assert cfg.jm_blacklist == {"999999"}


def test_single_value_accepted_as_one_item_list():
    cfg = PluginConfig.from_mapping({"group_whitelist": 333})
    assert cfg.group_whitelist == {"333"}


def test_ints_clamped_and_bad_values_fall_back():
    assert PluginConfig.from_mapping({"concurrency": 99}).concurrency == 8
    assert PluginConfig.from_mapping({"concurrency": 0}).concurrency == 1
    assert PluginConfig.from_mapping({"dedupe_days": -5}).dedupe_days == 0
    assert PluginConfig.from_mapping({"dedupe_days": "不是数字"}).dedupe_days == 7
    assert PluginConfig.from_mapping({"max_images": "100"}).max_images == 100


def test_empty_emoji_means_no_reaction():
    cfg = PluginConfig.from_mapping({"emoji_processing": "", "emoji_failed": "   "})
    assert cfg.emoji_processing == ""
    assert cfg.emoji_failed == ""


def test_paths_are_trimmed():
    cfg = PluginConfig.from_mapping({"openjm_key_file": "  C:/keys/keys.json  ", "work_dir": " /tmp/w "})
    assert cfg.openjm_key_file == "C:/keys/keys.json"
    assert cfg.work_dir == "/tmp/w"
