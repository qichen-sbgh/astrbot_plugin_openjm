# astrbot_plugin_openjm

AstrBot 插件：**群里发一个 JM 号，机器人把内容打包成 PDF、用 [openjm](https://github.com/qichen-sbgh/openjm) 加密成 `.jm`，只把文件发回群里。**

配套阅读端是 [openjm-mobile](https://github.com/qichen-sbgh/openjm-mobile)：群里的人点开 `.jm` 就能在 App 里读，文件本身在 QQ 里是加密的、文件名是脱敏的。

**装上就能用**：根密钥已内置（与正式版 App 同一把），进群发一条 `/openjm enable` 即可，不需要改任何配置文件。

## 它做什么

```text
群友：1234567
机器人：给这条消息贴一个表情（开始处理）
机器人：~~下载 → 图片合成 PDF → openjm 加密成 doc_20261128_a1b2c3d4.jm~~
机器人：只发这一个 .jm 文件（不带任何文字）
失败时：给原消息贴一个「失败」表情，不发任何东西
```

- **只发文件**：成功时消息里只有 `.jm` 附件，不附带标题、页数、来源
- **不重复**：同一个号成功发过之后，`dedupe_days`（默认 7）天内再发不会重复处理
- **按群开关**：没启用的群发数字没有任何反应；启用方式见下
- **黑名单**：指定的号直接跳过
- **只处理群聊**：私聊不管

## 安装

```bash
# 1) 装插件（AstrBot 插件目录下）
cd AstrBot/data/plugins
git clone https://github.com/qichen-sbgh/astrbot_plugin_openjm

# 2) 装依赖（用 AstrBot 所在环境的 python）
cd astrbot_plugin_openjm
pip install -r requirements.txt
```

重启 AstrBot，然后在目标群里让管理员发：

```text
/openjm enable      # 启用本群
/openjm disable     # 关闭本群
/openjm             # 查看状态（密钥来源、白名单数量、重复窗口）
```

启用后群里发 5-9 位纯数字就会触发，不需要再改配置。

## 前置条件

| 依赖 | 说明 |
| --- | --- |
| AstrBot `>= 3.5`（推荐 v4） | 插件宿主 |
| NapCat（OneBot v11 协议端） | 贴表情与发文件都走 OneBot API |
| Python 3.9+ | 依赖 `jmcomic` / `pymupdf` / `openjm` |
| 能访问 JM 站点 | 需要登录时填 `jmcomic_option_file`（cookies） |

> 贴表情用 `set_msg_emoji_like`（NapCat 支持）；发文件用 `Comp.File`，OneBot v11 适配器会转成群文件上传。

## 关于内置密钥

`.jm` 是对称加密：插件加密、App 解密，两端必须是同一把根密钥。App 里那把在打包时就焊死了，
所以插件要产出 App 能解开的文件，只能内置同一把。

它本来也不算什么秘密——正式包 `openjm-0.1.0.apk` 是公开发布的，钥匙就在 `assets/keys.json` 里，
`unzip` 一行命令就能拿到。项目在 `decisions.md` 里写明的安全边界是「躲群文件扫描与哈希指纹」，
不是对抗逆向。内置的代价因此可以接受，换来的是零配置。

想换成自己的钥匙：填 `openjm_key_file` 指向新密钥文件，同时**重新打包 App**（否则 App 解不开）。

## 配置项

| 配置 | 类型 | 默认 | 说明 |
| --- | --- | --- | --- |
| `group_whitelist` | list | `[]` | 额外预置的群号；平时用 `/openjm enable` 更省事 |
| `jm_blacklist` | list | `[]` | 不解析的号 |
| `dedupe_days` | int | `7` | 成功记录保留天数；0 = 每次都重新解析 |
| `openjm_key_file` | string | `""` | 覆盖内置密钥；留空即用内置 |
| `work_dir` | string | `""` | 临时目录；留空用插件数据目录下 `work/` |
| `jmcomic_option_file` | string | `""` | jmcomic 的 `option.yml`，需要 cookies / 代理时填 |
| `emoji_processing` | string | `"324"` | 开始处理时贴的表情 ID；留空不贴 |
| `emoji_failed` | string | `"5"` | 失败时贴的表情 ID；留空不贴 |
| `concurrency` | int | `2` | 同时处理的任务上限 |
| `max_images` | int | `0` | 单本最多打包多少张图；0 = 不限 |

### 表情 ID 怎么填

`set_msg_emoji_like` 的 `emoji_id` 是 QQ 小黄脸编号（例如 `324`）。用 NapCat 调试面板对任意消息试一次就能找到想要的编号；留空则完全不贴。

## 工作流程

1. 收到群消息 → 群是否启用（配置白名单 ∪ `/openjm enable`）→ NFKC 归一化后匹配 `^[0-9]{5,9}$`（中文输入法的全角数字也能识别）
2. 黑名单 → 7 天成功记录（按号加进程内锁，防并发重复下载）
3. 贴「处理中」表情
4. `jmcomic` 下载图片到 `work_dir/<jm_id>/`，按章节顺序收集
5. `pymupdf` 合成 PDF（一图一页，原图嵌入不重新编码）
6. `openjm` 加密成 `.jm`，文件名由 SDK 脱敏成 `doc_日期_随机.jm`
7. 只把 `.jm` 发回群；成功后写入成功记录
8. 10 分钟后清理图片与 PDF

## 已知限制

- **只做 PDF**：协议预留了扩展名，但阅读端 v1 只渲染 PDF
- **只做群聊**：私聊不处理
- **不重试**：下载失败只贴表情，用户重发即可
- **上传失败不会补偿**：成功记录在文件交给 AstrBot 之后写入，协议端上传失败时窗口期内不会重试
- **内置密钥等同公开**：见上一节；要更高强度只能自己换钥匙并重新打包 App

## 开发

```bash
pip install -r requirements.txt
pip install pytest
python -m pytest -q        # 39 例，不联网、不需要 AstrBot
```

测试覆盖入口规则、7 天记录、群开关、配置归一化，以及「图片 → PDF → .jm → 解密回 PDF 校验哈希」的完整加密链路
（图片用 `pymupdf` 现造，不依赖网络）。

```
core/              纯逻辑：配置归一化 / 入口规则 / 成功记录 / 群开关 / 下载 / 打包 / 加密 / 内置密钥
main.py            AstrBot 接线：事件、贴表情、发文件、/openjm 指令
_conf_schema.json  配置定义（WebUI 自动生成表单）
```

## 与其他仓库的关系

| 依赖 | 来源 | 说明 |
| --- | --- | --- |
| 协议语义 | [`openjm`](https://github.com/qichen-sbgh/openjm) 总仓 | 本仓**不实现协议**，只调用 SDK |
| 加密实现 | [`openjm-sdk`](https://github.com/qichen-sbgh/openjm-sdk)，pip 依赖并 pin 到 `sdk-v0.1.0` | 不复制 SDK 代码；上游改接口不会静默把插件带崩 |
| 阅读端 | [`openjm-mobile`](https://github.com/qichen-sbgh/openjm-mobile) | 发的 `.jm` 用它的 App 打开 |
| 根密钥 | 内置 `key_id=1`（与 App 同一把） | 见上文「关于内置密钥」 |

## 与 jm_cosmos 的关系

点子来自 [astrbot_plugin_jm_cosmos](https://github.com/GEMILUXVII/astrbot_plugin_jm_cosmos)，
但按"最小可用"重写：只保留「群里发号码 → 出 PDF → 加密成 `.jm`」这一条链路，
不做搜索、订阅、配额、ZIP 打包等功能。

## License

MIT
