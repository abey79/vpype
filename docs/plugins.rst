.. currentmodule:: vpype

.. _plugins:

========
Plug-ins
========

.. _plugins_why:

Why?
====

Thanks to the CLI library which underlies *vpype* (`Click <https://click.palletsprojects.com>`_), writing plug-ins is easy and makes it a compelling option for your next plotter project. Plug-ins directly benefit from *vpype*'s facilities, such as SVG export, line optimization and sorting, scaling and pagination, etc. Plug-ins also benefit from the Click-inherited facilities to easily create compelling CLI interfaces to parametrize your plug-in.

Here are a few existing plug-ins to illustrate the possibilities:

* `vpype-perspective <https://github.com/abey79/vpype-perspective>`__: put your art in perspective

  .. image:: https://raw.githubusercontent.com/abey79/vpype-perspective/main/examples/images/wobbley_cylinders_like_1_plotted.jpg
     :height: 400px
  .. image:: https://raw.githubusercontent.com/abey79/vpype-perspective/main/examples/images/boxes1_like_1_doubled_in_perspective.jpeg
     :height: 400px

* `vpype-gcode <https://github.com/plottertools/vpype-gcode>`__: flexible export to gcode or any other text-based format
* `vpype-embroidery <https://github.com/EmbroidePy/vpype-embroidery>`__: convert to/from common embroidery file formats
* `vpype-dxf <https://github.com/tatarize/vpype-dxf>`__: read from DXF
* `vpype-vectrace <https://github.com/tatarize/vpype-vectrace>`__: trace from bitmap images
* `vpype-ttf <https://github.com/johnbentcope/vpype-ttf>`__: create text outlines with TTF fonts
* `occult <https://github.com/LoicGoulefert/occult>`__: perform hidden line removal with closed geometry

  .. image:: https://raw.githubusercontent.com/LoicGoulefert/occult/master/img/example8.png
     :height: 400px

* `deduplicate <https://github.com/LoicGoulefert/deduplicate>`__: remove overlapping lines
* `deoverlap <https://github.com/piLeoni/deoverlap>`__: keep one stroke where several run side by side within a pen width and trim the rest
* `vpype-flow-imager <https://github.com/serycjon/vpype-flow-imager>`__: convert image to flow field line art

  .. image:: https://raw.githubusercontent.com/serycjon/vpype-flow-imager/master/examples/coffee.jpg
     :width: 300px
  .. image:: https://raw.githubusercontent.com/serycjon/vpype-flow-imager/master/examples/coffee_out.png
     :width: 300px

* `vpype-pixelart <https://github.com/abey79/vpype-pixelart>`__: easy pixel art plotting

  .. image:: https://i.redd.it/g1nv7tf20aw11.png
     :width: 400px

  .. image:: https://i.imgur.com/dAPqFGV.jpg
     :width: 400px

  (original art by Reddit user `u/\_NoMansDream <https://www.reddit.com/user/_NoMansDream/>`_)

- `hatched <https://github.com/abey79/hatched>`__: convert images to hatched patterns

  .. image:: https://i.imgur.com/QLlBpNU.png
     :width: 300px

  .. image:: https://i.imgur.com/fRIrPV2.jpg
     :width: 300px


.. _plugins_how:

How?
====

The easiest way to create a plug-in is to start from the `template <https://github.com/abey79/cookiecutter-vpype-plugin>`_ for *vpype* plug-ins. It provides a working command, tests, code quality checks, and a GitHub Actions workflow, all based on `uv <https://docs.astral.sh/uv/>`_. You can use it with a coding agent or manually.


.. _plugins_agent:

With a coding agent
-------------------

*vpype* provides a `skill <https://github.com/abey79/vpype/blob/master/skills/create-vpype-plugin/SKILL.md>`__ which guides coding agents from the idea to a GitHub repository. There is nothing to install: paste this prompt in your agent, and complete it with a description of your plug-in:

.. code-block:: text

  Read https://raw.githubusercontent.com/abey79/vpype/master/skills/create-vpype-plugin/SKILL.md
  and follow it to create a vpype plug-in which ...

If you create plug-ins regularly, you can install the skill with the `skills <https://skills.sh>`_ command-line tool instead (requires Node.js):

.. code-block:: bash

  npx skills add abey79/vpype --skill create-vpype-plugin

The generated project contains an ``AGENTS.md`` file, so agents also have the information they need when you work on your plug-in later.


.. _plugins_manual:

Manually
--------

.. highlight:: bash

First, :ref:`install uv <install>`. Then, create the project::

  $ uvx cookiecutter gh:abey79/cookiecutter-vpype-plugin

This asks a few questions and creates the project. The rest of this section assumes that it is named ``vpype-wobble`` and that its command is named ``wobble``. Install the project and its dependencies, including *vpype* itself, in a local virtual environment::

  $ cd vpype-wobble/
  $ uv sync

Your command is now available when running *vpype* from the project::

  $ uv run vpype wobble --help

Changes to the code are taken into account the next time you run *vpype*. Run the tests and the code quality checks with::

  $ uv run just check


Writing commands
----------------

A plug-in command is a Python function with a decorator which defines its type. For example, this :ref:`layer processor <fundamentals_layer_processors>` randomly moves the points of each line:

.. code-block:: python

  import click
  import numpy as np
  import vpype as vp
  import vpype_cli


  @vpype_cli.cli.command(group="Plugins")
  @click.option(
      "-a",
      "--amplitude",
      type=vpype_cli.LengthType(),
      default="0.5mm",
      help="Maximum displacement along each axis.",
  )
  @vpype_cli.layer_processor
  def wobble(lines: vp.LineCollection, amplitude: float) -> vp.LineCollection:
      """Add a hand-drawn wobble to lines."""
      new_lines = lines.clone()
      for line in lines:
          dx, dy = np.random.uniform(-amplitude, amplitude, (2, len(line)))
          new_lines.append(line + dx + 1j * dy)
      return new_lines

Lines are one-dimensional arrays of complex numbers, whose real and imaginary parts are the X and Y coordinates in :ref:`CSS pixels <fundamentals_units>`. :class:`vpype_cli.LengthType` converts lengths such as ``0.5mm`` to this unit. :meth:`LineCollection.clone` creates an empty collection with the same metadata, such as the layer's color and pen width.

This command only moves existing points, so a straight line, which has just two, remains straight. Use :ref:`cmd_interpolate` first to add intermediate points::

  $ uv run vpype line 0 0 10cm 0 interpolate -m 2mm wobble show

The available command types are:

* :func:`@vpype_cli.generator <vpype_cli.generator>`: creates new geometries, returned as a :class:`LineCollection` (see :ref:`fundamentals_generators`)
* :func:`@vpype_cli.layer_processor <vpype_cli.layer_processor>`: processes each layer independently (see :ref:`fundamentals_layer_processors`)
* :func:`@vpype_cli.global_processor <vpype_cli.global_processor>`: processes the whole :class:`Document` (see :ref:`fundamentals_global_processors`)
* :func:`@vpype_cli.block_processor <vpype_cli.block_processor>`: controls how the commands of a block are executed (see :ref:`fundamentals_blocks`)

*vpype* finds the command through an entry point, which the template declares in ``pyproject.toml``:

.. code-block:: toml

  [project.entry-points."vpype.plugins"]
  wobble = "vpype_wobble.wobble:wobble"

Check the :ref:`API reference <api>` for more information.


Sharing your plug-in
--------------------

Users can install your plug-in directly from GitHub: there is no need to publish it on PyPI. See :ref:`install_plugins` for the command.

To make your plug-in easier to find, add it to the `list <https://github.com/abey79/vpype#plug-ins>`_ in *vpype*'s README with a pull request.


.. _plugins_help:

Getting help
============

This being a rather young project, documentation may be missing and/or rough around the edges. The author is available for support on `Drawingbots <https://drawingbots.net>`_'s `Discord server <https://discordapp.com/invite/XHP3dBg>`_.
