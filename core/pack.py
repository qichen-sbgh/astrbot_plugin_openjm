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


def _load_via_pil(image_path: Path) -> tuple[bytes, float, float]:
    """pymupdf 不认识的格式（如 webp）用 Pillow 解码成 JPEG 字节流。"""
    from io import BytesIO

    from PIL import Image

    with Image.open(image_path) as im:
        im = im.convert("RGB")
        width, height = im.size
        buffer = BytesIO()
        im.save(buffer, format="JPEG", quality=92, optimize=True)
    return buffer.getvalue(), float(width), float(height)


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
            page = None
            try:
                with pymupdf.open(str(image_path)) as image_doc:
                    rect = image_doc[0].rect
                page = document.new_page(width=rect.width, height=rect.height)
                page.insert_image(page.rect, filename=str(image_path))
            except Exception:
                # 回退：webp 这类 MuPDF 不认识的格式，先用 Pillow 转 PNG 再嵌
                if page is not None:
                    document.delete_page(document.page_count - 1)
                    page = None
                try:
                    stream, width, height = _load_via_pil(image_path)
                    page = document.new_page(width=width, height=height)
                    page.insert_image(page.rect, stream=stream)
                except Exception:
                    if page is not None:
                        try:
                            document.delete_page(document.page_count - 1)
                        except Exception:
                            pass
                    continue  # 单张坏图不影响整本
            added += 1

        if added == 0:
            raise PackError("所有图片都无法写入 PDF")

        document.save(str(out_path), garbage=3, deflate=True)
    finally:
        document.close()

    return out_path
