"""Hidden debug commands to help testing."""

from __future__ import annotations

import json
from collections.abc import Iterable, Sequence
from typing import Any

import click
import numpy as np

import vpype as vp

from .cli import cli
from .decorators import global_processor

debug_data: list[dict[str, Any]] = []

__all__ = ("dbsample", "dbdump", "stat", "DebugData")


@cli.command(hidden=True)
@global_processor
def dbsample(document: vp.Document):
    """Show statistics on the current geometries in JSON format."""
    global debug_data

    data: dict[str, Any] = {}
    if document.is_empty():
        data["count"] = 0
    else:
        data["count"] = sum(len(lc) for lc in document.layers.values())
        data["layer_count"] = len(document.layers)
        data["length"] = document.length()
        data["pen_up_length"] = document.pen_up_length()
        data["bounds"] = document.bounds()
        data["layers"] = {
            layer_id: [vp.as_vector(line).tolist() for line in layer]
            for layer_id, layer in document.layers.items()
        }

    debug_data.append(data)
    return document


@cli.command(hidden=True)
@global_processor
def dbdump(document: vp.Document):
    global debug_data
    print(json.dumps(debug_data))
    debug_data = []
    return document


class DebugData:
    """Helper class to load"""

    @staticmethod
    def load(debug_output: str):
        """Create DebugData instance array from debug output
        :param debug_output:
        :return:
        """
        return [DebugData(data) for data in json.loads(debug_output)]

    def __init__(self, data: dict[str, Any]):
        self.count = data["count"]
        self.length = data.get("length", 0)
        self.pen_up_length = data.get("pen_up_length", 0)
        self.bounds = data.get("bounds", [0, 0, 0, 0])
        self.layers = data.get("layers", {})

        self.document = vp.Document()
        for vid, lines in self.layers.items():
            self.document[int(vid)] = vp.LineCollection(
                [np.array([x + 1j * y for x, y in line]) for line in lines]
            )

    def bounds_within(self, x: float, y: float, width: float, height: float) -> bool:
        """Test if coordinates are inside. If `x` and `y` are provided only, consider input as
        a point. If `width` and `height` are passed as well, consider input as rect.
        """
        if self.count == 0:
            return False

        def approx_check(a, b, lt):
            if lt:
                return a < b and not np.isclose(a, b)
            else:
                return a > b and not np.isclose(a, b)

        if (
            approx_check(self.bounds[0], x, True)
            or approx_check(self.bounds[1], y, True)
            or approx_check(self.bounds[2], x + width, False)
            or approx_check(self.bounds[3], y + height, False)
        ):
            return False

        return True

    def __eq__(self, other: object):
        if not isinstance(other, DebugData):
            return NotImplemented

        if self.count == 0:
            return other.count == 0

        return (
            np.all(np.isclose(np.array(self.bounds), np.array(other.bounds)))
            and self.length == other.length
        )

    def has_layer(self, lid: int) -> bool:
        return self.has_layers([lid])

    def has_layers(self, lids: Iterable[int]) -> bool:
        return all(str(lid) in self.layers for lid in lids)

    def has_layer_only(self, lid: int) -> bool:
        return self.has_layers_only([lid])

    def has_layers_only(self, lids: Sequence[int]) -> bool:
        return self.has_layers(lids) and len(self.layers.keys()) == len(lids)


def _format_length(value: float, unit: str) -> str:
    return vp.format_length(float(value), unit, full_precision=False)


def _format_coordinates(values: Iterable[float] | None, unit: str) -> str:
    """Format values with a common unit (the smallest one if `unit` is a unit system)."""
    if values is None:
        return "None"
    common_unit = vp.UNIT_SYSTEMS.get(unit, [unit])[0]
    return f"({', '.join(_format_length(v, common_unit) for v in values)})"


@cli.command(group="Output")
@click.option(
    "-u",
    "--unit",
    type=click.Choice([*vp.UNIT_SYSTEMS.keys(), *vp.UNITS.keys()], case_sensitive=False),
    default="metric",
    show_default=True,
    help="Unit or unit system to use for display.",
)
@global_processor
def stat(document: vp.Document, unit: str):
    """Print human-readable statistics on the current geometries.

    By default, metric units are used. Use `--unit` to choose another unit system (`metric` or
    `imperial`) or a specific unit (e.g. `px`).

    With a unit system, the unit of each length is chosen based on its value, while the page
    size and bounds are always in millimeters (`metric`) or inches (`imperial`).
    """

    print("========= Stats ========= ")
    print(f"Current page size: {_format_coordinates(document.page_size, unit)}")
    length_tot = 0.0
    pen_up_length_tot = 0.0
    for layer_id in sorted(document.layers.keys()):
        layer = document.layers[layer_id]
        length = layer.length()
        pen_up_length, pen_up_mean, pen_up_median = layer.pen_up_length()
        length_tot += length
        pen_up_length_tot += pen_up_length
        print(f"Layer {layer_id}")
        print(f"  Length: {_format_length(length, unit)}")
        print(f"  Pen-up length: {_format_length(pen_up_length, unit)}")
        print(f"  Total length: {_format_length(length + pen_up_length, unit)}")
        print(f"  Mean pen-up length: {_format_length(pen_up_mean, unit)}")
        print(f"  Median pen-up length: {_format_length(pen_up_median, unit)}")
        print(f"  Path count: {len(layer)}")
        print(f"  Segment count: {layer.segment_count()}")
        print(
            "  Mean segment length:",
            _format_length(length / layer.segment_count(), unit)
            if layer.segment_count()
            else "n/a",
        )
        print(f"  Bounds: {_format_coordinates(layer.bounds(), unit)}")
        print("  Properties:")
        for key, value in layer.metadata.items():
            print(f"    {key}: {value!r}")
    print("Totals")
    print(f"  Layer count: {len(document.layers)}")
    print(f"  Length: {_format_length(length_tot, unit)}")
    print(f"  Pen-up length: {_format_length(pen_up_length_tot, unit)}")
    print(f"  Total length: {_format_length(length_tot + pen_up_length_tot, unit)}")
    print(f"  Path count: {sum(len(layer) for layer in document.layers.values())}")
    print(f"  Segment count: {document.segment_count()}")
    print(
        "  Mean segment length:",
        _format_length(length_tot / document.segment_count(), unit)
        if document.segment_count()
        else "n/a",
    )
    print(f"  Bounds: {_format_coordinates(document.bounds(), unit)}")
    print("  Global properties:")
    for key, value in document.metadata.items():
        print(f"    {key}: {value!r}")
    print("========================= ")

    return document
