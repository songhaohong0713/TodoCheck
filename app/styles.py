from __future__ import annotations

import sys
from pathlib import Path
from functools import lru_cache

from PySide6.QtGui import QFont, QFontDatabase


FONT_DIRECTORY = Path(__file__).resolve().parent / "resources" / "fonts"
ARK_PIXEL_FONT = FONT_DIRECTORY / "ark-pixel-12px-proportional-zh_cn.ttf"
FALLBACK_FONT = "PingFang SC" if sys.platform == "darwin" else "Microsoft YaHei"
WOOD_OUTER = "#75411F"
WOOD_INNER = "#A85F25"
OUTLINE = "#4B2817"
PAPER = "#F6CF78"
TASK_PAPER = "#FFE39A"
EDITOR_PAPER = "#FFF0BD"
PRIMARY = "#D9943E"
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


def panel_stylesheet(font_family: str) -> str:
    return f"""
        QWidget {{ color: #4b2b1c; font-family: \"{font_family}\"; font-size: {BODY_FONT_SIZE}px; }}
        QWidget#outerFrame {{ background: {WOOD_OUTER}; border: 4px solid {OUTLINE}; }}
        QWidget#woodInner {{ background: {WOOD_INNER}; }}
        QWidget#paper {{ background: {PAPER}; }}
        QStackedWidget {{ background: {PAPER}; border: 0; }}
        QWidget#listPage {{ background: {PAPER}; }}
        QScrollArea#taskScroll {{ background: {PAPER}; border: 0; }}
        QWidget#taskViewport {{ background: {PAPER}; }}
        QWidget#rowsHost {{ background: {PAPER}; }}
        QLabel#heading {{ color: #622d19; font-size: {HEADING_FONT_SIZE}px; font-weight: bold; }}
        QFrame#headerDivider {{ background: {OUTLINE}; border: 0; min-height: 3px; max-height: 3px; }}
        QLabel#sectionLabel {{ color: #8a4c29; font-weight: bold; padding-top: 4px; }}
        QLineEdit {{ background: #fff8d7; border: 2px solid #8e512d; padding: 6px; }}
        QLineEdit:focus {{ border-color: #ce7b32; }}
        QPushButton {{ background: #e0a34d; border: 2px solid #70401f; padding: 5px 8px; }}
        QPushButton:hover {{ background: #efba63; }}
        QPushButton:pressed {{ background: #c8873a; }}
        QPushButton#calendarButton {{ min-width: 28px; max-width: 28px; min-height: 28px; max-height: 28px; padding: 0; }}
        QStackedWidget#addStack {{ background: {PAPER}; border: 0; }}
        QPushButton#addButton {{ background: {PRIMARY}; color: {OUTLINE}; border-color: {OUTLINE}; text-align: center; }}
        QWidget#addEditorPage {{ background: {EDITOR_PAPER}; border: 2px solid {OUTLINE}; }}
        QLineEdit#addEditor {{ background: {EDITOR_PAPER}; border: 0; padding: 4px; }}
        QLineEdit#addEditor:focus {{ border: 2px solid {PRIMARY}; }}
        QPushButton#addConfirmButton, QPushButton#addCancelButton {{ background: {PRIMARY}; border: 2px solid {OUTLINE}; min-width: 24px; max-width: 24px; padding: 2px; }}
        QWidget#taskRow {{ background: {TASK_PAPER}; border: 2px solid {OUTLINE}; }}
        QWidget#taskRow:focus {{ border-color: {PRIMARY}; }}
        QWidget#taskRow[completed="true"] {{ background: {TASK_PAPER}; color: #765F3A; }}
        QLabel#taskTitle {{ background: transparent; }}
        QWidget#taskRow[completed="true"] QLabel#taskTitle {{ color: #765F3A; }}
        QWidget#taskRow[abandoned="true"] QLabel#taskTitle {{ color: #9A7747; }}
        QLineEdit#taskTitleEditor {{ background: {EDITOR_PAPER}; border: 2px solid {OUTLINE}; padding: 2px 4px; }}
        QLineEdit#taskTitleEditor:focus {{ border-color: {PRIMARY}; }}
        QCheckBox#taskCheckbox::indicator {{ width: 12px; height: 12px; border: 2px solid {OUTLINE}; background: {EDITOR_PAPER}; }}
        QCheckBox#taskCheckbox::indicator:checked {{ background: #709B40; border-color: #3D6128; }}
        QPushButton#editButton, QPushButton#deleteButton,
        QPushButton#moveTodayButton, QPushButton#abandonButton {{ background: {EDITOR_PAPER}; color: {OUTLINE}; border: 2px solid {OUTLINE}; padding: 0; }}
        QPushButton#editButton:hover, QPushButton#deleteButton:hover,
        QPushButton#moveTodayButton:hover, QPushButton#abandonButton:hover,
        QPushButton#editButton:focus, QPushButton#deleteButton:focus,
        QPushButton#moveTodayButton:focus, QPushButton#abandonButton:focus {{ background: {PRIMARY}; }}
        QWidget#undoBar {{ background: #57311e; color: #fff2c1; }}
        QWidget#undoBar QLabel {{ color: #fff2c1; }}
        QWidget#undoBar QPushButton {{ color: #fff2c1; background: #8b552e; border-color: #d99a45; }}
        QCalendarWidget#calendarPage {{ background: {PAPER}; border: 0; }}
        QCalendarWidget#calendarPage QWidget#calendarNavigation {{ background: {PAPER}; border: 0; padding: 4px 0; }}
        QCalendarWidget#calendarPage QToolButton {{ background: {PRIMARY}; color: {OUTLINE}; border: 2px solid {OUTLINE}; border-radius: 0; padding: 2px 5px; }}
        QCalendarWidget#calendarPage QToolButton#qt_calendar_prevmonth,
        QCalendarWidget#calendarPage QToolButton#qt_calendar_nextmonth {{ min-width: 30px; max-width: 30px; min-height: 28px; max-height: 28px; font-weight: bold; }}
        QCalendarWidget#calendarPage QToolButton:disabled {{ background: {PAPER}; color: #9A7747; border-color: #9A7747; }}
        QCalendarWidget#calendarPage QLabel#calendarMonthLabel {{ background: #EFBD61; color: {OUTLINE}; border: 2px solid {OUTLINE}; min-height: 24px; padding: 2px 8px; font-weight: bold; }}
        QCalendarWidget#calendarPage QMenu {{ background: {PAPER}; color: {OUTLINE}; border: 2px solid {OUTLINE}; }}
        QCalendarWidget#calendarPage QSpinBox {{ background: {EDITOR_PAPER}; color: {OUTLINE}; border: 2px solid {OUTLINE}; border-radius: 0; selection-background-color: {PRIMARY}; }}
        QCalendarWidget#calendarPage QTableView#calendarTable,
        QCalendarWidget#calendarPage QWidget#calendarViewport {{ background: {TASK_PAPER}; alternate-background-color: {TASK_PAPER}; border: 0; gridline-color: #EDC475; }}
        QCalendarWidget#calendarPage QTableView#calendarTable::item {{ color: {OUTLINE}; border: 0; }}
        QCalendarWidget#calendarPage QTableView#calendarTable::item:disabled {{ color: #9A7747; }}
        QCalendarWidget#calendarPage QTableView#calendarTable::item:selected {{ background: {PRIMARY}; color: {OUTLINE}; }}
        QWidget#calendarWeekdayRibbon {{ background: {PRIMARY}; border: 0; min-height: 30px; max-height: 30px; }}
        QLabel#calendarWeekdayLabel {{ background: {PRIMARY}; color: {OUTLINE}; border: 0; font-weight: bold; }}
        QCalendarWidget#calendarPage QHeaderView#calendarHeader,
        QCalendarWidget#calendarPage QHeaderView#calendarHeader::section {{ background: {PAPER}; color: {OUTLINE}; border: 0; border-bottom: 2px solid {OUTLINE}; }}
        QWidget#calendarLegend {{ background: #EFC66D; border: 0; min-height: 30px; max-height: 34px; }}
        QWidget#calendarLegend QLabel {{ background: #EFC66D; }}
    """
