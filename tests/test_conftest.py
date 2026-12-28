from __future__ import annotations

import pytest
from PIL import Image

import vpype as vp

from . import conftest


def test_make_line_collection(make_line_collection):
    lc = make_line_collection(with_metadata=False)
    assert lc.metadata == {}
    assert len(lc) > 0

    lc = make_line_collection(with_metadata=True)
    assert vp.METADATA_FIELD_NAME in lc.metadata
    assert isinstance(lc.metadata[vp.METADATA_FIELD_COLOR], vp.Color)
    assert isinstance(lc.metadata[vp.METADATA_FIELD_PEN_WIDTH], float)
    assert len(lc) > 0


def test_make_document(make_document):
    doc = make_document(layer_count=3)
    assert len(doc.layers) == 3
    assert doc.page_size is not None
    for lc in doc.layers.values():
        assert vp.METADATA_FIELD_NAME in lc.metadata
        assert isinstance(lc.metadata[vp.METADATA_FIELD_COLOR], vp.Color)
        assert isinstance(lc.metadata[vp.METADATA_FIELD_PEN_WIDTH], float)
        assert len(lc) > 0


@pytest.fixture
def white_image(monkeypatch, tmp_path, request):
    """An image which is also the reference of the test, with the comparison enabled."""
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(conftest, "REFERENCE_IMAGES_DIR", tmp_path)
    monkeypatch.setattr(request.config.option, "snapshots", True)
    monkeypatch.setattr(request.config.option, "store_ref_images", False)
    image = Image.new("RGB", (256, 256), "white")
    image.save(tmp_path / f"{request.node.name}.png")
    return image


def test_image_similarity_pixel_threshold(assert_image_similarity, white_image):
    white_image.putpixel((12, 34), (247, 255, 255))
    assert_image_similarity(white_image)
    white_image.putpixel((12, 34), (246, 255, 255))
    with pytest.raises(pytest.fail.Exception, match=r"1 pixels .* by up to 9 at \(x=12, y=34"):
        assert_image_similarity(white_image)


def test_image_similarity_size_mismatch(assert_image_similarity, white_image, tmp_path):
    with pytest.raises(
        pytest.fail.Exception, match=r"actual \(128, 64\).*expected \(256, 256\)"
    ):
        assert_image_similarity(white_image.crop((0, 0, 128, 64)))
    assert len(list(tmp_path.glob("test_report_img_sim/*/test_image.png"))) == 1


def test_image_similarity_missing_reference(
    assert_image_similarity, white_image, tmp_path, request
):
    name = f"{request.node.name}.png"
    (tmp_path / name).unlink()
    with pytest.raises(pytest.fail.Exception, match="reference image not found"):
        assert_image_similarity(white_image)
    assert not (tmp_path / name).exists()
    assert (tmp_path / "test_report_img_sim" / "baseline" / name).exists()


def test_image_similarity_store(assert_image_similarity, white_image, tmp_path, request):
    """Only references that do not match are written."""
    request.config.option.store_ref_images = True  # restored by white_image
    path = tmp_path / f"{request.node.name}.png"
    original = path.read_bytes()

    white_image.putpixel((12, 34), (247, 255, 255))
    assert_image_similarity(white_image)
    assert path.read_bytes() == original

    white_image.putpixel((12, 34), (0, 0, 0))
    with pytest.raises(pytest.skip.Exception, match="stored"):
        assert_image_similarity(white_image)
    with Image.open(path) as stored:
        assert stored.getpixel((12, 34)) == (0, 0, 0)


def test_image_similarity_not_compared(assert_image_similarity, white_image, request):
    request.config.option.snapshots = False  # restored by white_image
    with pytest.raises(pytest.skip.Exception, match="not compared"):
        assert_image_similarity(white_image)
