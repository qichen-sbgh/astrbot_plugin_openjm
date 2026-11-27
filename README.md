# astrbot_plugin_openjm

AstrBot 插件：**群里发一个 JM 号，机器人把内容打包成 PDF、用 [openjm](https://github.com/qichen-sbgh/openjm) 加密成 `.jm`，只把文件发回群里。**

配套的阅读端是 [openjm-mobile](https://github.com/qichen-sbgh/openjm-mobile)：群里的人点开 `.jm` 就能在 App 里读，文件本身在 QQ 里是加密的、文件名是脱敏的。

## 它做什么

```text
群友：1234567
机器人：给这条消息贴一个表情（开始处理）
机器人：~~下载 → 图片合成 PDF → openjm 加密成 doc_20261128_a1b2c3d4.jm~~
机器人：只发这一个 .jm 文件（不带任何文字）
失败时：给原消息贴一个「失败」表情，不发任何东西
```

- **只发文件**：成功时消息里只有 `.jm` 附件，不附带标题、页数、来源——群里其他人看不出内容是什么
- **不重复**：同一个号成功发过之后，`dedupe_days`（默认 7）天内再发不会重复处理
- **白名单**：只有配置里的群才生效，其它群发数字没有任何反应
- **黑名单**：指定的号直接跳过

## 前置条件

| 依赖 | 说明 |
| --- | --- |
| AstrBot `>= 3.5`（推荐 v4） | 插件宿主 |
| NapCat（OneBot v11 协议端） | 贴表情与发文件都走 OneBot API |
| Python 3.9+ | 依赖 `jmcomic` / `pymupdf` / `openjm` |
| openjm 根密钥 | 用来加密 `.jm`；和阅读端 App 里内置的那把必须一致 |

> 贴表情用的是 `set_msg_emoji_like`，需要协议端支持（NapCat 支持）。发文件用的是 `Comp.File`，在 OneBot v11 适配器下会转成群文件上传。

## 安装

```bash
# 1) 装插件（AstrBot 插件目录下）
cd AstrBot/data/plugins
git clone https://github.com/qichen-sbgh/astrbot_plugin_openjm

# 2) 装依赖（用 AstrBot 所在环境的 python）
cd astrbot_plugin_openjm
pip install -r requirements.txt
```

然后在 AstrBot WebUI 的插件配置里填：

1. `group_whitelist`：允许使用的群号（**留空则完全不启用**）
2. `openjm_key_file`：根密钥 JSON 的路径，内容形如 `{"1": "<64 位 hex>"}`

密钥文件不要提交到任何仓库；本插件也支持用环境变量 `OPENJM_KEY_FILE` 指定。

## 配置项

| 配置 | 类型 | 默认 | 说明 |
| --- | --- | --- | --- |
| `group_whitelist` | list | `[]` | 启用的群号；**空 = 全都不启用**（安全默认） |
| `jm_blacklist` | list | `[]` | 不解析的号 |
| `dedupe_days` | int | `7` | 成功记录保留天数；0 = 每次都重新解析 |
| `openjm_key_file` | string | `""` | 根密钥 JSON 路径；留空读 `OPENJM_KEY_FILE` |
| `work_dir` | string | `""` | 临时目录；留空用插件数据目录下 `work/` |
| `jmcomic_option_file` | string | `""` | jmcomic 的 `option.yml`，需要 cookies / 代理时填 |
| `emoji_processing` | string | `"324"` | 开始处理时贴的表情 ID；留空不贴 |
| `emoji_failed` | string | `"5"` | 失败时贴的表情 ID；留空不贴 |
| `concurrency` | int | `2` | 同时处理的任务上限 |
| `max_images` | int | `0` | 单本最多打包多少张图；0 = 不限 |

### 表情 ID 怎么填

`set_msg_emoji_like` 的 `emoji_id` 是 QQ 小黄脸编号（例如 `324`）。可以先用 NapCat 的调试面板对任意消息调用一次，试出想要的表情编号再填进来；留空则完全不贴表情。

## 工作流程（实现细节）

1. 收到群消息 → 群白名单校验 → NFKC 归一化后匹配 `^[0-9]{5,9}$`（中文输入法的全角数字也能识别）
2. 黑名单校验 → 7 天成功记录校验（按 JM 号加进程内锁，防并发重复下载）
3. 贴「处理中」表情
4. `jmcomic` 下载图片到 `work_dir/<jm_id>/`，按章节顺序收集
5. `pymupdf` 把图片合成 PDF（一图一页，原图嵌入不重新编码）
6. `openjm` SDK 加密成 `.jm`，文件名由 SDK 脱敏成 `doc_日期_随机.jm`
7. 只把 `.jm` 发回群；成功后写入成功记录
8. 10 分钟后清理本次的图片与 PDF

## 已知限制

- **只做 PDF**：协议预留了扩展名，但阅读端 v1 只渲染 PDF
- **只做群聊**：私聊不处理
- **不重试**：下载失败只贴表情，不自动重试（用户重发即可）
- **不保证上传成功**：成功记录在文件交给 AstrBot 之后写入；如果协议端上传失败，这条号在窗口期内不会重试
- **需要能访问 JM 站点**：网络不通、需要登录（cookies 填 `jmcomic_option_file`）时会失败

## 开发

```bash
pip install -r requirements.txt
pip install pytest
python -m pytest -q
```

测试不依赖 AstrBot、也不联网：图片用 `pymupdf` 现造，加密链路用临时密钥跑通
「图片 → PDF → .jm → 解密回 PDF 校验哈希」。

```
core/            纯逻辑：配置归一化、入口规则、成功记录、下载、打包、加密
main.py          AstrBot 接线：事件、贴表情、发文件
_conf_schema.json  配置定义（WebUI 自动生成表单）
```

## 与 jm_cosmos 的关系

本插件的点子来自 [astrbot_plugin_jm_cosmos](https://github.com/GEMILUXVII/astrbot_plugin_jm_cosmos)，
但按"最小可用"重写：只保留「群里发号码 → 出 PDF → 加密成 `.jm`」这一条链路，
不做搜索、订阅、配额、ZIP 打包等功能。

## License

MIT
