"""Draw the illustration of a changelog entry, from the output of two *vpype* pipelines.

The original is gray and the result is red. They are drawn side by side at the same scale, or
on top of each other with `--overlay`. See `changelog.d/README.md` for how to use the image.

Usage:
    python scripts/changelog_image.py card.png "rect 0 0 2cm 2cm" \\
        "rect 0 0 2cm 2cm roundcorners 5mm" --overlay
    python scripts/changelog_image.py card.png "line 0 0 2cm 0" \\
        "line 0 0 2cm 0 interpolate -m 4mm" --points
"""

from __future__ import annotations

import argparse
import sys
from pathlib import Path

import matplotlib
import numpy as np

import vpype_cli

matplotlib.use("Agg")

import matplotlib.pyplot as plt  # noqa: E402
from matplotlib.axes import Axes  # noqa: E402
from matplotlib.patches import FancyBboxPatch  # noqa: E402

# in displayed pixels: the image is three times larger, for high-resolution screens
WIDTH, HEIGHT = 300, 80
SCALE = 3
MARGIN = 12
ARROW_SPACE = 50

GRAY, RED, BLUE = "#b0b0b0", "#d62728", "#1f77b4"
LINE_COLORS = [RED, BLUE, "#2ca02c", "#ff7f0e"]


def run(pipeline: str) -> list[np.ndarray]:
    document = vpype_cli.execute(pipeline)
    lines = [line for layer in document.layers.values() for line in layer]
    if not lines:
        sys.exit(f"error: nothing to draw: {pipeline}")
    return lines


def draw(ax: Axes, lines: list[np.ndarray], color: str, args: argparse.Namespace) -> None:
    for i, line in enumerate(lines):
        if args.colors:
            color = LINE_COLORS[i % len(LINE_COLORS)]
        if np.all(line == line[0]):  # a dot
            ax.scatter(line[:1].real, line[:1].imag, s=11, color=color, lw=0, zorder=3)
            continue
        ax.plot(
            line.real,
            line.imag,
            color=GRAY if args.points else color,
            lw=1.6,
            solid_capstyle="round",
            solid_joinstyle="round",
        )
        if args.points:
            ax.scatter(line.real, line.imag, s=12, color=RED, lw=0, zorder=3)


def main() -> None:
    parser = argparse.ArgumentParser(description=(__doc__ or "").split("\n\n")[0])
    parser.add_argument("output", type=Path, help="PNG file to create")
    parser.add_argument("before", help="pipeline for the original, e.g. 'read before.svg'")
    parser.add_argument("after", help="pipeline for the result")
    parser.add_argument("--overlay", action="store_true", help="draw the result on the original")
    style = parser.add_mutually_exclusive_group()
    style.add_argument("--points", action="store_true", help="show the points of the paths")
    style.add_argument("--colors", action="store_true", help="use one color per line")
    args = parser.parse_args()

    before, after = run(args.before), run(args.after)
    points = np.concatenate(before + after)
    low = complex(points.real.min(), points.imag.min())
    size = complex(points.real.max(), points.imag.max()) - low

    panel_width = WIDTH - 2 * MARGIN
    if not args.overlay:
        panel_width = (panel_width - ARROW_SPACE) / 2
    scale = min(
        panel_width / size.real if size.real else np.inf,
        (HEIGHT - 2 * MARGIN) / size.imag if size.imag else np.inf,
    )
    if not np.isfinite(scale):
        sys.exit("error: the drawing has no size")

    def place(lines: list[np.ndarray], center_x: float) -> list[np.ndarray]:
        return [(ln - low - size / 2) * scale + complex(center_x, HEIGHT / 2) for ln in lines]

    fig = plt.figure(figsize=(WIDTH / 100, HEIGHT / 100), dpi=100 * SCALE)
    ax = fig.add_axes((0, 0, 1, 1))
    ax.set(xlim=(0, WIDTH), ylim=(HEIGHT, 0))
    ax.axis("off")
    # the white card keeps the drawing readable with GitHub's dark theme
    ax.add_patch(
        FancyBboxPatch(
            (3, 3),
            WIDTH - 6,
            HEIGHT - 6,
            boxstyle="round,pad=0,rounding_size=7",
            facecolor="white",
            edgecolor="#d0d7de",
            linewidth=0.6,
        )
    )
    if args.overlay:
        draw(ax, place(before, WIDTH / 2), GRAY, args)
        draw(ax, place(after, WIDTH / 2), RED, args)
    else:
        offset = (panel_width + ARROW_SPACE) / 2
        draw(ax, place(before, WIDTH / 2 - offset), GRAY, args)
        draw(ax, place(after, WIDTH / 2 + offset), RED, args)
        ax.annotate(
            "",
            (WIDTH / 2 + 11, HEIGHT / 2),
            (WIDTH / 2 - 11, HEIGHT / 2),
            arrowprops={"arrowstyle": "->", "color": "#57606a", "lw": 1},
        )
    fig.savefig(args.output, transparent=True)


if __name__ == "__main__":
    main()
