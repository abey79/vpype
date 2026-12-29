from __future__ import annotations

import contextlib
import difflib
import hashlib
import os
import pathlib
import random
import shutil
import string
import traceback
from collections.abc import Callable
from typing import Protocol
from xml.dom import minidom
from xml.etree import ElementTree

import numpy as np
import pytest
from click.testing import CliRunner
from PIL import Image, ImageChops

import vpype as vp


def random_line(length: int) -> np.ndarray:
    return np.random.rand(length) + 1j * np.random.rand(length)


@pytest.fixture
def runner():
    return CliRunner()


@pytest.fixture
def config_manager():
    return vp.ConfigManager()


@pytest.fixture(scope="session")
def config_file_factory(tmpdir_factory):
    def _make_config_file(text: str) -> str:
        path = os.path.join(tmpdir_factory.mktemp("config_file"), "config.toml")
        with open(path, "w") as fp:
            fp.write(text)
        return path

    return _make_config_file


class LineCollectionMaker(Protocol):
    def __call__(
        self, line_count: int | None = ..., with_metadata: bool = ...
    ) -> vp.LineCollection: ...


@pytest.fixture
def make_line_collection() -> LineCollectionMaker:
    def _make_line_collection(
        line_count: int | None = None, with_metadata: bool = True
    ) -> vp.LineCollection:
        if line_count is None:
            line_count = random.randint(1, 10)
        if with_metadata:
            metadata = {
                vp.METADATA_FIELD_COLOR: vp.Color(
                    random.randint(0, 255), random.randint(0, 255), random.randint(0, 255)
                ),
                vp.METADATA_FIELD_NAME: "".join(
                    random.choice(string.ascii_letters) for _ in range(10)
                ),
                vp.METADATA_FIELD_PEN_WIDTH: vp.convert_length(f"{random.random()}mm"),
            }
        else:
            metadata = {}

        lc = vp.LineCollection(metadata=metadata)
        for _ in range(line_count):
            lc.append(
                [
                    random.random() * 100 + random.random() * 100j
                    for _ in range(random.randint(2, 10))
                ]
            )
        return lc

    return _make_line_collection


class DocumentMaker(Protocol):
    def __call__(self, layer_count: int = ...) -> vp.Document: ...


@pytest.fixture
def make_document(make_line_collection) -> DocumentMaker:
    def _make_document(layer_count: int = 1) -> vp.Document:
        doc = vp.Document()
        doc.page_size = 1000.0 * random.random(), 1000.0 * random.random()
        for _ in range(layer_count):
            doc.add(make_line_collection(), with_metadata=True)
        return doc

    return _make_document


# IMAGE COMPARE SUPPORT
# ideally, this would be cleanly factored into a pytest plug-in akin to pytest-mpl

REFERENCE_IMAGES_DIR = (
    os.path.dirname(__file__) + os.path.sep + "data" + os.path.sep + "baseline"
)

# In any channel (0-255). Mesa's output varies by up to 6 between x86-64 and arm64.
MAX_PIXEL_DIFF = 8


def pytest_addoption(parser):
    parser.addoption(
        "--snapshots",
        action="store_true",
        help="Only run the tests using assert_image_similarity(), and compare their images to "
        "the references. Requires Mesa's software renderer: use `just snapshots`.",
    )

    parser.addoption(
        "--store-ref-images",
        action="store_true",
        help="Write the reference images that are missing or do not match (with --snapshots).",
    )

    parser.addoption(
        "--store-ref-svg",
        action="store_true",
        help="Write reference SVGs for reference_svg().",
    )


def pytest_configure(config):
    if not config.getoption("--snapshots"):
        if config.getoption("--store-ref-images"):
            raise pytest.UsageError(
                "--store-ref-images requires --snapshots: "
                "use `just snapshots --store-ref-images`"
            )
        return

    try:
        import glcontext
        import moderngl

        # EGL needs no display. Also, releasing an X11 context (when an earlier renderer is
        # garbage collected) deactivates the current one.
        glcontext.default_backend = lambda: glcontext.get_backend_by_name("egl")
        context = moderngl.create_context(standalone=True)
        renderer = context.info["GL_RENDERER"]
        context.release()
    except Exception as exc:
        raise pytest.UsageError(
            f"--snapshots cannot create an EGL context ({exc}): use `just snapshots`"
        ) from exc
    if "llvmpipe" not in renderer:
        raise pytest.UsageError(
            f"--snapshots requires Mesa's llvmpipe, not {renderer}: use `just snapshots`"
        )

    # images from an earlier run may be outdated
    shutil.rmtree(pathlib.Path.cwd() / "test_report_img_sim", ignore_errors=True)


@pytest.hookimpl(wrapper=True)
def pytest_runtest_makereport(item, call):
    report = yield
    # The traceback of a skipped test keeps its renderer alive until some later garbage
    # collection. Releasing an OpenGL context deactivates the current one on some platforms,
    # which would make an unrelated test fail.
    if report.skipped and call.excinfo and "requires_gl" in item.keywords:
        traceback.clear_frames(call.excinfo.tb)
    return report


def pytest_collection_modifyitems(config, items):
    if config.getoption("--snapshots"):
        selected = [item for item in items if "assert_image_similarity" in item.fixturenames]
        config.hook.pytest_deselected(items=[item for item in items if item not in selected])
        items[:] = selected


def _image_test_id(name: str) -> str:
    return name.replace("[", "-").replace("]", "-").replace("/", "_").rstrip("-")


def write_image_similarity_fail_report(
    image: Image.Image, reference_image: Image.Image | None, test_id: str, message: str
) -> None:
    report_dir = pathlib.Path.cwd() / "test_report_img_sim"

    # can be copied as is to the reference directory
    (report_dir / "baseline").mkdir(parents=True, exist_ok=True)
    image.save(report_dir / "baseline" / f"{test_id}.png")

    test_dir = report_dir / test_id
    test_dir.mkdir(exist_ok=True)
    image.save(test_dir / "test_image.png")
    if reference_image is not None:
        reference_image.save(test_dir / "reference_image.png")
        if image.size == reference_image.size:
            diff_img = ImageChops.difference(image, reference_image)
            diff_img.save(test_dir / "difference_image.png")
    (test_dir / "report.txt").write_text(f"Test ID: {test_id}\n{message}\n")


def _image_mismatch(img: Image.Image, ref_img: Image.Image | None) -> str | None:
    """Describe how an image differs from its reference, if it does."""
    if ref_img is None:
        return "reference image not found"
    if img.size != ref_img.size:
        return f"image size mismatch: actual {img.size}, expected {ref_img.size}"

    diff = np.asarray(ImageChops.difference(img, ref_img)).max(axis=-1)
    if diff.max() <= MAX_PIXEL_DIFF:
        return None
    row, column = np.unravel_index(diff.argmax(), diff.shape)
    return (
        f"{np.count_nonzero(diff > MAX_PIXEL_DIFF)} pixels differ by more than "
        f"{MAX_PIXEL_DIFF}, by up to {diff.max()} at (x={column}, y={row})"
    )


@pytest.fixture
def assert_image_similarity(request) -> Callable:
    """Compare an image to a saved reference, which every pixel must match (nearly) exactly.

    GPUs render differently, so this only happens with `--snapshots`, which requires a software
    renderer. Otherwise, the test is skipped once it has rendered its image.

    Use `just snapshots` to compare the images, and `just snapshots --store-ref-images` to save
    the references that are missing or do not match.
    """
    test_id = _image_test_id(request.node.name)

    def _assert_image_similarity(img: Image.Image) -> None:
        if not request.config.getoption("--snapshots"):
            pytest.skip("image rendered but not compared: use `just snapshots`")

        path = pathlib.Path(REFERENCE_IMAGES_DIR) / f"{test_id}.png"
        img = img.convert("RGB")
        ref_img = Image.open(path).convert("RGB") if path.exists() else None
        mismatch = _image_mismatch(img, ref_img)
        if mismatch is None:
            return

        if request.config.getoption("--store-ref-images"):
            img.save(path)
            pytest.skip(f"stored {path.name} ({mismatch})")

        write_image_similarity_fail_report(img, ref_img, test_id, mismatch)
        pytest.fail(f"{path.name}: {mismatch}")

    return _assert_image_similarity


def _read_svg_lines(path: pathlib.Path) -> list[str]:
    tree = ElementTree.parse(path)
    xml_str = ElementTree.tostring(tree.getroot())
    # ET.canonicalize doesn't exist on Python 3.7
    canon = ElementTree.canonicalize(xml_str, strip_text=True)  # type: ignore
    lines = minidom.parseString(canon).toprettyxml().splitlines()
    return [line for line in lines if "<dc:source" not in line and "<dc:date" not in line]


def _write_reference_svg_fail_report(
    ref_lines: list[str],
    test_lines: list[str],
    test_id: str,
) -> None:
    report_dir = pathlib.Path(__file__).parent.parent / "test_report_reference_svg" / test_id
    report_dir.mkdir(parents=True, exist_ok=True)
    (report_dir / "reference.svg").write_text("\n".join(ref_lines))
    (report_dir / "test.svg").write_text("\n".join(test_lines))


@pytest.fixture
def reference_svg(request, tmp_path) -> Callable:
    """Compare an SVG output to a saved reference.

    Use `--store-ref-svg` to save reference SVGs.

    Example::

        def test_ref_svg(reference_svg):
            with reference_svg() as path:
                export_svg_to(path)
    """

    store_ref_svg = request.config.getoption("--store-ref-svg")
    test_id = "refsvg_" + hashlib.md5(request.node.name.encode()).hexdigest() + ".svg"
    ref_path = pathlib.Path(REFERENCE_IMAGES_DIR) / test_id
    temp_file = tmp_path / test_id

    @contextlib.contextmanager
    def _reference_svg():
        nonlocal ref_path, temp_file, store_ref_svg

        yield temp_file

        if store_ref_svg:  # pragma: no cover
            ref_path.write_bytes(temp_file.read_bytes())
        else:
            if not ref_path.exists():  # pragma: no cover
                pytest.fail("reference SVG does not exist")

            temp_lines = _read_svg_lines(temp_file)
            ref_lines = _read_svg_lines(ref_path)

            if len(temp_lines) != len(ref_lines) or not all(
                a == b for a, b in zip(temp_lines, ref_lines)
            ):
                delta = difflib.unified_diff(
                    temp_lines,
                    ref_lines,
                    fromfile="<test result>",
                    tofile=str(ref_path.relative_to(pathlib.Path(REFERENCE_IMAGES_DIR))),
                    lineterm="",
                )

                _write_reference_svg_fail_report(ref_lines, temp_lines, request.node.name)

                pytest.fail("generated SVG does not match reference:\n" + "\n".join(delta))

    return _reference_svg
