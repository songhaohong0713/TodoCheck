"""Pixel-art wooden frame painted around the task panel.

Everything is drawn on a 2 px grid so it reads as chunky pixel art:

    outline | highlight/shadow | planks with grain and seams | inner outline

Top and bottom boards run horizontally, the side boards vertically, and a
nail sits in each corner. Grain positions are derived from fixed seeds so
the frame looks identical on every repaint.
"""

from __future__ import annotations

from PySide6.QtCore import QRect
from PySide6.QtGui import QColor, QPainter

from app import styles

PIXEL = 2
FRAME_WIDTH = 6 * PIXEL  # outline + 4 rows of wood + inner outline
PLANK_LENGTH = 40 * PIXEL
_EDGE_SEEDS = {"top": 1, "bottom": 2, "left": 3, "right": 4}


def _grain_offsets(seed: int, length_px: int) -> list[tuple[int, int, int]]:
    """Deterministic (start, length, row) streaks for one plank, in pixels."""
    streaks = []
    state = (seed * 1103515245 + 12345) & 0x7FFFFFFF
    units = max(1, length_px // PIXEL)
    for _ in range(2):
        state = (state * 1103515245 + 12345) & 0x7FFFFFFF
        start = 2 + state % max(1, units - 10)
        state = (state * 1103515245 + 12345) & 0x7FFFFFFF
        length = 3 + state % 5
        row = 1 + (state >> 8) % 2
        streaks.append((start, length, row))
    return streaks


def paint_wood_frame(painter: QPainter, rect: QRect) -> None:
    outline = QColor(styles.OUTLINE)
    base = QColor(styles.WOOD_INNER)
    grain = QColor(styles.WOOD_OUTER)
    seam = QColor(styles.WOOD_SEAM)
    light = QColor(styles.WOOD_HIGHLIGHT)
    nail = QColor(styles.OUTLINE)
    nail_shine = QColor(styles.WOOD_HIGHLIGHT)

    p = PIXEL
    left, top = rect.left(), rect.top()
    width, height = rect.width(), rect.height()
    right = left + width
    bottom = top + height
    band = FRAME_WIDTH

    painter.save()
    # Only the border bands are painted; the paper widget covers the middle.
    for strip in (
        QRect(left, top, width, band),
        QRect(left, bottom - band, width, band),
        QRect(left, top + band, band, height - 2 * band),
        QRect(right - band, top + band, band, height - 2 * band),
    ):
        painter.fillRect(strip, outline)
    for strip in (
        QRect(left + p, top + p, width - 2 * p, band - 2 * p),
        QRect(left + p, bottom - band + p, width - 2 * p, band - 2 * p),
        QRect(left + p, top + band - p, band - 2 * p, height - 2 * band + 2 * p),
        QRect(right - band + p, top + band - p, band - 2 * p, height - 2 * band + 2 * p),
    ):
        painter.fillRect(strip, base)

    # Bevel: light along the top/left edges, darker along bottom/right.
    painter.fillRect(QRect(left + p, top + p, width - 2 * p, p), light)
    painter.fillRect(QRect(left + p, top + p, p, height - 2 * p), light)
    painter.fillRect(QRect(left + p, bottom - 2 * p, width - 2 * p, p), grain)
    painter.fillRect(QRect(right - 2 * p, top + p, p, height - 2 * p), grain)

    inner_top = top + 2 * p
    inner_rows = band - 4 * p  # wood rows between bevel and inner outline

    # Horizontal boards (top and bottom).
    for edge, y in (("top", inner_top), ("bottom", bottom - band + p)):
        x = left + band
        index = 0
        while x < right - band:
            length = min(PLANK_LENGTH, right - band - x)
            for start, streak, row in _grain_offsets(_EDGE_SEEDS[edge] * 101 + index, length):
                painter.fillRect(
                    QRect(x + start * p, y + row * p, min(streak * p, length - start * p), p),
                    grain,
                )
            x += length
            if x < right - band:
                painter.fillRect(QRect(x - p, y, p, inner_rows + p), seam)
            index += 1

    # Vertical boards (left and right).
    for edge, x in (("left", left + 2 * p), ("right", right - band + p)):
        y = top + band
        index = 0
        while y < bottom - band:
            length = min(PLANK_LENGTH, bottom - band - y)
            for start, streak, row in _grain_offsets(_EDGE_SEEDS[edge] * 101 + index, length):
                painter.fillRect(
                    QRect(x + row * p, y + start * p, p, min(streak * p, length - start * p)),
                    grain,
                )
            y += length
            if y < bottom - band:
                painter.fillRect(QRect(x, y - p, inner_rows + p, p), seam)
            index += 1

    # Corner nails.
    for nx, ny in (
        (left + 2 * p, top + 2 * p),
        (right - 4 * p, top + 2 * p),
        (left + 2 * p, bottom - 4 * p),
        (right - 4 * p, bottom - 4 * p),
    ):
        painter.fillRect(QRect(nx, ny, 2 * p, 2 * p), nail)
        painter.fillRect(QRect(nx, ny, p, p), nail_shine)

    # Inner outline framing the paper.
    paper = QRect(left + band, top + band, width - 2 * band, height - 2 * band)
    painter.fillRect(QRect(paper.left() - p, paper.top() - p, paper.width() + 2 * p, p), outline)
    painter.fillRect(QRect(paper.left() - p, paper.bottom() + 1, paper.width() + 2 * p, p), outline)
    painter.fillRect(QRect(paper.left() - p, paper.top(), p, paper.height()), outline)
    painter.fillRect(QRect(paper.right() + 1, paper.top(), p, paper.height()), outline)
    painter.restore()
