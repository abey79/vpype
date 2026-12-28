from __future__ import annotations

import shutil

from PySide6.QtCore import QSettings
from PySide6.QtGui import QAction, QColor, QPageSize, QPalette
from PySide6.QtWidgets import QApplication, QLabel, QStatusBar, QToolBar, QToolButton

import vpype as vp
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


def test_viewer_page_size_status(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication(["vpype", "-platform", "offscreen"])
    monkeypatch.setattr(
        viewer,
        "QSettings",
        lambda: QSettings(str(tmp_path / "viewer.ini"), QSettings.Format.IniFormat),
    )
    window = viewer.QtViewer(vp.Document(page_size=vp.PAGE_SIZES["a4"]))
    status = window.findChild(QStatusBar)
    assert status is not None
    assert window.layout().indexOf(status) >= 0
    assert status.currentMessage() == "Page: 210mm × 297mm (A4)"

    # Switching documents and orientation updates the actual widget.
    window.set_document(vp.Document(page_size=vp.PAGE_SIZES["a4"][::-1]))
    assert status.currentMessage() == "Page: 297mm × 210mm (A4)"

    # Qt's fuzzy matching also recognizes truncated SVG dimensions in either orientation.
    window.set_document(vp.Document(page_size=(793, 1122)))
    assert status.currentMessage() == "Page: 209.815mm × 296.862mm (A4)"
    window.set_document(vp.Document(page_size=(1122, 793)))
    assert status.currentMessage() == "Page: 296.862mm × 209.815mm (A4)"
    width, height = vp.PAGE_SIZES["a4"]
    window.set_document(vp.Document(page_size=(width + 50, height)))
    assert not status.currentMessage().endswith(" (A4)")

    # Units follow the existing toolbar menu and refresh without switching documents.
    window.set_document(vp.Document(page_size=vp.PAGE_SIZES["letter"]))
    imperial = next(a for a in window.findChildren(QAction) if a.data() == UnitType.IMPERIAL)
    imperial.trigger()
    letter_name = QPageSize.name(QPageSize.PageSizeId.Letter)
    assert status.currentMessage() == f"Page: 8.5in × 11in ({letter_name})"
    pixel = next(a for a in window.findChildren(QAction) if a.data() == UnitType.PIXELS)
    pixel.trigger()
    assert status.currentMessage() == f"Page: 816px × 1056px ({letter_name})"

    # Custom sizes show dimensions without a misleading inferred format.
    window.set_document(vp.Document(page_size=(100, 200)))
    assert status.currentMessage() == "Page: 100px × 200px"
    window.set_document(vp.Document(page_size=vp.PAGE_SIZES["tight"]))
    assert status.currentMessage() == "Page: 0px × 0px"

    for document in (vp.Document(), None):
        window.set_document(document)
        assert status.currentMessage() == ""
    metric = next(a for a in window.findChildren(QAction) if a.data() == UnitType.METRIC)
    metric.trigger()
    assert status.currentMessage() == ""

    window.close()
    app.processEvents()


def test_viewer_follows_theme_change(tmp_path, monkeypatch):
    app = QApplication.instance() or QApplication(["vpype", "-platform", "offscreen"])
    monkeypatch.setattr(
        viewer,
        "QSettings",
        lambda: QSettings(str(tmp_path / "viewer.ini"), QSettings.Format.IniFormat),
    )
    original_palette = app.palette()
    light, dark = QPalette(QColor("#ececec")), QPalette(QColor("#323232"))
    # `load_icon()` relies on this role
    light.setColor(QPalette.ColorRole.Base, QColor("white"))
    dark.setColor(QPalette.ColorRole.Base, QColor("black"))

    try:
        app.setPalette(light)
        window = viewer.QtViewer()
        side_widget = QLabel("side")
        window.add_side_widget(side_widget)
        window._viewer_widget.hide()  # OpenGL may not be available
        window.show()
        app.processEvents()

        toolbar = window.findChild(QToolBar)
        # skip the toolbar's internal extension button
        buttons = [b for b in toolbar.findChildren(QToolButton) if b.text()]
        assert len(buttons) == 3

        def icon_images():
            return [button.icon().pixmap(32, 32).toImage() for button in buttons]

        light_icons = icon_images()

        for palette in (dark, light):
            app.setPalette(palette)
            app.processEvents()

            for widget in (window, toolbar, side_widget, *buttons):
                role = QPalette.ColorRole.Window
                assert widget.palette().color(role) == palette.color(role)
            for icon, light_icon in zip(icon_images(), light_icons, strict=True):
                assert (icon == light_icon) == (palette is light)

        window.close()
    finally:
        app.setPalette(original_palette)
        app.processEvents()
