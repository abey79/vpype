from __future__ import annotations

import pytest
from PIL import Image, ImageChops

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
    monkeypatch.chdir(tmp_path)
    monkeypatch.setattr(conftest, "REFERENCE_IMAGES_DIR", tmp_path)
    image = Image.new("RGB", (256, 256), "white")
    test_id = conftest._image_test_id(request.node.name)
    image.save(tmp_path / f"{test_id}.png")
    return image


def test_image_similarity_pixel_threshold(assert_image_similarity, white_image):
    white_image.putpixel((12, 34), (239, 255, 255))
    assert_image_similarity(white_image, max_bad_pixels=0)
    white_image.putpixel((12, 34), (238, 255, 255))
    with pytest.raises(pytest.fail.Exception, match=r"bad pixels: 1 .*x=12, y=34"):
        assert_image_similarity(white_image, max_bad_pixels=0)


def test_image_similarity_bad_pixel_limit(assert_image_similarity, white_image):
    white_image.paste("lightgray", (0, 0, 20, 10))
    assert_image_similarity(white_image.copy(), max_bad_pixels=200)
    with pytest.raises(pytest.fail.Exception, match="bad pixels: 200 "):
        assert_image_similarity(white_image, max_bad_pixels=199)


def test_image_similarity_shifted_line(assert_image_similarity, white_image, tmp_path):
    """A line may be off by one pixel, but not by more, nor be missing."""
    blank = white_image.copy()
    white_image.paste("lightgray", (50, 0, 51, 256))
    white_image.save(tmp_path / "test_image_similarity_shifted_line.png")

    assert_image_similarity(ImageChops.offset(white_image, 1, 0), max_bad_pixels=0)
    for image in (ImageChops.offset(white_image, 2, 0), blank):
        with pytest.raises(pytest.fail.Exception, match="bad pixels: "):
            assert_image_similarity(image, max_bad_pixels=0)


def test_image_similarity_rms(assert_image_similarity, white_image):
    """A small difference over the whole image must fail even without any bad pixel."""
    with pytest.raises(pytest.fail.Exception, match=r"rms: 7\.0000 .*bad pixels: 0 "):
        assert_image_similarity(Image.new("RGB", white_image.size, (248, 248, 248)))


def test_image_similarity_size_mismatch(assert_image_similarity, white_image, tmp_path):
    with pytest.raises(
        pytest.fail.Exception, match=r"actual \(128, 64\).*expected \(256, 256\)"
    ):
        assert_image_similarity(white_image.crop((0, 0, 128, 64)))
    assert len(list(tmp_path.glob("test_report_img_sim/*/test_image.png"))) == 1
