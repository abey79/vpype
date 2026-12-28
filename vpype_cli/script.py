from __future__ import annotations

import importlib.util

import click
import numpy as np

import vpype as vp

from .cli import cli
from .decorators import generator

__all__ = ("script",)


def _as_complex(line):
    """Convert a Nx2 array of real coordinates to complex, and return anything else as is."""
    if isinstance(line, np.ndarray) and np.isrealobj(line) and line.shape[1:] == (2,):
        return line[:, 0] + 1j * line[:, 1]
    return line


@cli.command(group="Input")
@click.argument("file", type=click.Path(exists=True, dir_okay=False))
@generator
def script(file) -> vp.LineCollection:
    """Call an external python script to generate geometries.

    The script must contain a `generate()` function which will be called without arguments. It
    must return the generated geometries in one of the following format:

        - Shapely's MultiLineString
        - Iterable of Nx2 numpy float array
        - Iterable of Nx1 numpy complex array (where the real and imag part corresponds to
          the x, resp. y coordinates)

    All coordinates are expected to be in SVG pixel units (1/96th of an inch).
    """

    try:
        spec = importlib.util.spec_from_file_location("<external>", file)
        if spec is None:
            raise FileNotFoundError(f"file {file} not found")
        module = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(module)  # type: ignore
        lines = module.generate()  # type: ignore
        if not hasattr(lines, "geom_type"):  # Shapely objects are not iterable
            lines = [_as_complex(line) for line in lines]
        return vp.LineCollection(lines)
    except Exception as exc:
        raise click.ClickException(
            f"the file path must point to a Python script containing a `generate()`"
            f"function ({str(exc)})"
        )
