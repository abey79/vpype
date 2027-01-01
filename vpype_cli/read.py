from __future__ import annotations

import logging
import math
import pathlib
import sys

import click

import vpype as vp

from .cli import cli
from .decorators import global_processor
from .types import FloatType, LayerType, LengthType, PageSizeType, PathType, single_to_layer_id

__all__ = ("read",)


@cli.command(group="Input")
@click.argument("file", type=PathType(dir_okay=False, allow_dash=True))
@click.option("-m", "--single-layer", is_flag=True, help="Single layer mode.")
@click.option(
    "-l",
    "--layer",
    type=LayerType(accept_new=True),
    help="Target layer or 'new' (single layer mode only).",
)
@click.option(
    "-a",
    "--attr",
    type=str,
    multiple=True,
    help="Attribute by which geometries should be grouped",
)
@click.option(
    "-q",
    "--quantization",
    type=LengthType(),
    default="0.1mm",
    help="Maximum length of segments approximating curved elements (default: 0.1mm).",
)
@click.option("--no-fail", is_flag=True, help="Do not fail is the target file doesn't exist.")
@click.option(
    "-s",
    "--simplify",
    is_flag=True,
    default=False,
    help="Apply simplification algorithm to curved elements.",
)
@click.option(
    "-p",
    "--parallel",
    is_flag=True,
    default=False,
    help="Enable multiprocessing for SVG conversion.",
)
@click.option(
    "-c",
    "--no-crop",
    is_flag=True,
    default=False,
    help="Do not crop the geometries to the SVG boundaries.",
)
@click.option(
    "-ds",
    "--display-size",
    type=PageSizeType(),
    help=(
        "Display size to use for SVG with width/height expressed as percentage or missing "
        "altogether (see `write` command for possible format)."
    ),
)
@click.option(
    "-dl",
    "--display-landscape",
    is_flag=True,
    default=False,
    help="Use landscape orientation for display size.",
)
@click.option(
    "--keep-points",
    is_flag=True,
    default=False,
    help="Keep zero-length paths (points) instead of discarding them.",
)
@click.option(
    "--ppi",
    type=FloatType(),
    default=vp.UNITS["in"],
    help="Source pixels per inch (default: 96), e.g. 72 for Adobe Illustrator.",
)
@global_processor
def read(
    document: vp.Document,
    file,
    single_layer: bool,
    layer: int | None,
    attr: list[str],
    quantization: float,
    no_fail: bool,
    simplify: bool,
    parallel: bool,
    no_crop: bool,
    display_size: tuple[float, float] | None,
    display_landscape: bool,
    keep_points: bool,
    ppi: float,
) -> vp.Document:
    """Extract geometries from an SVG file.

    FILE may be a file path or a dash (-) to read from the standard input instead.

    By default, the `read` command attempts to preserve the layer structure of the SVG. In this
    context, top-level groups (<g>) are each considered a layer. If any, all non-group,
    top-level SVG elements are imported into layer 1.

    The following logic is used to determine in which layer each SVG top-level group is
    imported:

        - If a `inkscape:label` attribute is present and contains digit characters, the first \
group of contiguous digits is used as target layer. If the resulting number is 0, layer 1 is \
used instead.

        - If the previous step fails, the same logic is applied to the `id` attribute.

        - If both previous steps fail, the target layer matches the top-level group's order \
of appearance.

    Alternatively, geometries may be sorted into layers based on their attributes, such as
    color or stroke width. This is enabled by using the `--attr` option with the attribute
    to be considered. Multiple `--attr` options may be passed with different attributes. In
    this case, layers will be created for each unique combination of the provided attributes.

    Using `--single-layer`, the `read` command operates in single-layer mode. In this mode,
    all geometries are in a single layer regardless of the group structure. The current target
    layer is used default and can be specified with the `--layer` option. If the `--layer`
    option is used, `--single-layer` is assumed even if not explicitly provided.

    This command only extracts path elements as well as primitives (rectangles, ellipses,
    lines, polylines, polygons). Other elements such as text and bitmap images are discarded,
    and so is all formatting.

    Hidden and fully transparent elements are discarded as well. Elements with neither stroke
    nor fill are kept.

    All curved primitives (e.g. bezier path, ellipses, etc.) are linearized and approximated by
    polylines. The quantization length controls the maximum length of individual segments.

    Optionally, a line simplification with tolerance set to quantization can be applied on the
    SVG's curved element (e.g. circles, ellipses, arcs, bezier curves, etc.). This is enabled
    with the `--simplify` flag. This process reduces significantly the number of segments used
    to approximate the curve while still guaranteeing an accurate conversion, but may increase
    the execution time of this command.

    The `--parallel` option enables multiprocessing for the SVG conversion. This is recommended
    ONLY when using `--simplify` on large SVG files with many curved elements.

    By default, the geometries are cropped to the SVG boundaries defined by its width and
    length attributes. The crop operation can be disabled with the `--no-crop` option.

    By default, zero-length paths (dots) are discarded. Pass `--keep-points` to preserve them
    as two-point lines with identical ends. Note that some commands still drop zero-length
    lines (for example `circlecrop`, `snap`, and `splitall`).

    In general, SVG boundaries are determined by the `width` and `height` of the top-level
    <svg> tag. However, some SVGs may have their width and/or height specified as percent
    value or even miss them altogether (in which case they are assumed to be set to 100%). In
    these cases, vpype attempts to use the `viewBox` attribute to determine the page size, or
    revert to a 1000x1000px default. The options `--display-size FORMAT` and
    `--display-landscape` can be used to specify a different format in such instances.

    SVGs are normally drawn at 96 pixels per inch, but some software uses another density, most
    notably Adobe Illustrator with 72. Use `--ppi 72` to import such files at the correct size.
    Lengths in points (pt) or picas (pc) are not supported with this option.

    When importing the SVG, the `read` commands attempts to extract the SVG attributes that
    are common to all paths within a layer. The "stroke", "stroke-width" and "inkscape:label"
    attributes are used to set the layer color, pen width and, respectively, name. The other
    attributes (e.g. "stroke-dasharray", etc.) are stored as layer properties with a `svg_`
    prefix. These properties are ignored by vpype but may be used by plug-ins. Also, the
    `write` command can optionally restore them in the exported SVG.

    Examples:

        Multi-layer SVG import:

            vpype read input_file.svg [...]

        Import SVG, sorting geometries by stroke color:

            vpype read --attr stroke input_file.svg [...]

        Import SVG, sorting geometries by stroke color and width:

            vpype read --attr stroke --attr stroke-width input_file.svg [...]

        Single-layer import:

            vpype read --single-layer input_file.svg [...]

        Single-layer import with target layer:

            vpype read --single-layer --layer 3 input_file.svg [...]

        Multi-layer import with specified quantization and line simplification enabled:

            vpype read --quantization 0.01mm --simplify input_file.svg [...]

        Multi-layer import with cropping disabled:

            vpype read --no-crop input_file.svg [...]
    """

    if not 0 < ppi < math.inf:
        raise click.BadParameter("must be a positive finite number", param_hint="--ppi")

    default_width = default_height = None
    if display_size is not None:
        default_width, default_height = display_size
        if display_landscape and default_width < default_height:
            default_width, default_height = default_height, default_width

    if file == "-":
        # binary, so that the XML parser uses the encoding declared by the SVG
        file = sys.stdin.buffer
        path: pathlib.Path | None = None
    elif not (path := pathlib.Path(file)).is_file():
        if no_fail:
            logging.debug("read: file doesn't exist, ignoring due to `--no-fail`")
            return document
        else:
            raise click.BadParameter(f"file {file!r} does not exist")

    if layer is not None and not single_layer:
        single_layer = True
        logging.debug("read: `--layer` provided, assuming single-layer mode")

    if single_layer:
        if len(attr) > 0:
            logging.warning("read: `--attr` is ignored in single-layer mode")

        lc, width, height = vp.read_svg(
            file,
            quantization=quantization,
            crop=not no_crop,
            simplify=simplify,
            parallel=parallel,
            default_width=default_width,
            default_height=default_height,
            keep_points=keep_points,
            ppi=ppi,
        )

        document.add(lc, single_to_layer_id(layer, document), with_metadata=True)
        document.extend_page_size((width, height))

        # vp_source is not set here, as it becomes a layer property
        if path:
            document.sources |= {path.absolute()}
    else:
        if len(attr) == 0:
            doc = vp.read_multilayer_svg(
                file,
                quantization=quantization,
                crop=not no_crop,
                simplify=simplify,
                parallel=parallel,
                default_width=default_width,
                default_height=default_height,
                keep_points=keep_points,
                ppi=ppi,
            )
        else:
            doc = vp.read_svg_by_attributes(
                file,
                attributes=attr,
                quantization=quantization,
                crop=not no_crop,
                simplify=simplify,
                parallel=parallel,
                default_width=default_width,
                default_height=default_height,
                keep_points=keep_points,
                ppi=ppi,
            )
        document.extend(doc)

    return document
