from __future__ import annotations

import os

import numpy as np
import pytest
from PIL import Image

import vpype as vp
from vpype_cli import execute
from vpype_viewer import (
    DEFAULT_SCALE_SPEC,
    Engine,
    ImageRenderer,
    UnitType,
    ViewMode,
    render_image,
)
from vpype_viewer._painters import (
    LineCollectionFastColorfulPainter,
    LineCollectionFastPainter,
    LineCollectionPointsPainter,
    LineCollectionPreviewPainter,
)

from .utils import TEST_FILE_DIRECTORY

RENDER_KWARGS = [
    pytest.param({"view_mode": ViewMode.OUTLINE}, id="outline"),
    pytest.param({"view_mode": ViewMode.OUTLINE_COLORFUL}, id="outline_colorful"),
    pytest.param({"view_mode": ViewMode.PREVIEW}, id="preview"),
    pytest.param({"view_mode": ViewMode.OUTLINE, "show_points": True}, id="points"),
    pytest.param(
        {"view_mode": ViewMode.OUTLINE_COLORFUL, "show_points": True}, id="colorful_points"
    ),
    pytest.param({"view_mode": ViewMode.OUTLINE, "show_pen_up": True}, id="outline_pen_up"),
    pytest.param({"view_mode": ViewMode.PREVIEW, "show_pen_up": True}, id="preview_pen_up"),
    pytest.param(
        {"view_mode": ViewMode.PREVIEW, "default_pen_opacity": 0.3}, id="preview_transparent"
    ),
    pytest.param(
        {"view_mode": ViewMode.PREVIEW, "default_pen_width": 4.0}, id="preview_thick"
    ),
    pytest.param(
        {"view_mode": ViewMode.OUTLINE, "show_ruler": True, "unit_type": UnitType.PIXELS},
        id="outline_pixels",
    ),
    pytest.param(
        {"view_mode": ViewMode.OUTLINE, "show_ruler": True, "unit_type": UnitType.METRIC},
        id="outline_metric",
    ),
    pytest.param(
        {
            "view_mode": ViewMode.OUTLINE,
            "show_ruler": True,
            "unit_type": UnitType.IMPERIAL,
        },
        id="outline_imperial",
    ),
    pytest.param(
        {
            "view_mode": ViewMode.PREVIEW,
            "show_ruler": True,
            "unit_type": UnitType.IMPERIAL,
            "override_pen_width": True,
        },
        id="preview_imperial_override_pen_width",
    ),
    pytest.param(
        {
            "view_mode": ViewMode.PREVIEW,
            "show_ruler": True,
            "unit_type": UnitType.IMPERIAL,
            "override_pen_opacity": True,
        },
        id="preview_imperial_override_pen_opacity",
    ),
    pytest.param(
        {
            "view_mode": ViewMode.PREVIEW,
            "show_ruler": True,
            "unit_type": UnitType.IMPERIAL,
            "override_pen_opacity": True,
        },
        id="preview_imperial_override_pen_width_opacity",
    ),
]


@pytest.mark.parametrize(
    "painter",
    [
        LineCollectionFastPainter,
        LineCollectionFastColorfulPainter,
        LineCollectionPointsPainter,
        LineCollectionPreviewPainter,
    ],
)
def test_viewer_buffers_with_flipped_lines(painter):
    doc = execute("circle 20 20 10 line 5 5 10 15 reverse --flip")
    lines = doc[1]
    reference = vp.LineCollection([line.copy() for line in lines])

    buffers = painter._build_buffers(lines)
    expected = painter._build_buffers(reference)

    if isinstance(buffers, tuple):
        for buffer, expected_buffer in zip(buffers, expected):
            np.testing.assert_array_equal(buffer, expected_buffer)
    else:
        np.testing.assert_array_equal(buffers, expected)


@pytest.mark.requires_gl
@pytest.mark.parametrize("render_kwargs", RENDER_KWARGS)
def test_viewer_flipped_lines(render_kwargs):
    doc = execute("circle 20 20 10 line 5 5 10 15 reverse --flip")
    reference = vp.Document(vp.LineCollection([line.copy() for line in doc[1]]))

    image = np.asarray(render_image(doc, (256, 256), **render_kwargs))
    expected = np.asarray(render_image(reference, (256, 256), **render_kwargs))

    assert np.ptp(expected) > 0
    np.testing.assert_array_equal(image, expected)


@pytest.mark.requires_gl
def test_viewer_engine_properties():
    renderer = ImageRenderer((640, 480))

    doc = vp.Document()
    assert hasattr(renderer.engine, "document")
    renderer.engine.document = doc
    assert renderer.engine.document is doc

    assert hasattr(renderer.engine, "scale")
    renderer.engine.scale = 3.0
    assert renderer.engine.scale == 3.0

    assert hasattr(renderer.engine, "origin")
    renderer.engine.origin = (10.0, 20.0)
    assert renderer.engine.origin == (10.0, 20.0)

    assert hasattr(renderer.engine, "view_mode")
    renderer.engine.view_mode = ViewMode.OUTLINE_COLORFUL
    assert renderer.engine.view_mode == ViewMode.OUTLINE_COLORFUL

    assert hasattr(renderer.engine, "show_pen_up")
    renderer.engine.show_pen_up = True
    assert renderer.engine.show_pen_up

    assert hasattr(renderer.engine, "show_points")
    renderer.engine.show_points = True
    assert renderer.engine.show_points

    assert hasattr(renderer.engine, "default_pen_width")
    renderer.engine.default_pen_width = 0.5
    assert renderer.engine.default_pen_width == 0.5

    assert hasattr(renderer.engine, "default_pen_opacity")
    renderer.engine.default_pen_opacity = 0.5
    assert renderer.engine.default_pen_opacity == 0.5

    assert hasattr(renderer.engine, "debug")
    renderer.engine.debug = True
    assert renderer.engine.debug

    assert hasattr(renderer.engine, "unit_type")
    renderer.engine.unit_type = UnitType.IMPERIAL
    assert renderer.engine.unit_type == UnitType.IMPERIAL

    assert hasattr(renderer.engine, "pixel_factor")
    renderer.engine.pixel_factor = 2.0
    assert renderer.engine.pixel_factor == 2.0

    assert hasattr(renderer.engine, "show_rulers")
    renderer.engine.show_rulers = False
    assert not renderer.engine.show_rulers

    assert renderer.engine.scale_spec == DEFAULT_SCALE_SPEC

    renderer.engine.toggle_layer_visibility(10)
    assert not renderer.engine.layer_visible(10)


def _image_tolerances(file, render_kwargs, *, with_metadata=False):
    """Allow for driver variation in glyphs, dense outlines and SVG stroke edges.

    Simple previews without overlays have little edge noise: above 24 levels
    even a single pixel matters, e.g. the extra dot at a closed seam (#910).
    """
    if render_kwargs.get("show_ruler") or file == "issue_124/plotter.svg":
        max_bad_pixels = 2000
    elif render_kwargs["view_mode"] == ViewMode.OUTLINE_COLORFUL:
        max_bad_pixels = 750
    elif (
        render_kwargs["view_mode"] == ViewMode.PREVIEW
        and not render_kwargs.get("show_pen_up")
        and not with_metadata
    ):
        return {"pixel_threshold": 24}
    else:
        max_bad_pixels = 20
    return {"max_bad_pixels": max_bad_pixels, "pixel_threshold": 32 if with_metadata else 16}


@pytest.mark.requires_gl
@pytest.mark.parametrize(
    "file",
    [
        "misc/empty.svg",
        "misc/multilayer.svg",
        "issue_124/plotter.svg",
    ],
    ids=lambda s: os.path.splitext(s)[0],
)
@pytest.mark.parametrize("render_kwargs", RENDER_KWARGS)
def test_viewer(assert_image_similarity, file, render_kwargs):
    # Note: this test relies on lack of metadata
    doc = vp.read_multilayer_svg(str(TEST_FILE_DIRECTORY / file), 0.4)
    doc.clear_layer_metadata()

    assert_image_similarity(
        render_image(doc, (1024, 1024), **render_kwargs),
        **_image_tolerances(file, render_kwargs),
    )


@pytest.mark.requires_gl
@pytest.mark.parametrize(
    "file",
    [
        "misc/multilayer.svg",
        "misc/color_width_opacity.svg",
    ],
    ids=lambda s: os.path.splitext(s)[0],
)
@pytest.mark.parametrize("render_kwargs", RENDER_KWARGS)
def test_viewer_with_metadata(assert_image_similarity, file, render_kwargs):
    doc = vp.read_multilayer_svg(str(TEST_FILE_DIRECTORY / file), 0.4)

    assert_image_similarity(
        render_image(doc, (1024, 1024), **render_kwargs),
        **_image_tolerances(file, render_kwargs, with_metadata=True),
    )


@pytest.mark.requires_gl
@pytest.mark.parametrize("render_kwargs", RENDER_KWARGS)
def test_viewer_empty_layer(render_kwargs):
    doc = vp.Document()
    doc.add(vp.LineCollection(), 1)
    render_image(doc, (1024, 1024), **render_kwargs)


@pytest.mark.requires_gl
def test_viewer_preview_zero_length_line():
    empty_doc = vp.Document(page_size=(100.0, 100.0))
    dot_doc = vp.Document(page_size=(100.0, 100.0))
    dot_doc.add(vp.LineCollection([[50 + 50j, 50 + 50j]]), 1)

    kwargs = {
        "view_mode": ViewMode.PREVIEW,
        "default_pen_width": 10.0,
        "show_ruler": False,
    }
    empty_arr = np.asarray(render_image(empty_doc, (256, 256), **kwargs))
    dot_arr = np.asarray(render_image(dot_doc, (256, 256), **kwargs))
    assert np.all(empty_arr[128, 128, :3] == 255)
    assert np.any(dot_arr[128, 128, :3] < 255)


def _render_transparent_preview(lines) -> Image.Image:
    doc = vp.Document(page_size=(100.0, 100.0))
    doc.add(vp.LineCollection(lines), 1)
    return render_image(
        doc,
        (256, 256),
        view_mode=ViewMode.PREVIEW,
        default_pen_width=10.0,
        default_pen_opacity=0.3,
        show_ruler=False,
    )


@pytest.mark.requires_gl
def test_viewer_preview_dot_opacity():
    dot = _render_transparent_preview([[50 + 50j, 50 + 50j]])
    line = _render_transparent_preview([[20 + 50j, 80 + 50j]])
    assert dot.getpixel((128, 128)) == line.getpixel((128, 128))


PREVIEW_JOINS = [
    pytest.param([50 + 20j, 80 + 70j, 20 + 70j, 50 + 20j], id="closed"),
    pytest.param([20 + 70j, 50 + 20j, 50 + 20j, 80 + 70j], id="duplicate_point"),
]


@pytest.mark.requires_gl
@pytest.mark.parametrize("line", PREVIEW_JOINS)
def test_viewer_preview_no_dot_within_line(line):
    """Zero-length segments within a line must not be drawn on top of their neighbors."""
    joined = np.asarray(_render_transparent_preview([line]))
    overlap = np.asarray(
        _render_transparent_preview([[20 + 50j, 80 + 50j], [50 + 20j, 50 + 80j]])
    )
    # The join at (50, 20) projects to (128, 55). Overdraw can miss the center pixel.
    assert np.all(joined[54:57, 127:130] == overlap[128, 128])
    assert joined.min() == overlap.min()


@pytest.mark.requires_gl
@pytest.mark.parametrize(
    "line",
    [
        *PREVIEW_JOINS,
        pytest.param([20 + 70j, 50 + 20j, 80 + 70j], id="sharp_corner"),
        pytest.param([50 + 50j, 50 + 50j], id="dot"),
    ],
)
def test_viewer_preview_stroke(assert_image_similarity, line):
    assert_image_similarity(_render_transparent_preview([line]))


@pytest.mark.requires_gl
def test_viewer_zoom_scale(assert_image_similarity):
    # Note: this test relies on lack of metadata
    doc = vp.read_multilayer_svg(str(TEST_FILE_DIRECTORY / "issue_124/plotter.svg"), 0.4)
    doc.clear_layer_metadata()
    renderer = ImageRenderer((1024, 1024))
    renderer.engine.document = doc
    renderer.engine.fit_to_viewport()
    renderer.engine.show_rulers = False
    renderer.engine.zoom(2, 500, 500)
    renderer.engine.pan(160, 250)
    assert_image_similarity(renderer.render(), max_bad_pixels=250)


@pytest.mark.requires_gl
def test_viewer_scale_origin(assert_image_similarity):
    # Note: this test relies on lack of metadata
    doc = vp.read_multilayer_svg(str(TEST_FILE_DIRECTORY / "issue_124/plotter.svg"), 0.4)
    doc.clear_layer_metadata()

    assert_image_similarity(
        render_image(doc, view_mode=ViewMode.OUTLINE, origin=(600, 400), scale=4),
        max_bad_pixels=250,
    )


@pytest.mark.requires_gl
def test_viewer_debug(assert_image_similarity):
    # Note: this test relies on lack of metadata
    doc = vp.read_multilayer_svg(str(TEST_FILE_DIRECTORY / "issue_124/plotter.svg"), 0.4)
    doc.clear_layer_metadata()
    renderer = ImageRenderer((1024, 1024))
    renderer.engine.document = doc
    renderer.engine.origin = (600, 400)
    renderer.engine.scale = 8
    renderer.engine.view_mode = ViewMode.PREVIEW
    renderer.engine.debug = True
    renderer.engine.show_rulers = False
    assert_image_similarity(renderer.render(), max_bad_pixels=250)


def test_viewer_uninitialized():
    """An uninitialized engine should not crash"""
    engine = Engine()

    engine.scale = 3.0
    engine.origin = (10.0, 20.0)
    engine.view_mode = ViewMode.OUTLINE_COLORFUL
    engine.show_pen_up = True
    engine.show_points = True
    engine.default_pen_width = 0.5
    engine.pen_opacity = 0.5
    engine.debug = True
    engine.show_rulers = True
    engine.pixel_factor = 2.0
    engine.unit_type = UnitType.IMPERIAL

    engine.zoom(2, 10, 10)
    engine.pan(50, 40)
    engine.render()
    engine.viewport_to_model(30, 30)
    engine.toggle_layer_visibility(10)
    engine.fit_to_viewport()

    # ensure 100% coverage
    doc = vp.Document()
    engine.document = doc
    engine.fit_to_viewport()
