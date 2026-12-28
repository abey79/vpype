from __future__ import annotations

from pathlib import Path

import pytest
from PIL import Image

import vpype as vp

from . import conftest

pytest_plugins = ["pytester"]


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


def test_image_similarity(assert_image_similarity, white_image):
    """A local defect must fail even when the full-image RMS is negligible."""
    image = white_image
    image.putpixel((12, 34), (239, 255, 255))
    assert_image_similarity(image)
    image.putpixel((12, 34), (179, 179, 255))
    with pytest.raises(pytest.fail.Exception, match=r"bad pixels: 1 .*x=12, y=34"):
        assert_image_similarity(image)
    assert_image_similarity(image, max_bad_pixels=1)

    with pytest.raises(pytest.fail.Exception, match=r"rms: 7\.0000"):
        assert_image_similarity(Image.new("RGB", image.size, (248, 248, 248)))


@pytest.mark.parametrize("threshold", [16, 24, 32])
def test_image_similarity_pixel_threshold(assert_image_similarity, white_image, threshold):
    options = {} if threshold == 16 else {"pixel_threshold": threshold}
    white_image.putpixel((0, 0), (255 - threshold, 255, 255))
    assert_image_similarity(white_image, **options)
    white_image.putpixel((0, 0), (255 - threshold - 1, 255, 255))
    with pytest.raises(pytest.fail.Exception, match="bad pixels: 1 "):
        assert_image_similarity(white_image, **options)


def test_image_similarity_bad_pixel_limit(assert_image_similarity, white_image):
    white_image.putpixel((0, 0), (0, 0, 0))
    white_image.putpixel((1, 0), (0, 0, 0))
    assert_image_similarity(white_image, max_bad_pixels=2)
    white_image.putpixel((2, 0), (0, 0, 0))
    with pytest.raises(pytest.fail.Exception, match="bad pixels: 3 "):
        assert_image_similarity(white_image, max_bad_pixels=2)


def test_image_similarity_size_mismatch(assert_image_similarity, white_image):
    with pytest.raises(AssertionError, match=r"actual \(128, 64\).*expected \(256, 256\)"):
        assert_image_similarity(white_image.crop((0, 0, 128, 64)))


@pytest.mark.parametrize(
    ("node_id", "outcome"),
    [
        ("test_viewer.py::test_viewer_engine_properties", {"skipped": 1}),
        ("test_conftest.py::test_image_similarity", {"passed": 1}),
    ],
)
def test_skip_image_similarity(pytester, node_id, outcome):
    result = pytester.runpytest("--skip-image-similarity", Path(__file__).parent / node_id)
    result.assert_outcomes(**outcome)
