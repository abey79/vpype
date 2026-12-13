from __future__ import annotations

import shutil

from PySide6.QtCore import QSettings
from PySide6.QtGui import QAction
from PySide6.QtWidgets import QApplication

from vpype_viewer import UnitType
from vpype_viewer.qtviewer import viewer


def test_reopen_viewer_after_changing_units(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication(["vpype", "-platform", "offscreen"])
    original = tmp_path / "legacy.ini"
    settings = QSettings(str(original), QSettings.Format.IniFormat)
    settings.setValue("viewer/unit_type", UnitType.IMPERIAL)
    settings.setValue("viewer/show_rulers", False)
    settings.sync()

    # Use fresh file names so Qt reads from disk instead of its in-memory cache.
    current = tmp_path / "viewer.ini"
    shutil.copyfile(original, current)
    monkeypatch.setattr(
        viewer, "QSettings", lambda: QSettings(str(current), QSettings.Format.IniFormat)
    )
    window = viewer.QtViewer()
    pixel = next(a for a in window.findChildren(QAction) if a.data() == UnitType.PIXELS)
    pixel.trigger()
    window._settings.sync()
    window.close()

    reopened = tmp_path / "reopened.ini"
    shutil.copyfile(current, reopened)
    current = reopened
    window = viewer.QtViewer()
    assert window._viewer_widget.engine.unit_type == UnitType.PIXELS
    assert window._settings.value("unit_type") == "PIXELS"
    assert window._settings.value("show_rulers", True, type=bool) is False
    window.close()
    app.processEvents()
