"""Transparent, draggable desktop-pet window."""

from __future__ import annotations

from PySide6.QtCore import QPoint, QRect, Qt, QTimer, Signal
from PySide6.QtGui import QColor, QContextMenuEvent, QMouseEvent, QPainter, QPixmap
from PySide6.QtWidgets import QMenu, QWidget

from app.pet_assets import PetPack


class PetWindow(QWidget):
    """Render a pet pack and translate pointer gestures into application signals."""

    activated = Signal()
    position_changed = Signal(QPoint)
    show_today_requested = Signal()
    startup_changed = Signal(bool)
    hide_requested = Signal()
    exit_requested = Signal()

    DRAG_THRESHOLD = 5
    FRAME_INTERVAL_MS = 180

    def __init__(
        self,
        pack: PetPack,
        reduce_motion: bool = False,
        parent: QWidget | None = None,
    ) -> None:
        super().__init__(parent)
        self._pack = pack
        self._reduce_motion = reduce_motion
        self._state = "idle"
        self._frames: tuple[QPixmap, ...] = ()
        self._frame_index = 0
        self._attention_visible = False
        self._startup_enabled = False
        self._hide_available = True
        self._startup_available = True
        self._startup_action = None
        self._press_global: QPoint | None = None
        self._window_at_press: QPoint | None = None
        self._dragged = False

        self.setWindowFlags(
            Qt.WindowType.FramelessWindowHint
            | Qt.WindowType.WindowStaysOnTopHint
            | Qt.WindowType.Tool
        )
        self.setAttribute(Qt.WidgetAttribute.WA_TranslucentBackground)
        size = pack.manifest.display_size
        self.setFixedSize(size, size)

        self.animation_timer = QTimer(self)
        self.animation_timer.setInterval(self.FRAME_INTERVAL_MS)
        self.animation_timer.timeout.connect(self.advance_frame)
        self.set_state("idle")

    @property
    def state(self) -> str:
        return self._state

    @property
    def attention_visible(self) -> bool:
        return self._attention_visible

    def set_state(self, state: str) -> None:
        """Switch animation state, using the pack's own idle fallback."""
        self._state = state
        self._frames = tuple(QPixmap(str(path)) for path in self._pack.frames(state))
        self._frame_index = 0
        if len(self._frames) > 1 and not self._reduce_motion:
            self.animation_timer.start()
        else:
            self.animation_timer.stop()
        self.update()

    def set_attention_visible(self, visible: bool) -> None:
        """Show or hide the shared status dot independently of pack artwork."""
        if self._attention_visible != visible:
            self._attention_visible = visible
            self.update()

    def set_startup_enabled(self, enabled: bool) -> None:
        """Set the state used by newly opened pet context menus."""
        self._startup_enabled = enabled
        if self._startup_action is not None:
            self._startup_action.setChecked(enabled)

    def set_startup_available(self, available: bool) -> None:
        """Hide the launch-at-login item on platforms that cannot support it."""
        self._startup_available = available

    def set_hide_available(self, available: bool) -> None:
        """Control whether temporary hiding is safe to offer to the user."""
        self._hide_available = available

    def advance_frame(self) -> None:
        if len(self._frames) > 1:
            self._frame_index = (self._frame_index + 1) % len(self._frames)
            self.update()

    def paintEvent(self, event) -> None:  # noqa: N802 - Qt API
        del event
        painter = QPainter(self)
        if self._frames:
            frame = self._frames[self._frame_index]
            scaled = frame.scaled(
                self.size(),
                Qt.AspectRatioMode.KeepAspectRatio,
                Qt.TransformationMode.FastTransformation,
            )
            x = (self.width() - scaled.width()) // 2
            y = self.height() - scaled.height()
            painter.drawPixmap(x, y, scaled)
        if self._attention_visible:
            diameter = 10
            painter.setPen(Qt.PenStyle.NoPen)
            painter.setBrush(QColor("#e53935"))
            painter.drawEllipse(QRect(self.width() - diameter - 6, 6, diameter, diameter))

    def mousePressEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt API
        if event.button() == Qt.MouseButton.LeftButton:
            self._press_global = event.globalPosition().toPoint()
            self._window_at_press = self.pos()
            self._dragged = False
            event.accept()
            return
        super().mousePressEvent(event)

    def mouseMoveEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt API
        if (
            event.buttons() & Qt.MouseButton.LeftButton
            and self._press_global is not None
            and self._window_at_press is not None
        ):
            displacement = event.globalPosition().toPoint() - self._press_global
            if displacement.manhattanLength() >= self.DRAG_THRESHOLD:
                self._dragged = True
                self.move(self._window_at_press + displacement)
                self.position_changed.emit(self.pos())
            event.accept()
            return
        super().mouseMoveEvent(event)

    def mouseReleaseEvent(self, event: QMouseEvent) -> None:  # noqa: N802 - Qt API
        if event.button() == Qt.MouseButton.LeftButton and self._press_global is not None:
            displacement = event.globalPosition().toPoint() - self._press_global
            if not self._dragged and displacement.manhattanLength() < self.DRAG_THRESHOLD:
                self.activated.emit()
            self._press_global = None
            self._window_at_press = None
            self._dragged = False
            event.accept()
            return
        super().mouseReleaseEvent(event)

    def create_context_menu(self) -> QMenu:
        menu = QMenu(self)
        menu.addAction("今日任务").triggered.connect(self.show_today_requested)
        launch_action = menu.addAction("开机启动")
        launch_action.setCheckable(True)
        launch_action.setChecked(self._startup_enabled)
        launch_action.triggered.connect(self.startup_changed)
        launch_action.setVisible(self._startup_available)
        self._startup_action = launch_action
        menu.addAction("暂时隐藏").triggered.connect(self.hide_requested)
        menu.addAction("退出 TodoCheck").triggered.connect(self.exit_requested)
        menu.actions()[-2].setVisible(self._hide_available)
        return menu

    def contextMenuEvent(self, event: QContextMenuEvent) -> None:  # noqa: N802 - Qt API
        self.create_context_menu().exec(event.globalPos())
