.. _install:

============
Installation
============

This page explain how to install *vpype* for end-users. If you intend to develop on *vpype*, refer to the the :ref:`contributing` section.


.. note::

  The recommended Python version is 3.14, as it is the latest version *vpype* and all its dependencies are tested with. *vpype* requires Python 3.12 or later. Newer versions than the recommended one may work, but some dependencies (in particular those needed by the viewer) may not be readily available for them. This is why the commands on this page include ``--python 3.14``.

The recommended way to install *vpype* is with `uv`_, a fast Python package and project manager that can also manage Python installations and install standalone tools (similar to ``pipx``). With ``uv tool install``, you do not need to install Python yourself: ``uv`` will download a suitable pre-built Python interpreter automatically and isolate *vpype* in its own environment.


Installing uv
=============

Follow the `official uv installation instructions <https://docs.astral.sh/uv/getting-started/installation/>`_ for your platform. The most common commands are reproduced below for convenience, but please refer to the official documentation for the most up-to-date information.

.. highlight:: bash

On macOS and Linux::

  curl -LsSf https://astral.sh/uv/install.sh | sh

.. highlight:: powershell

On Windows (PowerShell)::

  powershell -ExecutionPolicy ByPass -c "irm https://astral.sh/uv/install.ps1 | iex"

After installing ``uv``, restart your terminal and confirm it is available::

  uv --version


Installing *vpype*
==================

.. highlight:: bash

Once ``uv`` is installed, use ``uv tool install`` to install *vpype*. The package name is ``vpype[all]`` (the ``[all]`` extra pulls in the viewer dependencies: matplotlib, PySide6, and ModernGL)::

  uv tool install --python 3.14 "vpype[all]"

The quotes are required by some shells.

If you previously installed *vpype* with ``pipx``, uninstall it first::

  pipx uninstall vpype


Verifying the installation
==========================

*vpype* should now be installed and ready to use. You may check that it is fully functional by checking its version or displaying some random lines::

  vpype --version
  vpype random show


.. _install_plugins:

Installing plug-ins
===================

:ref:`Plug-ins <plugins>` must be installed together with *vpype*, using the ``--with`` option::

  uv tool install --python 3.14 "vpype[all]" --with vpype-gcode --with hatched

Always list all the plug-ins you need, as the ones which are not listed are removed. This replaces the ``pipx inject`` command mentioned in the documentation of some plug-ins. To check which plug-ins are currently installed, use ``uv tool list --show-with``.

Plug-ins which are not published on PyPI can be installed from their repository::

  uv tool install --python 3.14 "vpype[all]" --with git+https://github.com/USER/PLUGIN


Raspberry Pi
============

Full installation including the viewer on the Raspberry Pi is no longer supported. Expert users may succeed with ``uv tool install --python 3.14 "vpype[all]"``. Also, the new viewer requires OpenGL 3.3, which the Raspberry Pi does not support. The classic viewer should work correctly::

  vpype [...] show --classic

Installing the CLI-only version described in the next section is easier and should be favored whenever possible.


CLI-only install
================

For special cases where the :ref:`cmd_show` is not needed and dependencies such as matplotlib, PySide6, or ModernGL are difficult to install, a CLI-only version of *vpype* can be installed using this command::

  uv tool install --python 3.14 vpype

Note the missing ``[all]`` compared the instructions above.


.. _pip: https://pip.pypa.io/en/stable
.. _uv: https://docs.astral.sh/uv/
.. _PyPI: https://pypi.org
.. _venv: https://docs.python.org/3/library/venv.html
