"""macOS-specific integration. Every helper is a no-op on other platforms."""

from __future__ import annotations

import ctypes
import ctypes.util
import logging
import sys
from pathlib import Path

from PySide6.QtCore import QSize, Qt
from PySide6.QtGui import QColor, QIcon, QPainter, QPixmap

logger = logging.getLogger(__name__)

IS_MACOS = sys.platform == "darwin"

# NSApplicationActivationPolicyAccessory: no Dock icon, no app menu bar,
# but windows can still be shown and focused.
_ACTIVATION_POLICY_ACCESSORY = 1


def _shared_application():
    """Return (NSApp pointer, objc library, objc_msgSend address), or None."""
    objc = ctypes.cdll.LoadLibrary(ctypes.util.find_library("objc"))
    ctypes.cdll.LoadLibrary(ctypes.util.find_library("AppKit"))
    objc.objc_getClass.restype = ctypes.c_void_p
    objc.objc_getClass.argtypes = [ctypes.c_char_p]
    objc.sel_registerName.restype = ctypes.c_void_p
    objc.sel_registerName.argtypes = [ctypes.c_char_p]
    send_address = ctypes.cast(objc.objc_msgSend, ctypes.c_void_p).value
    get_object = ctypes.CFUNCTYPE(ctypes.c_void_p, ctypes.c_void_p, ctypes.c_void_p)(
        send_address
    )
    application = get_object(
        objc.objc_getClass(b"NSApplication"), objc.sel_registerName(b"sharedApplication")
    )
    if not application:
        return None
    return application, objc, send_address


def _send_with_argument(selector: bytes, argument_type, argument) -> bool:
    shared = _shared_application()
    if shared is None:
        return False
    application, objc, send_address = shared
    send = ctypes.CFUNCTYPE(ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p, argument_type)(
        send_address
    )
    return bool(send(application, objc.sel_registerName(selector), argument))


def hide_dock_icon() -> bool:
    """Run as a menu-bar ("accessory") app so no Dock icon appears.

    A packaged .app should also set ``LSUIElement`` in Info.plist; this call
    covers running from source, where the Dock would otherwise show Python.
    Returns True when the policy was applied.
    """
    if not IS_MACOS:
        return False
    try:
        return _send_with_argument(
            b"setActivationPolicy:", ctypes.c_long, _ACTIVATION_POLICY_ACCESSORY
        )
    except Exception:  # noqa: BLE001 - cosmetic; never block startup
        logger.warning("Cannot hide the Dock icon", exc_info=True)
        return False


def activate_app() -> bool:
    """Bring TodoCheck to the foreground.

    Accessory apps are not activated by clicking their windows, so a panel
    shown from the pet would lose focus immediately (and dismiss itself)
    unless the app is activated explicitly first.
    """
    if not IS_MACOS:
        return False
    try:
        # The selector returns void; the bool result is meaningless.
        _send_with_argument(b"activateIgnoringOtherApps:", ctypes.c_bool, True)
        return True
    except Exception:  # noqa: BLE001
        logger.warning("Cannot activate the application", exc_info=True)
        return False


def menu_bar_icon(source: Path, size: int = 18) -> QIcon:
    """Build a monochrome template icon for the macOS menu bar.

    The menu bar expects a black-on-transparent "template" image that the
    system recolours for light/dark mode; the full-colour artwork would look
    out of place. The silhouette keeps the source's alpha channel.
    """
    icon = QIcon()
    original = QPixmap(str(source))
    if original.isNull():
        return icon
    for scale in (1, 2):
        pixmap = original.scaled(
            QSize(size * scale, size * scale),
            Qt.AspectRatioMode.KeepAspectRatio,
            Qt.TransformationMode.FastTransformation,
        )
        silhouette = QPixmap(pixmap.size())
        silhouette.fill(Qt.GlobalColor.transparent)
        painter = QPainter(silhouette)
        painter.drawPixmap(0, 0, pixmap)
        painter.setCompositionMode(QPainter.CompositionMode.CompositionMode_SourceIn)
        painter.fillRect(silhouette.rect(), QColor("black"))
        painter.end()
        # Mark the 2x image as such so Retina menu bars use it at full
        # sharpness instead of upscaling the 1x one.
        silhouette.setDevicePixelRatio(scale)
        icon.addPixmap(silhouette)
    icon.setIsMask(True)
    return icon
