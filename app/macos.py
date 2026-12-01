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


def hide_dock_icon() -> bool:
    """Run as a menu-bar ("accessory") app so no Dock icon appears.

    A packaged .app should also set ``LSUIElement`` in Info.plist; this call
    covers running from source, where the Dock would otherwise show Python.
    Returns True when the policy was applied.
    """
    if not IS_MACOS:
        return False
    try:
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
        set_policy = ctypes.CFUNCTYPE(
            ctypes.c_bool, ctypes.c_void_p, ctypes.c_void_p, ctypes.c_long
        )(send_address)

        ns_app_class = objc.objc_getClass(b"NSApplication")
        application = get_object(ns_app_class, objc.sel_registerName(b"sharedApplication"))
        if not application:
            return False
        return bool(
            set_policy(
                application,
                objc.sel_registerName(b"setActivationPolicy:"),
                _ACTIVATION_POLICY_ACCESSORY,
            )
        )
    except Exception:  # noqa: BLE001 - cosmetic; never block startup
        logger.warning("Cannot hide the Dock icon", exc_info=True)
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
        icon.addPixmap(silhouette)
    icon.setIsMask(True)
    return icon
