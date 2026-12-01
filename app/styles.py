from __future__ import annotations

import sys
from pathlib import Path
from functools import lru_cache

from PySide6.QtGui import QFont, QFontDatabase, QIcon


FONT_DIRECTORY = Path(__file__).resolve().parent / "resources" / "fonts"
ARK_PIXEL_FONT = FONT_DIRECTORY / "ark-pixel-12px-proportional-zh_cn.ttf"
FALLBACK_FONT = "PingFang SC" if sys.platform == "darwin" else "Microsoft YaHei"
# Light wood + cream paper palette. Every colour used by the panel and the
# calendar lives here so the whole look can be retuned in one place.
WOOD_OUTER = "#C8915A"      # light wood frame
WOOD_INNER = "#E6B97E"      # plank base
WOOD_SEAM = "#B17B46"       # gaps between planks
WOOD_HIGHLIGHT = "#F6D7A4"  # bevel light, nail shine
OUTLINE = "#6B4A2B"         # borders and strong strokes
TEXT = "#5A3D24"            # body text
HEADING = "#6B3F1F"         # panel title
SECTION = "#9A6A3A"         # section labels
MUTED = "#A88B66"           # completed / disabled text
PAPER = "#FFF3D9"           # page background
TASK_PAPER = "#FFFBEF"      # task rows, calendar cells
EDITOR_PAPER = "#FFFFF8"    # text inputs, small buttons
PRIMARY = "#F3CD7E"         # wheat buttons, selection
PRIMARY_HOVER = "#F8DB9C"
PRIMARY_PRESSED = "#E4B862"
LEAF = "#7DB24A"            # checked boxes, "all done"
LEAF_DARK = "#4F7F2E"
BERRY = "#D9534A"           # unfinished marker, attention dot
OTHER_MONTH_TEXT = "#CDBB9C"
FUTURE_BORDER = "#DCC7A2"   # outline of days that cannot be opened yet
UNDO_BAR = "#7A5434"
UNDO_TEXT = "#FFF3D9"
UNDO_BUTTON = "#9C6E44"
BODY_FONT_SIZE = 16
HEADING_FONT_SIZE = 23
TODOCHECK_UI_COPY = "今日任务日历输入任务添加任务已删除删除撤销历史未完成今日创建当日任务未完成已完成…"


@lru_cache(maxsize=1)
def load_fonts() -> str:
    """Load the bundled pixel font, falling back to a common Chinese UI font."""
    if ARK_PIXEL_FONT.is_file():
        font_id = QFontDatabase.addApplicationFont(str(ARK_PIXEL_FONT))
        if font_id >= 0:
            families = QFontDatabase.applicationFontFamilies(font_id)
            if families:
                return families[0]
    return FALLBACK_FONT


def pixel_font(family: str, size: int = 12, *, bold: bool = False) -> QFont:
    font = QFont(family)
    font.setPixelSize(size)
    font.setWeight(QFont.Weight.Bold if bold else QFont.Weight.Normal)
    font.setHintingPreference(QFont.HintingPreference.PreferFullHinting)
    return font


ICON_DIRECTORY = Path(__file__).resolve().parent / "resources" / "icons"


def ui_icon(name: str) -> QIcon:
    """Pixel UI icon; QIcon picks up the ``@2x`` file on high-DPI screens."""
    return QIcon(str(ICON_DIRECTORY / f"{name}.png"))


def panel_stylesheet(font_family: str) -> str:
    return f"""
        QWidget {{ color: {TEXT}; font-family: \"{font_family}\"; font-size: {BODY_FONT_SIZE}px; }}
        QWidget#outerFrame {{ background: {WOOD_INNER}; }}
        QWidget#woodInner {{ background: transparent; }}
        QWidget#paper {{ background: {PAPER}; }}
        QStackedWidget {{ background: {PAPER}; border: 0; }}
        QWidget#listPage {{ background: {PAPER}; }}
        QScrollArea#taskScroll {{ background: {PAPER}; border: 0; }}
        QWidget#taskViewport {{ background: {PAPER}; }}
        QWidget#rowsHost {{ background: {PAPER}; }}
        QLabel#heading {{ color: {HEADING}; font-size: {HEADING_FONT_SIZE}px; font-weight: bold; }}
        QFrame#headerDivider {{ background: {OUTLINE}; border: 0; min-height: 3px; max-height: 3px; }}
        QLabel#sectionLabel {{ color: {SECTION}; font-weight: bold; padding-top: 4px; }}
        QLineEdit {{ background: {EDITOR_PAPER}; border: 2px solid {OUTLINE}; padding: 6px; }}
        QLineEdit:focus {{ border-color: {PRIMARY_PRESSED}; }}
        QPushButton {{ background: {PRIMARY}; border: 2px solid {OUTLINE}; padding: 5px 8px; }}
        QPushButton:hover {{ background: {PRIMARY_HOVER}; }}
        QPushButton:pressed {{ background: {PRIMARY_PRESSED}; }}
        QPushButton#calendarButton {{ min-width: 28px; max-width: 28px; min-height: 28px; max-height: 28px; padding: 0; }}
        QPushButton#calendarButton:hover {{ background: {PRIMARY_HOVER}; }}
        QStackedWidget#addStack {{ background: {PAPER}; border: 0; }}
        QPushButton#addButton {{ background: {PRIMARY}; color: {OUTLINE}; border-color: {OUTLINE}; text-align: center; }}
        QWidget#addEditorPage {{ background: {EDITOR_PAPER}; border: 2px solid {OUTLINE}; }}
        QLineEdit#addEditor {{ background: {EDITOR_PAPER}; border: 0; padding: 4px; }}
        QLineEdit#addEditor:focus {{ border: 2px solid {PRIMARY}; }}
        QPushButton#addConfirmButton, QPushButton#addCancelButton {{ background: {PRIMARY}; border: 2px solid {OUTLINE}; min-width: 24px; max-width: 24px; padding: 2px; }}
        QWidget#taskRow {{ background: {TASK_PAPER}; border: 2px solid {OUTLINE}; }}
        QWidget#taskRow:focus {{ border-color: {PRIMARY}; }}
        QWidget#taskRow[completed="true"] {{ background: {TASK_PAPER}; color: {MUTED}; }}
        QLabel#taskTitle {{ background: transparent; }}
        QWidget#taskRow[completed="true"] QLabel#taskTitle {{ color: {MUTED}; }}
        QLineEdit#taskTitleEditor {{ background: {EDITOR_PAPER}; border: 2px solid {OUTLINE}; padding: 2px 4px; }}
        QLineEdit#taskTitleEditor:focus {{ border-color: {PRIMARY}; }}
        QCheckBox#taskCheckbox::indicator {{ width: 12px; height: 12px; border: 2px solid {OUTLINE}; background: {EDITOR_PAPER}; }}
        QCheckBox#taskCheckbox::indicator:checked {{ background: {LEAF}; border-color: {LEAF_DARK}; }}
        QPushButton#editButton, QPushButton#deleteButton,
        QPushButton#moveTodayButton {{ background: {EDITOR_PAPER}; color: {OUTLINE}; border: 2px solid {OUTLINE}; padding: 0; }}
        QPushButton#moveTodayButton {{ padding: 0 5px; }}
        QPushButton#editButton:hover, QPushButton#deleteButton:hover, QPushButton#moveTodayButton:hover,
        QPushButton#editButton:focus, QPushButton#deleteButton:focus, QPushButton#moveTodayButton:focus {{ background: {PRIMARY}; }}
        QWidget#undoBar {{ background: {UNDO_BAR}; color: {UNDO_TEXT}; }}
        QWidget#undoBar QLabel {{ color: {UNDO_TEXT}; }}
        QWidget#undoBar QPushButton {{ color: {UNDO_TEXT}; background: {UNDO_BUTTON}; border-color: {PRIMARY}; }}
        QCalendarWidget#calendarPage {{ background: {PAPER}; border: 0; }}
        QCalendarWidget#calendarPage QWidget#calendarNavigation {{ background: {PAPER}; border: 0; padding: 4px 0; }}
        QCalendarWidget#calendarPage QToolButton {{ background: {PRIMARY}; color: {OUTLINE}; border: 2px solid {OUTLINE}; border-radius: 0; padding: 0; }}
        QCalendarWidget#calendarPage QToolButton:hover {{ background: {PRIMARY_HOVER}; }}
        QCalendarWidget#calendarPage QToolButton#qt_calendar_prevmonth,
        QCalendarWidget#calendarPage QToolButton#qt_calendar_nextmonth {{ min-width: 28px; max-width: 28px; min-height: 28px; max-height: 28px; font-weight: bold; }}
        QCalendarWidget#calendarPage QToolButton:disabled {{ background: {PAPER}; color: {MUTED}; border-color: {MUTED}; }}
        QCalendarWidget#calendarPage QLabel#calendarMonthLabel {{ background: transparent; color: {HEADING}; border: 0; min-height: 24px; padding: 2px 8px; font-weight: bold; font-size: 18px; }}
        QCalendarWidget#calendarPage QMenu {{ background: {PAPER}; color: {OUTLINE}; border: 2px solid {OUTLINE}; }}
        QCalendarWidget#calendarPage QSpinBox {{ background: {EDITOR_PAPER}; color: {OUTLINE}; border: 2px solid {OUTLINE}; border-radius: 0; selection-background-color: {PRIMARY}; }}
        QCalendarWidget#calendarPage QTableView#calendarTable,
        QCalendarWidget#calendarPage QWidget#calendarViewport {{ background: {PAPER}; alternate-background-color: {PAPER}; border: 0; }}
        QCalendarWidget#calendarPage QTableView#calendarTable::item {{ color: {OUTLINE}; border: 0; }}
        QCalendarWidget#calendarPage QTableView#calendarTable::item:disabled {{ color: {MUTED}; }}
        QCalendarWidget#calendarPage QTableView#calendarTable::item:selected {{ background: {PRIMARY}; color: {OUTLINE}; }}
        QWidget#calendarWeekdayRibbon {{ background: {PAPER}; border: 0; min-height: 26px; max-height: 26px; }}
        QLabel#calendarWeekdayLabel {{ background: {PAPER}; color: {SECTION}; border: 0; font-weight: bold; }}
        QCalendarWidget#calendarPage QHeaderView#calendarHeader,
        QCalendarWidget#calendarPage QHeaderView#calendarHeader::section {{ background: {PAPER}; color: {OUTLINE}; border: 0; border-bottom: 2px solid {OUTLINE}; }}
        QWidget#calendarLegend {{ background: {PAPER}; border: 0; min-height: 26px; max-height: 30px; }}
        QWidget#calendarLegend QLabel {{ background: transparent; color: {SECTION}; }}
    """
