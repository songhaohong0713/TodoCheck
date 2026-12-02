from pathlib import Path

import pytest
from PySide6.QtCore import QEvent, QPoint, QPointF, Qt, QTimer
from PySide6.QtGui import QContextMenuEvent, QMouseEvent
from PySide6.QtWidgets import QMenu

from app.pet_assets import PetAssetLoader
from app.pet_window import PetWindow

PETS = Path(__file__).resolve().parents[1] / "app" / "resources" / "pets"


@pytest.fixture
def pet(qapp):
    window = PetWindow(PetAssetLoader(PETS).load("chicken_default"))
    window.move(100, 100)
    yield window
    window.close()
    window.deleteLater()


def _mouse(pet, kind, global_pos, buttons):
    button = Qt.MouseButton.LeftButton
    local = QPointF(pet.mapFromGlobal(global_pos))
    event = QMouseEvent(kind, local, QPointF(global_pos), button, buttons, Qt.KeyboardModifier.NoModifier)
    {
        QEvent.Type.MouseButtonPress: pet.mousePressEvent,
        QEvent.Type.MouseMove: pet.mouseMoveEvent,
        QEvent.Type.MouseButtonRelease: pet.mouseReleaseEvent,
    }[kind](event)


def _drag(pet, steps):
    start = QPoint(110, 110)
    held = Qt.MouseButton.LeftButton
    _mouse(pet, QEvent.Type.MouseButtonPress, start, held)
    for step in range(1, steps + 1):
        _mouse(pet, QEvent.Type.MouseMove, start + QPoint(step * 10, 0), held)
    _mouse(pet, QEvent.Type.MouseButtonRelease, start + QPoint(steps * 10, 0), Qt.MouseButton.NoButton)


def test_drag_reports_progress_but_persists_once(pet):
    progress, saved, clicks = [], [], []
    pet.dragged.connect(progress.append)
    pet.position_changed.connect(saved.append)
    pet.activated.connect(lambda: clicks.append(True))
    _drag(pet, steps=8)
    assert len(progress) == 8
    assert saved == [QPoint(180, 100)]
    assert clicks == []


def test_click_activates_without_saving(pet):
    saved, clicks = [], []
    pet.position_changed.connect(saved.append)
    pet.activated.connect(lambda: clicks.append(True))
    _drag(pet, steps=0)
    assert clicks == [True]
    assert saved == []


def test_state_frames_are_loaded_once_and_prescaled(pet, monkeypatch):
    loads = []
    original = pet._pack.frames
    monkeypatch.setattr(pet._pack.__class__, "frames", lambda self, state: loads.append(state) or original(state))
    for _ in range(3):
        pet.set_state("attention")
        pet.set_state("idle")
    assert loads == ["attention"]  # idle was cached during construction
    assert all(frame.size() == pet.size() for frame in pet._frames)


def test_context_menu_is_released_after_use(pet, qapp, monkeypatch):
    original = pet.create_context_menu

    def auto_closing_menu():
        menu = original()
        QTimer.singleShot(0, menu.close)
        return menu

    monkeypatch.setattr(pet, "create_context_menu", auto_closing_menu)
    event = QContextMenuEvent(QContextMenuEvent.Reason.Mouse, QPoint(5, 5), QPoint(105, 105))
    for _ in range(5):
        pet.contextMenuEvent(event)
    qapp.sendPostedEvents(None, QEvent.Type.DeferredDelete)
    assert pet.findChildren(QMenu) == []


def test_bundled_pack_has_animated_celebration(pet):
    pet.set_state("celebrate")
    assert len(pet._frames) == 2
    assert pet.animation_timer.isActive()
    first = pet._frames[pet._frame_index].toImage()
    pet.advance_frame()
    assert pet._frames[pet._frame_index].toImage() != first


def test_attention_artwork_replaces_status_dot(pet):
    pet.set_state("attention")
    pet.set_attention_visible(True)
    corner = pet.grab().toImage().pixelColor(pet.width() - 11, 11)
    assert corner.alpha() == 0  # no red dot painted over the artwork


def test_pet_window_has_no_system_drop_shadow(pet):
    assert pet.windowFlags() & Qt.WindowType.NoDropShadowWindowHint
