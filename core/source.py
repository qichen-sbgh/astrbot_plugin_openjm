"""从 JM 号下载本子图片（jmcomic）。

只用 jmcomic 的公开接口：`JmOption` + `JmDownloader`。
下载目录由本插件指定（`work_dir`），下载完成后把图片路径按「章节 → 页码」顺序交出去。
"""

from __future__ import annotations

from dataclasses import dataclass, field
from pathlib import Path
from typing import List


class SourceError(RuntimeError):
    """下载失败：没装依赖、JM 号无效、网络/权限问题等。"""


@dataclass
class Album:
    album_id: str
    title: str
    images: List[Path] = field(default_factory=list)


def download_album(
    jm_id: str,
    *,
    option_file: str = "",
    work_dir: Path,
    max_images: int = 0,
) -> Album:
    try:
        import jmcomic
    except ImportError as exc:  # pragma: no cover - 只在缺少依赖时触发
        raise SourceError("缺少 jmcomic 依赖，请 `pip install jmcomic`") from exc

    work_dir = Path(work_dir)
    work_dir.mkdir(parents=True, exist_ok=True)

    option = jmcomic.JmOption.from_file(option_file) if option_file else jmcomic.JmOption.default()
    option.dir_rule.base_dir = str(work_dir)

    collected: List[tuple[int, Path]] = []

    class _CollectingDownloader(jmcomic.JmDownloader):
        """按章节顺序记录每张图的落盘路径。"""

        def __init__(self, jm_option):
            super().__init__(jm_option)
            self._photo_orders: List[object] = []
            self._detail = None

        def before_photo(self, photo):
            super().before_photo(photo)
            self._photo_orders.append(photo)

        def after_image(self, image, img_save_path):
            super().after_image(image, img_save_path)
            collected.append((len(self._photo_orders) - 1, Path(img_save_path)))

        def after_album(self, album):
            super().after_album(album)
            self._detail = album

    downloader = _CollectingDownloader(option)
    parsed_id = jmcomic.JmcomicText.parse_to_jm_id(str(jm_id))
    detail = downloader.download_album(parsed_id)

    # 同一章节内按文件名排序（jmcomic 命名为 00001.jpg 这类，天然有序）
    collected.sort(key=lambda item: (item[0], item[1].name))
    if max_images > 0:
        collected = collected[:max_images]

    images = [path for _, path in collected if path.is_file()]
    if not images:
        raise SourceError("没有下载到任何图片（JM 号无效、需要登录，或章节为空）")

    title = str(getattr(detail, "title", "") or getattr(detail, "name", "") or parsed_id)
    return Album(album_id=parsed_id, title=title, images=images)
