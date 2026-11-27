"""内置根密钥。

**这里为什么会有一把钥匙：**

.jm 的加密是对称的——插件加密、App 解密，两端必须是同一把根密钥。
App 里那把在打包时就焊死了（key_id=1），所以插件要产出 App 能解开的文件，
就只能用同一把。

而它本来就不算秘密：正式包 openjm-0.1.0.apk 是公开发布的，钥匙就在
ssets/keys.json 里，unzip 一下就能拿到。项目在 `decisions.md` 里也写明了
安全边界是「躲群文件扫描与哈希指纹」，不是对抗逆向分析。

所以这里直接内置，换来的是「装上就能用」：不用配密钥、不用放文件。
想换成自己的钥匙：在插件配置里填 openjm_key_file 指向新密钥文件即可覆盖这里
（但那样 App 也要重新打包，否则解不开）。
"""

from __future__ import annotations

from typing import Dict

#: 与 openjm-mobile 正式版 App 内置的一致，key_id = 1
BUILTIN_KEY_ID = 1
BUILTIN_KEY_HEX = "d02bd99423cb25facb3675e41410c6821fab025d3ec19bb992512a9f08dd0617"


def builtin_keys() -> Dict[int, bytes]:
    """返回 {key_id: 32 字节根密钥}，给 openjm 的 JMCrypto 直接用。"""
    return {BUILTIN_KEY_ID: bytes.fromhex(BUILTIN_KEY_HEX)}