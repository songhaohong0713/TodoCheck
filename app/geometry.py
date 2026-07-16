from PySide6.QtCore import QRect, QSize


def place_panel(pet_rect: QRect, panel_size: QSize, work_area: QRect) -> QRect:
    """Place a panel beside the pet, then clamp it within the screen work area."""
    width = min(max(0, panel_size.width()), work_area.width())
    height = min(max(0, panel_size.height()), work_area.height())

    right_x = pet_rect.right() + 1
    left_x = pet_rect.left() - width
    if right_x + width - 1 <= work_area.right():
        x = right_x
    elif left_x >= work_area.left():
        x = left_x
    else:
        x = min(max(right_x, work_area.left()), work_area.right() - width + 1)

    y = min(max(pet_rect.top(), work_area.top()), work_area.bottom() - height + 1)
    return QRect(x, y, width, height)
