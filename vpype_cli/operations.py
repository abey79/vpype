from __future__ import annotations

import logging
import math
import random
from typing import cast

import click
import numpy as np

import vpype as vp

from .cli import cli
from .decorators import global_processor, layer_processor
from .types import (
    AngleType,
    ChoiceType,
    IntegerType,
    LayerType,
    LengthType,
    PageSizeType,
    multiple_to_layer_ids,
)

__all__ = (
    "crop",
    "circlecrop",
    "filter_command",
    "interpolate",
    "layout",
    "linemerge",
    "lineshuffle",
    "linesimplify",
    "linesort",
    "multipass",
    "pagerotate",
    "pagesize",
    "reloop",
    "reverse",
    "roundcorners",
    "snap",
    "splitall",
    "splitdist",
    "trim",
)


@cli.command(group="Operations")
@click.argument("x", type=LengthType(), required=True)
@click.argument("y", type=LengthType(), required=True)
@click.argument("width", type=LengthType(), required=True)
@click.argument("height", type=LengthType(), required=True)
@layer_processor
def crop(lines: vp.LineCollection, x: float, y: float, width: float, height: float):
    """Crop the geometries.

    The crop area is defined by the (X, Y) top-left corner and the WIDTH and HEIGHT arguments.
    All arguments understand supported units.
    """

    lines.crop(x, y, x + width, y + height)
    return lines


@cli.command(group="Operations")
@click.argument("X", type=LengthType())
@click.argument("Y", type=LengthType())
@click.argument("R", type=LengthType())
@click.option(
    "-q",
    "--quantization",
    type=LengthType(),
    default="0.1mm",
    help="Quantization used for the circular area",
)
@layer_processor
def circlecrop(lines: vp.LineCollection, x: float, y: float, r: float, quantization: float):
    """Crop to a circular area."""

    lines.circle_crop(x, y, r, quantization)
    return lines


@cli.command(group="Operations")
@click.argument("margin_x", type=LengthType(), required=True)
@click.argument("margin_y", type=LengthType(), required=True)
@click.option(
    "-l",
    "--layer",
    type=LayerType(accept_multiple=True),
    default="all",
    help="Target layer(s).",
)
@global_processor
def trim(
    document: vp.Document, margin_x: float, margin_y: float, layer: int | list[int]
) -> vp.Document:
    """Trim the geometries by some margin.

    This command trims the geometries by the provided X and Y margins with respect to the
    current bounding box.

    By default, `trim` acts on all layers. If one or more layer IDs are provided with the
    `--layer` option, only these layers will be affected. In this case, the bounding box is
    that of the listed layers.
    """

    layer_ids = multiple_to_layer_ids(layer, document)
    bounds = document.bounds(layer_ids)

    if not bounds:
        return document

    min_x = bounds[0] + margin_x
    max_x = bounds[2] - margin_x
    min_y = bounds[1] + margin_y
    max_y = bounds[3] - margin_y
    if min_x > max_x:
        min_x = max_x = 0.5 * (min_x + max_x)
    if min_y > max_y:
        min_y = max_y = 0.5 * (min_y + max_y)

    for vid in layer_ids:
        lc = document[vid]
        lc.crop(min_x, min_y, max_x, max_y)

    return document


@cli.command(group="Operations")
@click.option(
    "-t",
    "--tolerance",
    type=LengthType(),
    default="0.05mm",
    help="Maximum distance between two line endings that should be merged.",
)
@click.option(
    "-f", "--no-flip", is_flag=True, help="Disable reversing stroke direction for merging."
)
@click.option(
    "--max-angle",
    type=AngleType(),
    help="Maximum turn angle between endpoint tangents, from 0 to 180 degrees.",
)
@layer_processor
def linemerge(
    lines: vp.LineCollection,
    tolerance: float,
    no_flip: bool = True,
    max_angle: float | None = None,
):
    """Merge lines whose endings and starts overlap or are very close.

    By default, `linemerge` considers both directions of a stroke and may reverse a stroke to
    continue a line. You can use the `--no-flip` option to disable this reversing behaviour and
    preserve the stroke direction from the input.

    By default, gaps of maximum 0.05mm are considered for merging. This can be controlled with
    the `--tolerance` option. If multiple endpoints are within tolerance, straight
    continuations are preferred; otherwise the closest endpoint is used.

    Use `--max-angle` to limit the turn between endpoint tangents (0 degrees means straight,
    180 degrees means a U-turn). This excludes joins with undefined tangents or turns above
    the limit. Smaller turns are preferred, but among allowed turns of up to 1 degree,
    the closest endpoint wins.

    For straight continuations, try `linemerge --max-angle 1` rather than 0 to allow for
    rounding in the input coordinates.
    """

    if max_angle is not None and not 0 <= max_angle <= 180:
        raise click.BadParameter("must be between 0 and 180 degrees", param_hint="--max-angle")
    lines.merge(
        tolerance=tolerance,
        flip=not no_flip,
        max_angle=None if max_angle is None else math.radians(max_angle),
    )
    return lines


@cli.command(group="Operations")
@click.option(
    "-f",
    "--no-flip",
    is_flag=True,
    help="Disable reversing stroke direction for optimization.",
)
@click.option(
    "-t",
    "--two-opt",
    is_flag=True,
    help="Use two-opt algorithm to perform additional distance minimization.",
)
@click.option(
    "-p",
    "--passes",
    type=IntegerType(),
    default=250,
    help="Number of passes the two-opt algorithm is permitted to take (default: 250)",
)
@layer_processor
def linesort(lines: vp.LineCollection, no_flip: bool, two_opt: bool, passes: int):
    """Sort lines to minimize the pen-up travel distance.

    This command reorders the paths within layers such as to minimize the total pen-up
    distance. By default, it will also invert the path direction if it can further optimize the
    pen-up distance. This behavior can be disabled using the `--no-flip` option.

    By default, a fast, greedy algorithm is used. Although it will dramatically reduce the
    pen-up distance in most situation, it trades execution speed for optimality. Further
    optimization using the two-opt algorithm can be enabled using the `--two-opt` option. Since
    this greatly increase processing time, this feature is mostly useful for special cases such
    as when the same design must be plotted multiple times.

    When using `--two-opt`, detailed progress indication are available in the debug output,
    which is enabled using the `-vv` global option:

        $ vpype -vv [...] linesort --two-opt [...]

    Note: to further optimize the plotting time, consider using `linemerge` before `linesort`.
    """
    if len(lines) < 2:
        return lines

    line_index = vp.LineIndex(lines[1:], reverse=not no_flip)
    new_lines = lines.clone([lines[0]])

    while len(line_index) > 0:
        # noinspection PyShadowingNames
        idx, reverse = line_index.find_nearest(new_lines[-1][-1])
        line = line_index.pop(idx)
        if line is not None:
            if reverse:
                line = np.flip(line)
            new_lines.append(line)

    original = lines.pen_up_length()
    replacement = new_lines.pen_up_length()
    if original[0] < replacement[0]:
        logging.info(
            f"optimize: could not improve pen-up distance {original} to {replacement}"
        )
        new_lines = lines
        replacement = original
    else:
        logging.info(
            f"optimize: reduced pen-up (distance, mean, median) from {original} to "
            f"{replacement}"
        )

    if two_opt:
        current_pass = 1
        min_value = -1e-10  # Do not swap on rounding error.
        length = len(new_lines)
        endpoints = np.zeros((length, 4), dtype="complex")
        # start, index, reverse-index, end
        for i in range(length):
            endpoints[i] = new_lines[i][0], i, ~i, new_lines[i][-1]
        indexes0 = np.arange(0, length - 1)
        indexes1 = indexes0 + 1

        # Reversing a range of lines also flips them, unless `--no-flip` is used. In that case,
        # the pen-up distances within the range change too, and each line is still entered by
        # its start (column 0) and left by its end (column -1).
        flip_axes = (0,) if no_flip else (0, 1)
        enter, leave = (0, -1) if no_flip else (-1, 0)

        def inner_delta(first_idx: int) -> np.ndarray:
            """Change of the pen-up distance within each range starting at `first_idx`."""
            if not no_flip:
                return np.zeros(length - first_idx)
            starts = endpoints[first_idx:, 0]
            ends = endpoints[first_idx:, -1]
            delta = np.abs(ends[1:] - starts[:-1]) - np.abs(ends[:-1] - starts[1:])
            return np.hstack([0, np.cumsum(delta)])

        # noinspection PyShadowingNames
        def log_progress(pos):
            # only compute progress if debug output is enable
            if logging.getLogger().level > logging.DEBUG:
                return
            starts = endpoints[indexes0, -1]
            ends = endpoints[indexes1, 0]
            dists = np.abs(starts - ends)
            dist_sum = dists.sum()
            logging.debug(
                f"optimize: pen-up distance is {dist_sum}. {100 * pos / length:.02f}% done "
                f"with pass {current_pass}/{passes}"
            )

        improved = True
        while improved:
            improved = False

            first = endpoints[0, leave]
            pen_ups = endpoints[indexes0, -1]
            pen_downs = endpoints[indexes1, 0]

            delta = np.abs(first - pen_downs) - np.abs(pen_ups - pen_downs)
            delta += inner_delta(0)[:-1]
            index = int(np.argmin(delta))
            if delta[index] < min_value:
                endpoints[: index + 1] = np.flip(
                    endpoints[: index + 1], flip_axes
                )  # top to bottom, and right to left flips.
                improved = True
                log_progress(1)
            for mid in range(1, length - 1):
                idxs = np.arange(mid, length - 1)

                mid_source = endpoints[mid - 1, -1]
                mid_dest = endpoints[mid, 0]
                pen_ups = endpoints[idxs, -1]
                pen_downs = endpoints[idxs + 1, 0]
                delta = (
                    np.abs(mid_source - endpoints[idxs, enter])
                    + np.abs(endpoints[mid, leave] - pen_downs)
                    - np.abs(pen_ups - pen_downs)
                    - np.abs(mid_source - mid_dest)
                    + inner_delta(mid)[:-1]
                )
                index = int(np.argmin(delta))
                if delta[index] < min_value:
                    endpoints[mid : mid + index + 1] = np.flip(
                        endpoints[mid : mid + index + 1], flip_axes
                    )
                    improved = True
                    log_progress(mid)

            last = endpoints[-1, enter]
            pen_ups = endpoints[indexes0, -1]
            pen_downs = endpoints[indexes1, 0]

            delta = np.abs(pen_ups - last) - np.abs(pen_ups - pen_downs)
            inner = inner_delta(0)
            delta += inner[-1] - inner[1:]
            index = int(np.argmin(delta))
            if delta[index] < min_value:
                endpoints[index + 1 :] = np.flip(
                    endpoints[index + 1 :], flip_axes
                )  # top to bottom, and right to left flips.
                improved = True
                log_progress(length)
            if current_pass >= passes:
                break
            current_pass += 1

        # Two-opt complete.
        order = endpoints[:, 1]
        reordered = list()
        for i in range(length):
            pos = int(order[i].real)
            if pos < 0:
                pos = ~pos
                new_lines.lines[pos] = np.flip(new_lines.lines[pos])
            reordered.append(new_lines.lines[pos])
        new_lines.lines.clear()
        new_lines.extend(reordered)
        logging.info(
            f"optimize: two-op further reduced pen-up (distance, mean, median) from "
            f"{replacement} to {new_lines.pen_up_length()}"
        )

    return new_lines


@cli.command(group="Operations")
@click.option(
    "-t",
    "--tolerance",
    type=LengthType(),
    default="0.05mm",
    help="Controls how far from the original geometry simplified points may lie.",
)
@layer_processor
def linesimplify(lines: vp.LineCollection, tolerance):
    """Reduce the number of segments in the geometries.

    The resulting geometries' points will be at a maximum distance from the original controlled
    by the `--tolerance` parameter (0.05mm by default).
    """
    if tolerance < 0:
        raise click.BadParameter("tolerance must not be negative")

    if len(lines) < 1:
        return lines

    # Note: preserve_topology must be False, otherwise non-simple (ie intersecting) MLS will
    # not be simplified (see https://github.com/Toblerity/Shapely/issues/911)
    mls = lines.as_mls().simplify(tolerance=tolerance, preserve_topology=False)
    new_lines = lines.clone(mls)

    logging.info(
        f"simplify: reduced segment count from {lines.segment_count()} to "
        f"{new_lines.segment_count()}"
    )

    return new_lines


@cli.command(group="Operations")
@click.option(
    "-m",
    "--max-length",
    type=LengthType(),
    default="1mm",
    show_default=True,
    help="Maximum length of the resulting segments.",
)
@layer_processor
def interpolate(lines: vp.LineCollection, max_length: float) -> vp.LineCollection:
    """Split paths into segments of at most a given length.

    Each segment longer than `--max-length` is divided into equal parts. The existing points
    are kept, so the shape of the paths does not change.
    """
    if max_length <= 0:
        raise click.BadParameter("maximum length must be greater than zero")

    return lines.clone(vp.interpolate(line, max_length) for line in lines)


@cli.command(group="Operations")
@layer_processor
def lineshuffle(lines: vp.LineCollection) -> vp.LineCollection:
    """Randomizes the line order within layer.

    This command may be useful for testing purposes or spreading out the area in which the pen
    is drawing over time, for example to let ink dry. It will almost always increase plotting
    time, sometimes considerably.
    """

    random.shuffle(lines.lines)
    return lines


@cli.command(group="Operations")
@click.option(
    "-t",
    "--tolerance",
    type=LengthType(),
    default="0.05mm",
    help="Controls how close the path beginning and end must be to consider it closed ("
    "default: 0.05mm).",
)
@layer_processor
def reloop(lines: vp.LineCollection, tolerance):
    """Randomize the seam location of closed paths.

    When plotted, closed path may exhibit a visible mark at the seam, i.e. the location where
    the pen begins and ends the stroke. This command randomizes the seam location in order to
    help reduce visual effect of this in plots with regular patterns.

    Paths are considered closed when their beginning and end points are closer than some
    tolerance, which can be set with the `--tolerance` option.
    """

    lines.reloop(tolerance=tolerance)
    return lines


@cli.command(group="Operations")
@click.option(
    "-n",
    "--count",
    type=IntegerType(),
    default=2,
    help="How many pass for each line (default: 2).",
)
@layer_processor
def multipass(lines: vp.LineCollection, count: int):
    """Add multiple passes to each line

    Each line is extended with a mirrored copy of itself, optionally multiple times. This is
    useful for pens that need several passes to ensure a good quality.
    """
    if count < 2:
        return lines

    new_lines = lines.clone()
    for line in lines:
        new_lines.append(
            np.hstack(
                [line] + [line[-2::-1] if i % 2 == 0 else line[1:] for i in range(count - 1)]
            )
        )

    return new_lines


@cli.command(group="Operations")
@layer_processor
def splitall(lines: vp.LineCollection) -> vp.LineCollection:
    """Split all paths into their constituent segments.

    This command may be used together with `linemerge` for cases such as densely-connected
    meshes where the latter cannot optimize well enough by itself. This command will
    filter out segments with identical end-points.

    Note that since some paths (especially curved ones) can be made of a large number of
    segments, this command may significantly increase the processing time of the pipeline.
    """

    new_lines = lines.clone()
    for line in lines:
        new_lines.extend(
            [line[i : i + 2] for i in range(len(line) - 1) if line[i] != line[i + 1]]
        )
    return new_lines


@cli.command(name="filter", group="Operations")
@click.option(
    "--min-length",
    "-m",
    type=LengthType(),
    help="keep lines whose length is no shorter than value",
)
@click.option(
    "--max-length",
    "-M",
    type=LengthType(),
    help="keep lines whose length is no greater than value",
)
@click.option("--closed", "-c", is_flag=True, help="keep closed lines")
@click.option("--not-closed", "-o", is_flag=True, help="reject closed lines")
@click.option(
    "--tolerance",
    "-t",
    type=LengthType(),
    default="0.05mm",
    help="tolerance used to determined if a line is closed or not (default: 0.05mm)",
)
@layer_processor
def filter_command(
    lines: vp.LineCollection,
    min_length: float | None,
    max_length: float | None,
    closed: bool,
    not_closed: bool,
    tolerance: float,
) -> vp.LineCollection:
    """Filter paths according to specified criterion.

    When an option is provided (e.g. `--min-length 10cm`) the corresponding criterion is
    applied and paths which do not respect the criterion (e.g. a 9cm-long path) are rejected.

    If multiple options are provided, paths will be kept only if they respect every
    corresponding criterion (i.e. logical AND operator).
    """
    keys = []
    if min_length is not None:
        keys.append(lambda line: vp.line_length(line) >= cast(float, min_length))
    if max_length is not None:
        keys.append(lambda line: vp.line_length(line) <= cast(float, max_length))
    if closed:
        keys.append(lambda line: vp.is_closed(line, tolerance))
    if not_closed:
        keys.append(lambda line: not vp.is_closed(line, tolerance))

    if keys:
        lines.filter(lambda line: vp.union(line, keys))
    else:
        logging.warning("filter: no criterion was provided, all geometries are preserved")

    return lines


def _normalize_page_size(
    page_size: tuple[float, float], landscape: bool
) -> tuple[float, float]:
    """Normalize page size to respect the orientation."""
    if (landscape and page_size[0] < page_size[1]) or (
        not landscape and page_size[0] > page_size[1]
    ):
        return page_size[::-1]
    else:
        return page_size


@cli.command(group="Operations")
@click.argument("size", type=PageSizeType(), required=True)
@click.option("-l", "--landscape", is_flag=True, default=False, help="Landscape orientation.")
@global_processor
def pagesize(document: vp.Document, size, landscape) -> vp.Document:
    """Change the current page size.

    The page size is set (or modified) by the `read` command and used by the `write` command by
    default. This command can be used to set it to an arbitrary value. See the `write` command
    help section for more information on valid size value (`vpype write --help`).

    Note: this command only changes the current page size and has no effect on the geometries.
    Use the `translate` and `scale` commands to change the position and/or the scale of the
    geometries.

    Examples:

        Set the page size to A4:

            vpype [...] pagesize a4 [...]

        Set the page size to landscape A4:

            vpype [...] pagesize --landscape a4 [...]

        Set the page size to 11x15in:

            vpype [...] pagesize 11inx15in [...]
    """

    document.page_size = _normalize_page_size(size, landscape)
    return document


LAYOUT_HELP = f"""Layout the geometries on the provided page size.

SIZE may be one of:

    {", ".join(vp.PAGE_SIZES.keys())}

Note that `tight` is special case, see below.

Alternatively, a custom size can be specified in the form of WIDTHxHEIGHT. WIDTH and
HEIGHT may include units. If only one has an unit, the other is assumed to have the
same unit. If none have units, both are assumed to be pixels by default. Here are some
examples:

\b
    layout 11x14in     # 11in by 14in
    layout 1024x768    # 1024px by 768px
    layout 13.5inx4cm  # 13.5in by 4cm

Portrait orientation is enforced, unless `--landscape` is used, in which case landscape
orientation is enforced.

By default, this command centers everything on the page. The horizontal and vertical
alignment can be adjusted using the `--align`, resp. `--valign` options.

Optionally, this command can scale the geometries to fit specified margins with the
`--fit-to-margins` option.

When SIZE is `tight`, the page size is set to fit the width and height of the existing
geometries. If `--fit-to-margins` is used, the page size is increased to accommodate the
margin. By construction, `--align` and `--valign` have no effect with `tight`.

By default, `layout` considers the bounding box of the existing geometries as the area to
fit on the page. Alternatively, the current page size can be used with the `--no-bbox` option.
Using `--no-bbox` without a page size set is an error.

On an empty pipeline, `layout` simply sets the page size to SIZE, unless `tight` is used. In
this case, `layout` has no effect at all.

Examples:

\b
    Fit the geometries to 3cm margins with top alignment (a generally
    pleasing arrangement for square designs on portrait-oriented pages):

        vpype read input.svg layout --fit-to-margins 3cm --valign top a4 write output.svg

    Set the page size to the geometries' boundary, with a 1cm margin:

        vpype read input.svg layout --fit-to-margins 3cm tight write output.svg
"""


# noinspection PyShadowingNames
@cli.command(group="Operations", help=LAYOUT_HELP)
@click.argument("size", type=PageSizeType(), required=True)
@click.option("-l", "--landscape", is_flag=True, default=False, help="Landscape orientation.")
@click.option(
    "-m",
    "--fit-to-margins",
    "margin",
    type=LengthType(),
    help="Fit the geometries to page size with the specified margin.",
)
@click.option(
    "-h",
    "--align",
    type=click.Choice(["left", "center", "right"]),
    default="center",
    help="Horizontal alignment",
)
@click.option(
    "-v",
    "--valign",
    type=click.Choice(["top", "center", "bottom"]),
    default="center",
    help="Vertical alignment",
)
@click.option(
    "-b",
    "--no-bbox",
    is_flag=True,
    default=False,
    help="Use existing page size instead of the geometry bounding box",
)
@global_processor
def layout(
    document: vp.Document,
    size: tuple[float, float],
    landscape: bool,
    margin: float | None,
    align: str,
    valign: str,
    no_bbox: bool,
) -> vp.Document:
    """Layout command"""

    size = _normalize_page_size(size, landscape)
    if no_bbox:
        page_size = document.page_size
        if page_size is None:
            raise click.BadParameter("no page size defined and --no-bbox used")
        bounds: tuple[float, float, float, float] | None = (
            0.0,
            0.0,
            page_size[0],
            page_size[1],
        )
    else:
        bounds = document.bounds()

    tight = size == vp.PAGE_SIZES["tight"]

    # handle empty geometry special cases
    if bounds is None:
        if not tight:
            document.page_size = size
        return document

    min_x, min_y, max_x, max_y = bounds
    width = max_x - min_x
    height = max_y - min_y

    # handle "tight" special case
    if tight:
        extra = 2 * (margin or 0.0)
        size = width + extra, height + extra

    document.page_size = size

    if margin is not None:
        document.translate(-min_x, -min_y)
        if tight:
            # computing the scale is numerically unstable for a tiny width or height
            scale = 1.0
        else:
            # a zero width or height fits any page
            scale = min(
                ((s - 2 * margin) / dim for s, dim in zip(size, (width, height)) if dim > 0),
                default=1.0,
            )
        document.scale(scale)
        min_x = min_y = 0.0
        width *= scale
        height *= scale
    else:
        margin = 0.0

    if align == "left":
        h_offset = margin - min_x
    elif align == "right":
        h_offset = size[0] - margin - width - min_x
    else:
        h_offset = margin + (size[0] - width - 2 * margin) / 2 - min_x

    if valign == "top":
        v_offset = margin - min_y
    elif valign == "bottom":
        v_offset = size[1] - margin - height - min_y
    else:
        v_offset = margin + (size[1] - height - 2 * margin) / 2 - min_y

    document.translate(h_offset, v_offset)
    return document


@cli.command(group="Operations")
@click.option(
    "--clockwise",
    "-cw",
    is_flag=True,
    help="Rotate clockwise instead of the default counter-clockwise",
)
@click.option(
    "--orientation",
    "-o",
    type=ChoiceType(["portrait", "landscape"]),
    help="Conditionally rotate only if the final orientation matches this option",
)
@global_processor
def pagerotate(document: vp.Document, clockwise: bool, orientation: str | None):
    """Rotate the page by 90 degrees.

    This command rotates the page by 90 degrees counter-clockwise. If the `--clockwise` option
    is passed, it rotates the page clockwise instead.  If the `--orientation` option is given
    a value of either 'portrait' or 'landscape', the page will only be rotated if the final
    orientation would match that choice.

    Note: if the page size is not defined, an error is printed and the page is not rotated.
    """
    page_size = document.page_size
    if page_size is None:
        logging.warning("pagerotate: page size is not defined, page not rotated")
        return document
    w, h = page_size

    # sanity checks
    if orientation is not None and orientation not in ["portrait", "landscape"]:
        logging.warning(
            f"pagerotate: orientation value '{orientation}' not one of 'portrait', 'landscape'"
        )
        return document

    # check orientation constraint, and do nothing if target orientation
    # won't match desired result
    if (orientation == "portrait" and h > w) or (orientation == "landscape" and w > h):
        logging.debug("pagerotate: page already in target orientation, page not rotated")
        return document

    if clockwise:
        document.rotate(math.pi / 2)
        document.translate(h, 0)
    else:
        document.rotate(-math.pi / 2)
        document.translate(0, w)

    document.page_size = h, w
    return document


@cli.command(group="Operations")
@click.argument("radius", type=LengthType(), required=True)
@click.option(
    "-a",
    "--angle",
    type=AngleType(),
    default="30",
    help="Only round corners where the path turns by more than this angle, where 0 is "
    "straight ahead and 180 is a U-turn (default: 30).",
)
@click.option(
    "-q",
    "--quantization",
    type=LengthType(),
    default="0.1mm",
    help="Maximum length of segments approximating the arcs (default: 0.1mm).",
)
@click.option(
    "-t",
    "--tolerance",
    type=LengthType(),
    default="0.05mm",
    help="Leave corners untouched if rounding them would make a smaller difference than this. "
    "Also the length under which steps between two corners are removed, and the maximum gap "
    "between both ends of a path for it to be considered closed (default: 0.05mm).",
)
@layer_processor
def roundcorners(
    lines: vp.LineCollection,
    radius: float,
    angle: float,
    quantization: float,
    tolerance: float,
) -> vp.LineCollection:
    """Round the corners of paths with a given RADIUS.

    The radius is reduced where there is not enough space, for example when corners are close
    to each other, and for corners sharper than 30° so as to not remove too much of their tip.
    U-turns are left untouched.

    Curves are made of many small segments. The `--angle` option controls which points are
    considered corners rather than being part of a curve.

    Only corners within a path are rounded. Use `linemerge` first if the lines are not joined.

    Examples:

        Round corners with a 1mm radius:

            vpype [...] linemerge roundcorners 1mm [...]

        Only round right angles and sharper corners:

            vpype [...] roundcorners --angle 80 1mm [...]
    """

    if radius <= 0:
        raise click.BadParameter("radius must be greater than zero")
    if not 0 <= angle <= 180:
        raise click.BadParameter("angle must be between 0 and 180 degrees")
    if quantization <= 0:
        raise click.BadParameter("quantization must be greater than zero")
    if tolerance < 0:
        raise click.BadParameter("tolerance must not be negative")

    return lines.clone(
        [
            vp.round_corners(
                line, radius, angle=angle, quantization=quantization, tolerance=tolerance
            )
            for line in lines
        ]
    )


@cli.command(group="Operations")
@click.argument("pitch", type=LengthType(), required=True)
@layer_processor
def snap(line_collection: vp.LineCollection, pitch: float) -> vp.LineCollection:
    """Snap all points to a grid with with a spacing of PITCH.

    This command moves every point of every paths to the nearest grid point. If sequential
    points of a segment end up on the same grid point, they are deduplicated. If the resulting
    path contains less than 2 points, it is discarded.

    Example:

        Snap all points to a grid of 3x3mm:

            vpype [...] snap 3mm [...]
    """

    if pitch <= 0:
        raise click.BadParameter("pitch must be greater than zero")

    line_collection.scale(1 / pitch)

    new_lines = line_collection.clone()
    for line in line_collection:
        new_line = np.round(line)
        idx = np.ones(len(new_line), dtype=bool)
        idx[1:] = new_line[1:] != new_line[:-1]
        if idx.sum() > 1:
            new_lines.append(np.round(new_line[idx]))

    new_lines.scale(pitch)
    return new_lines


@cli.command(group="Operations")
@click.option("-f", "--flip", is_flag=True, help="Also flip the path direction.")
@layer_processor
def reverse(line_collection: vp.LineCollection, flip: bool) -> vp.LineCollection:
    """Reverse order of lines.

    Reverse the order of lines within their respective layers. By default, individual lines are
    not modified (in particular, their trajectory is not inverted). Only the order in which
    they are drawn is reversed.

    If -f/--flip is passed, the direction of each line is also reversed.
    """

    line_collection.reverse()
    if flip:
        line_collection.flip_lines()

    return line_collection


@cli.command(group="Operations")
@click.argument("dist", type=LengthType(), required=True)
@click.option(
    "-l",
    "--layer",
    type=LayerType(accept_multiple=True),
    default="all",
    help="Target layer(s).",
)
@global_processor
def splitdist(
    document: vp.Document, dist: float, layer: int | list[int] | None
) -> vp.Document:
    """Split layers by drawing distance.

    Split each layer so that the cumulative length of its lines does not exceed DIST. The first
    lines are kept in the original layer and the remaining ones are spread to the next
    available layers. A single line longer than DIST is kept whole, in its own layer.

    This command works at the line level. A finer-grained result can be obtained at the segment
    level using the `splitall splitdist linemerge` sequence of commands.
    """
    new_doc = document.clone(keep_layers=True)
    layer_ids = multiple_to_layer_ids(layer, document)

    for layer_id, lines in document.layers.items():
        if layer_id not in layer_ids:
            new_doc.add(lines, layer_id)
            continue

        max_length = dist + 1e-6  # lines adding up to exactly `dist` may exceed it by rounding
        cumulative_length = 0.0
        split_layers = [lines.clone()]

        for line in lines:
            length = vp.line_length(line)
            if not split_layers[-1].is_empty() and cumulative_length + length > max_length:
                split_layers.append(lines.clone())
                cumulative_length = 0.0
            split_layers[-1].append(line)
            cumulative_length += length

        for i, split_lines in enumerate(split_layers):
            target_id = layer_id if i == 0 else new_doc.free_id()
            new_doc.add(split_lines, target_id, with_metadata=True)

    return new_doc
