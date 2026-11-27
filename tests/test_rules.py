"""入口规则的单元测试：什么算 JM 号、在哪个群才理。"""

from core.rules import Skip, decide, parse_jm_id


class TestParseJmId:
    def test_plain_number_in_range(self):
        assert parse_jm_id("1234567") == "1234567"

    def test_boundaries(self):
        assert parse_jm_id("12345") == "12345"  # 5 位
        assert parse_jm_id("123456789") == "123456789"  # 9 位

    def test_rejects_out_of_range(self):
        assert parse_jm_id("1234") is None  # 4 位
        assert parse_jm_id("1234567890") is None  # 10 位

    def test_rejects_non_pure_digits(self):
        assert parse_jm_id("jm123456") is None
        assert parse_jm_id("1234567 这个") is None
        assert parse_jm_id("") is None
        assert parse_jm_id(None) is None

    def test_normalizes_fullwidth_digits(self):
        # 中文输入法打出来的全角数字，NFKC 归一化后应能用
        assert parse_jm_id("１２３４５６") == "123456"

    def test_trims_surrounding_space(self):
        assert parse_jm_id("  123456  ") == "123456"


class TestDecide:
    WHITELIST = {"111", "222"}
    BLACKLIST = {"999999"}

    def test_group_not_whitelisted(self):
        skip, jm_id = decide(
            message_text="1234567",
            group_id="333",
            whitelist=self.WHITELIST,
            blacklist=self.BLACKLIST,
        )
        assert skip is Skip.GROUP_NOT_WHITELISTED
        assert jm_id is None

    def test_empty_whitelist_means_disabled(self):
        skip, _ = decide(message_text="1234567", group_id="111", whitelist=set(), blacklist=set())
        assert skip is Skip.GROUP_NOT_WHITELISTED

    def test_missing_group_id(self):
        skip, _ = decide(message_text="1234567", group_id=None, whitelist=self.WHITELIST, blacklist=set())
        assert skip is Skip.GROUP_NOT_WHITELISTED

    def test_not_a_jm_id(self):
        skip, _ = decide(message_text="今天吃啥", group_id="111", whitelist=self.WHITELIST, blacklist=set())
        assert skip is Skip.NOT_A_JM_ID

    def test_blacklisted(self):
        skip, jm_id = decide(message_text="999999", group_id="111", whitelist=self.WHITELIST, blacklist=self.BLACKLIST)
        assert skip is Skip.JM_BLACKLISTED
        assert jm_id == "999999"

    def test_proceed(self):
        skip, jm_id = decide(message_text="1234567", group_id="111", whitelist=self.WHITELIST, blacklist=self.BLACKLIST)
        assert skip is Skip.NONE
        assert not skip.should_skip
        assert jm_id == "1234567"
