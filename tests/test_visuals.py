from PySide6.QtCore import QRect
from PySide6.QtGui import QColor, QImage, QPainter

from app import styles
from app.styles import ICON_DIRECTORY, ui_icon
from app.wood_frame import FRAME_WIDTH, paint_wood_frame


def _frame(width=334, height=480):
    image = QImage(width, height, QImage.Format.Format_ARGB32)
    image.fill(0)
    painter = QPainter(image)
    paint_wood_frame(painter, QRect(0, 0, width, height))
    painter.end()
    return image


def test_wood_frame_is_deterministic(qapp):
    assert _frame() == _frame()


def test_wood_frame_leaves_paper_area_untouched(qapp):
    image = _frame()
    inside = image.pixelColor(FRAME_WIDTH + 5, FRAME_WIDTH + 5)
    assert inside.alpha() == 0
    assert image.pixelColor(0, 0) == QColor(styles.OUTLINE)
    assert image.pixelColor(FRAME_WIDTH - 1, FRAME_WIDTH + 20) == QColor(styles.OUTLINE)


def test_ui_icons_exist_at_both_densities(qapp):
    for name in ("pencil", "cross", "calendar"):
        assert (ICON_DIRECTORY / f"{name}.png").is_file()
        assert (ICON_DIRECTORY / f"{name}@2x.png").is_file()
        assert not ui_icon(name).isNull()
