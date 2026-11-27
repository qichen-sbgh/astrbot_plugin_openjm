"""把一组图片按顺序打成一个 PDF。

用 pymupdf（MuPDF）：直接把原图嵌进页面，不重新编码，画质无损、体积也最小。
一页一张图，页面尺寸 = 图片像素尺寸（按 72dpi 折算成 pt），阅读器会自己缩放到屏宽。
"""

from __future__ import annotations

from pathlib import Path
from typing import Sequence

SUPPORTED_SUFFIXES = {".jpg", ".jpeg", ".png", ".webp", ".bmp", ".gif"}


class PackError(RuntimeError):
    """打包失败（没有可用图片、PDF 写不出去等）。"""


def images_to_pdf(images: Sequence[Path], out_path: Path) -> Path:
    """按给定顺序合成 PDF；单张图坏掉就跳过，全坏才报错。"""
    import pymupdf  # 延迟导入：没装 pymupdf 时插件其余部分仍可加载

    usable = [Path(p) for p in images if Path(p).is_file() and Path(p).suffix.lower() in SUPPORTED_SUFFIXES]
    if not usable:
        raise PackError("没有可用的图片，无法生成 PDF")

    out_path = Path(out_path)
    out_path.parent.mkdir(parents=True, exist_ok=True)

    document = pymupdf.open()
    added = 0
    try:
        for image_path in usable:
            try:
                with pymupdf.open(str(image_path)) as image_doc:
                    rect = image_doc[0].rect
            except Exception:
                continue  # 单张坏图不影响整本
            page = document.new_page(width=rect.width, height=rect.height)
            try:
                page.insert_image(page.rect, filename=str(image_path))
            except Exception:
                document.delete_page(document.page_count - 1)
                continue
            added += 1

        if added == 0:
            raise PackError("所有图片都无法写入 PDF")

        document.save(str(out_path), garbage=3, deflate=True)
    finally:
        document.close()

    return out_path
