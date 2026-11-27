"""pipeline 的端到端测试：把"下载"换成假数据，验证 下载 → PDF → .jm → 清理 的编排。"""

from __future__ import annotations

import pymupdf
import pytest

from core.config import PluginConfig
from core.source import Album


@pytest.fixture()
def fake_images(tmp_path):
    source = pymupdf.open()
    for index in range(2):
        page = source.new_page(width=100, height=150)
        page.insert_text((10, 30), f"IMG {index + 1}", fontsize=12)
    src_pdf = tmp_path / "src.pdf"
    source.save(str(src_pdf))
    source.close()

    images = []
    for index in range(2):
        with pymupdf.open(str(src_pdf)) as doc:
            pix = doc[index].get_pixmap(dpi=72)
        path = tmp_path / f"{index + 1:02d}.png"
        pix.save(str(path))
        images.append(path)
    return images


@pytest.fixture()
def key_file(tmp_path):
    import json
    import secrets

    path = tmp_path / "keys.json"
    path.write_text(json.dumps({"1": secrets.token_hex(32)}), encoding="utf-8")
    return path


def test_build_export_returns_jm_and_cleans_up(monkeypatch, tmp_path, fake_images, key_file):
    import core.pipeline as pipeline

    monkeypatch.setattr(
        pipeline,
        "download_album",
        lambda jm_id, **kwargs: Album(album_id=str(jm_id), title="测试本子", images=fake_images),
    )

    cfg = PluginConfig.from_mapping(
        {"openjm_key_file": str(key_file), "work_dir": str(tmp_path / "work")}
    )
    result = pipeline.build_export("1234567", cfg, tmp_path / "data")

    assert result.jm_path.is_file()
    assert result.jm_path.suffix == ".jm"
    assert result.jm_path.name.startswith("doc_"), "文件名必须被 openjm 脱敏"
    assert result.album_title == "测试本子"

    pipeline.cleanup(result.work_dir)
    assert not result.work_dir.exists(), "清理应把工作目录整个删掉"


def test_build_export_fails_without_key(monkeypatch, tmp_path, fake_images):
    import core.pipeline as pipeline

    monkeypatch.setattr(
        pipeline,
        "download_album",
        lambda jm_id, **kwargs: Album(album_id=str(jm_id), title="x", images=fake_images),
    )
    monkeypatch.delenv("OPENJM_KEY_FILE", raising=False)

    cfg = PluginConfig.from_mapping({"openjm_key_file": "", "work_dir": str(tmp_path / "work")})
    with pytest.raises(pipeline.ExportError):
        pipeline.build_export("1234567", cfg, tmp_path / "data")


def test_build_export_fails_when_key_file_missing(tmp_path):
    from core.config import PluginConfig
    import core.pipeline as pipeline

    cfg = PluginConfig.from_mapping({"openjm_key_file": str(tmp_path / "nope.json")})
    with pytest.raises(pipeline.ExportError):
        pipeline.resolve_key_file(cfg)
