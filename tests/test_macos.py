import sys
from pathlib import Path

import pytest
from PySide6.QtCore import QSize, Qt

from app import macos

CHICK = Path(__file__).resolve().parents[1] / "app" / "resources" / "chick.png"


def test_menu_bar_icon_is_a_black_template(qapp):
    icon = macos.menu_bar_icon(CHICK)
    assert icon.isMask()
    image = icon.pixmap(QSize(36, 36)).toImage()
    opaque = [
        image.pixelColor(x, y)
        for x in range(image.width())
        for y in range(image.height())
        if image.pixelColor(x, y).alpha() > 0
    ]
    assert opaque, "silhouette should not be empty"
    assert all((c.red(), c.green(), c.blue()) == (0, 0, 0) for c in opaque)


def test_menu_bar_icon_with_missing_source_is_null(qapp, tmp_path):
    assert macos.menu_bar_icon(tmp_path / "missing.png").isNull()


@pytest.mark.skipif(sys.platform == "darwin", reason="non-macOS behaviour")
def test_hide_dock_icon_is_a_no_op_elsewhere():
    assert macos.hide_dock_icon() is False


@pytest.mark.skipif(sys.platform != "darwin", reason="needs macOS AppKit")
def test_hide_dock_icon_applies_accessory_policy(qapp):
    assert macos.hide_dock_icon() is True


def test_pet_stays_visible_when_app_is_inactive(qapp):
    from app.pet_assets import PetAssetLoader
    from app.pet_window import PetWindow

    pets = Path(__file__).resolve().parents[1] / "app" / "resources" / "pets"
    pet = PetWindow(PetAssetLoader(pets).load("chicken_default"))
    try:
        assert pet.testAttribute(Qt.WidgetAttribute.WA_MacAlwaysShowToolWindow)
    finally:
        pet.close()
        pet.deleteLater()


@pytest.mark.skipif(sys.platform != "darwin", reason="needs macOS AppKit")
def test_activate_app_runs_on_macos(qapp):
    assert macos.activate_app() is True


@pytest.mark.skipif(sys.platform == "darwin", reason="non-macOS behaviour")
def test_activate_app_is_a_no_op_elsewhere():
    assert macos.activate_app() is False

