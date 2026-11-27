"""打包 + 加密的端到端测试：图片 → PDF → .jm，再用 openjm 校验能解回原 PDF。

不碰网络、不依赖 AstrBot：图片是本地用 pymupdf 现造的。
"""

from __future__ import annotations

import hashlib
import json
import secrets

import pymupdf
import pytest


@pytest.fixture()
def fake_images(tmp_path):
    """造 3 张带页号的图，模拟下载下来的章节页。"""
    source = pymupdf.open()
    for index in range(3):
        page = source.new_page(width=200, height=300)
        page.insert_text((20, 60), f"PAGE {index + 1}", fontsize=24)
    src_pdf = tmp_path / "src.pdf"
    source.save(str(src_pdf))
    source.close()

    images = []
    for index in range(3):
        with pymupdf.open(str(src_pdf)) as doc:
            pix = doc[index].get_pixmap(dpi=72)
        image_path = tmp_path / f"{index + 1:02d}.png"
        pix.save(str(image_path))
        images.append(image_path)
    return images


@pytest.fixture()
def key_file(tmp_path):
    """临时根密钥（key_id=1），只为测试；真实密钥不入库。"""
    path = tmp_path / "keys.json"
    path.write_text(json.dumps({"1": secrets.token_hex(32)}), encoding="utf-8")
    return path


def test_images_to_pdf_keeps_order_and_count(fake_images, tmp_path):
    from core.pack import images_to_pdf

    out = images_to_pdf(fake_images, tmp_path / "out.pdf")

    with pymupdf.open(str(out)) as doc:
        assert doc.page_count == 3
        # 每页尺寸应等于原图像素尺寸（按 72dpi 折算）
        assert round(doc[0].rect.width) == 200
        assert round(doc[0].rect.height) == 300


def test_images_to_pdf_skips_broken_image(fake_images, tmp_path):
    from core.pack import images_to_pdf

    broken = tmp_path / "broken.jpg"
    broken.write_bytes(b"not an image")

    out = images_to_pdf([*fake_images, broken], tmp_path / "out.pdf")

    with pymupdf.open(str(out)) as doc:
        assert doc.page_count == 3  # 坏图被跳过，不是整单失败


def test_images_to_pdf_rejects_empty_input(tmp_path):
    from core.pack import PackError, images_to_pdf

    with pytest.raises(PackError):
        images_to_pdf([tmp_path / "missing.jpg"], tmp_path / "out.pdf")


def test_pdf_encrypts_to_jm_and_verifies(fake_images, key_file, tmp_path):
    from core.pack import images_to_pdf
    from core.pipeline import encrypt_to_openjm

    pdf = images_to_pdf(fake_images, tmp_path / "book.pdf")
    keys = {1: bytes.fromhex(json.loads(key_file.read_text(encoding="utf-8"))["1"])}
    jm = encrypt_to_openjm(pdf, keys)

    assert jm.suffix == ".jm"
    assert jm.is_file()
    # 文件名必须脱敏：不含原文件名任何片段
    assert "book" not in jm.name.lower()

    from openjm import JMCrypto, load_root_keys

    crypto = JMCrypto(load_root_keys(str(key_file)))
    meta = crypto.verify_file(jm)
    assert meta["name"] == "book.pdf"
    assert meta["size"] == pdf.stat().st_size
    assert meta["ext"] == "pdf"

    out = tmp_path / "roundtrip.pdf"
    crypto.decrypt_file(jm, out)
    assert hashlib.sha256(out.read_bytes()).hexdigest() == hashlib.sha256(pdf.read_bytes()).hexdigest()
