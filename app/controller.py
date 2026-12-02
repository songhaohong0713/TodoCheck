"""Application lifecycle coordination for the TodoCheck desktop pet."""

from __future__ import annotations

import logging
import sqlite3
from time import monotonic
from dataclasses import replace
from datetime import date, datetime, time, timedelta
from pathlib import Path
from typing import Callable

from PySide6.QtCore import QEvent, QObject, QPoint, QTimer, QUrl
from PySide6.QtGui import QAction, QCursor, QDesktopServices, QIcon, QWindow
from PySide6.QtWidgets import QApplication, QMenu, QSystemTrayIcon, QWidget

from app import paths
from app.database import TodoDatabase
from app.feedback import feedback_url
from app.diagnostics import crash_reporter
from app.geometry import place_panel
from app.macos import IS_MACOS, activate_app, menu_bar_icon
from app.pet_assets import PetAssetLoader
from app.pet_window import PetWindow
from app.settings import SettingsStore, clamp_to_available_geometry
from app.startup import StartupBackend, create_startup_manager
from app.updates import Release, UpdateChecker
from app.version import __version__
from app.todo_panel import TodoPanel


RESOURCE_ROOT = Path(__file__).resolve().parent / "resources"
# Focus loss this soon after the panel opens is a window-system artefact
# (seen on macOS), not the user clicking elsewhere.
PANEL_DEACTIVATION_GRACE_SECONDS = 0.5
DAY_CHECK_INTERVAL_MS = 60_000
WELCOME_TASK = "勾选左边的方框，完成第一个任务"
WELCOME_TITLE = "欢迎使用 TodoCheck"
WELCOME_MESSAGE = "点击桌面上的小鸡打开或收起今日任务，右键小鸡有更多选项。"

logger = logging.getLogger(__name__)


class AppController(QObject):
    """Own and coordinate the database, pet, task panel, tray, and timers."""

    def __init__(
        self,
        app: QApplication,
        *,
        database: TodoDatabase | None = None,
        settings_store: SettingsStore | None = None,
        today_provider: Callable[[], date] | None = None,
        now_provider: Callable[[], datetime] | None = None,
        startup_manager: StartupBackend | None = None,
        log_dir: Path | None = None,
        update_checker: UpdateChecker | None = None,
    ) -> None:
        super().__init__(app)
        self.app = app
        self.log_dir = log_dir or paths.log_dir()
        self.database = database or TodoDatabase()
        if settings_store is None:
            copied_from = paths.migrate_legacy_settings(paths.settings_path())
            if copied_from is not None:
                logger.info("Copied settings from earlier location %s", copied_from)
            settings_store = SettingsStore(paths.settings_path())
        self.settings_store = settings_store
        self.settings = self.settings_store.load()
        self.startup_manager = startup_manager or create_startup_manager()
        self._today_provider = today_provider or date.today
        self._now_provider = now_provider or datetime.now
        pack = PetAssetLoader(RESOURCE_ROOT / "pets").load(self.settings.pet_id)
        self._pet_pack_warning = pack.warning
        self._tray_available = QSystemTrayIcon.isSystemTrayAvailable()
        self.pet = PetWindow(pack, reduce_motion=self.settings.reduce_motion)
        self.pet.set_hide_available(self._tray_available)
        self.panel = TodoPanel(
            self.database,
            today_provider=self._today_provider,
            now_provider=self._now_provider,
        )
        self.tray = QSystemTrayIcon(self._tray_icon(), self)
        self.tray.setToolTip(f"TodoCheck {__version__}")
        self.update_checker = update_checker or UpdateChecker(__version__, self)
        self.update_checker.update_available.connect(self._update_available)
        self._build_tray_menu()
        self.midnight_timer = QTimer(self)
        self.midnight_timer.setSingleShot(True)
        self.midnight_timer.timeout.connect(self.refresh_for_new_day)
        # Timers can fire late or not at all across sleep/hibernate (a laptop
        # closed overnight), so also poll the date cheaply once a minute.
        self.day_check_timer = QTimer(self)
        self.day_check_timer.setInterval(DAY_CHECK_INTERVAL_MS)
        self.day_check_timer.timeout.connect(self._check_day_rollover)
        self._current_day = self._today_provider()
        self.celebrate_timer = QTimer(self)
        self.celebrate_timer.setSingleShot(True)
        self.celebrate_timer.setInterval(1200)
        self.celebrate_timer.timeout.connect(self._update_pet_attention)
        self._started = False
        self._had_unfinished: bool | None = None
        self._monotonic = monotonic
        self._panel_shown_at: float | None = None

        self.pet.activated.connect(self.toggle_panel)
        self.pet.dragged.connect(self._follow_pet)
        self.pet.position_changed.connect(self._save_pet_position)
        self.pet.show_today_requested.connect(self.show_today)
        self.pet.startup_changed.connect(self._set_startup_enabled)
        self.pet.hide_requested.connect(self.hide_pet)
        self.pet.exit_requested.connect(self.shutdown)
        self.pet.feedback_requested.connect(self.report_problem)
        self.panel.dismiss_requested.connect(self.panel.hide)
        self.panel.window_deactivated.connect(
            lambda: QTimer.singleShot(0, self._dismiss_deactivated_panel)
        )
        self.panel.tasks_changed.connect(self._tasks_changed)
        self.panel.completion_changed.connect(self._completion_changed)
        self.app.screenAdded.connect(self._screen_added)
        self.app.screenRemoved.connect(self._screen_removed)
        for screen in self.app.screens():
            screen.availableGeometryChanged.connect(self._screen_geometry_changed)

    @staticmethod
    def _tray_icon() -> QIcon:
        if IS_MACOS:
            icon = menu_bar_icon(RESOURCE_ROOT / "chick.png")
            if not icon.isNull():
                return icon
        return QIcon(str(RESOURCE_ROOT / "chick.ico"))

    def _build_tray_menu(self) -> None:
        menu = QMenu()
        self.today_action = QAction("显示今日任务", menu)
        self.today_action.triggered.connect(self.show_today)
        menu.addAction(self.today_action)
        self.restore_action = QAction("恢复桌面宠物", menu)
        self.restore_action.triggered.connect(self.restore_pet)
        menu.addAction(self.restore_action)
        menu.addSeparator()
        self.startup_action = QAction("开机启动", menu)
        self.startup_action.setCheckable(True)
        try:
            startup_enabled = self.startup_manager.is_enabled()
            if startup_enabled and self.startup_manager.repair():
                logger.info("Launch-at-login entry updated to this installation")
        except OSError:
            logger.warning("Cannot read launch-at-login state", exc_info=True)
            startup_enabled = self.settings.launch_at_startup
        self.startup_action.setChecked(startup_enabled)
        startup_supported = getattr(self.startup_manager, "supported", True)
        self.startup_action.setVisible(startup_supported)
        self.pet.set_startup_available(startup_supported)
        self.pet.set_startup_enabled(startup_enabled)
        self.startup_action.triggered.connect(self._set_startup_enabled)
        menu.addAction(self.startup_action)
        menu.addSeparator()
        self.update_action = QAction("", menu)
        self.update_action.setVisible(False)
        self.update_action.triggered.connect(self.open_update_page)
        menu.addAction(self.update_action)
        self.check_updates_action = QAction("自动检查更新", menu)
        self.check_updates_action.setCheckable(True)
        self.check_updates_action.setChecked(self.settings.check_updates)
        self.check_updates_action.triggered.connect(self._set_check_updates)
        menu.addAction(self.check_updates_action)
        self.feedback_action = QAction("反馈问题…", menu)
        self.feedback_action.triggered.connect(self.report_problem)
        menu.addAction(self.feedback_action)
        self.logs_action = QAction("打开日志目录", menu)
        self.logs_action.triggered.connect(self.open_log_directory)
        menu.addAction(self.logs_action)
        menu.addSeparator()
        self.exit_action = QAction("退出 TodoCheck", menu)
        self.exit_action.triggered.connect(self.shutdown)
        menu.addAction(self.exit_action)
        self.tray.setContextMenu(menu)
        self.tray.activated.connect(self._tray_activated)

    def start(self) -> None:
        if self._started:
            return
        self._started = True
        screens = [screen.availableGeometry() for screen in self.app.screens()]
        stored = None
        if self.settings.pet_x is not None and self.settings.pet_y is not None:
            stored = QPoint(self.settings.pet_x, self.settings.pet_y)
        self.pet.move(clamp_to_available_geometry(stored, self.pet.size(), screens))
        self.pet.show()
        self.tray.show()
        self.app.installEventFilter(self)
        crash_reporter.notifier = self._show_error_notification
        self._had_unfinished = None
        try:
            self.database.purge_expired_deletions(self._now_provider())
        except sqlite3.Error:
            logger.warning("Cannot purge expired deletions", exc_info=True)
        self._update_pet_attention()
        self._schedule_midnight_refresh()
        self._current_day = self._today_provider()
        self.day_check_timer.start()
        if self.settings.check_updates:
            self.update_checker.start()
        self._run_first_launch()
        if self.database.recovery_backup is not None:
            logger.warning("Corrupt database moved to %s", self.database.recovery_backup)
            self.tray.showMessage(
                "TodoCheck 已恢复数据库",
                f"损坏的数据库已备份到：{self.database.recovery_backup}",
                QSystemTrayIcon.MessageIcon.Warning,
            )
        if self._pet_pack_warning:
            logger.warning("Pet pack degraded: %s", self._pet_pack_warning)
            self.tray.showMessage(
                "TodoCheck 宠物资源加载异常",
                self._pet_pack_warning,
                QSystemTrayIcon.MessageIcon.Warning,
            )

    def toggle_panel(self) -> None:
        if self.panel.isVisible():
            self.panel.hide()
            return
        self.panel.show_today()
        self._position_panel()
        if IS_MACOS:
            activate_app()
        self._panel_shown_at = self._monotonic()
        self.panel.show()
        self.panel.raise_()
        self.panel.activateWindow()

    def show_today(self) -> None:
        """Bring today's panel to the front (tray item, second launch)."""
        self.restore_pet()
        if not self.panel.isVisible():
            self.toggle_panel()
            return
        self.panel.show_today()
        self._position_panel()
        if IS_MACOS:
            activate_app()
        self._panel_shown_at = self._monotonic()
        self.panel.raise_()
        self.panel.activateWindow()

    def hide_pet(self) -> None:
        if not self._tray_available:
            return
        self.panel.hide()
        self.pet.hide()

    def restore_pet(self) -> None:
        if not self.pet.isVisible():
            self.pet.show()
            self.pet.raise_()

    def refresh_for_new_day(self) -> None:
        self._current_day = self._today_provider()
        self.panel.refresh_for_new_day()
        self._update_pet_attention()
        self._schedule_midnight_refresh()

    def open_log_directory(self) -> None:
        try:
            self.log_dir.mkdir(parents=True, exist_ok=True)
        except OSError:
            logger.warning("Cannot create log directory %s", self.log_dir, exc_info=True)
        QDesktopServices.openUrl(QUrl.fromLocalFile(str(self.log_dir)))

    def report_problem(self) -> None:
        """Open a prefilled GitHub issue and the log folder to attach from."""
        url = feedback_url(__version__)
        logger.info("Opening feedback form")
        QDesktopServices.openUrl(url)
        self.open_log_directory()

    def _show_error_notification(self, message: str) -> None:
        self.tray.showMessage("TodoCheck", message, QSystemTrayIcon.MessageIcon.Critical)

    def shutdown(self) -> None:
        logger.info("TodoCheck shutting down")
        crash_reporter.notifier = None
        self.panel.finalize_pending_actions()
        self.midnight_timer.stop()
        self.day_check_timer.stop()
        self.update_checker.stop()
        self.celebrate_timer.stop()
        self.app.removeEventFilter(self)
        self.panel.close()
        self.pet.close()
        self.tray.hide()
        self._started = False
        self.app.quit()

    def eventFilter(self, watched: QObject, event: QEvent) -> bool:  # noqa: N802
        # This filter sees every event in the application: bail out cheaply first.
        if event.type() != QEvent.Type.MouseButtonPress or not self.panel.isVisible():
            return super().eventFilter(watched, event)
        if not self._belongs_to_pet(watched):
            global_pos = getattr(event, "globalPosition", lambda: QCursor.pos())().toPoint()
            if not self.panel.frameGeometry().contains(global_pos):
                if self.panel.request_outside_dismissal():
                    logger.info("Panel dismissed: click outside on %r", watched)
        return super().eventFilter(watched, event)

    def _belongs_to_pet(self, target: QObject | None) -> bool:
        """Whether ``target`` is the pet widget, a child of it, or its native window.

        Mouse events reach the application filter twice: first addressed to
        the top-level QWindow, then to the widget. Both must count as the pet,
        otherwise pressing the pet "outside-dismisses" the panel and the
        following release (a pet click) immediately reopens it.
        """
        if target is None:
            return False
        if isinstance(target, QWindow):
            return target is self.pet.windowHandle()
        return target is self.pet or (
            isinstance(target, QWidget) and self.pet.isAncestorOf(target)
        )

    def _dismiss_deactivated_panel(self) -> None:
        if not self.panel.isVisible():
            return
        active = self.app.activeWindow()
        if self._belongs_to_pet(active):
            return
        if self.pet.isVisible() and self.pet.frameGeometry().contains(QCursor.pos()):
            # Focus moved because the pet itself is being clicked; its click
            # handler toggles the panel, so dismissing here would reopen it.
            return
        if (
            self._panel_shown_at is not None
            and self._monotonic() - self._panel_shown_at < PANEL_DEACTIVATION_GRACE_SECONDS
        ):
            logger.info("Ignoring panel deactivation right after opening (active=%r)", active)
            self.panel.activateWindow()
            return
        if self.panel.request_outside_dismissal():
            logger.info("Panel dismissed: window deactivated (active=%r)", active)

    def _position_panel(self) -> None:
        screen = self.app.screenAt(self.pet.frameGeometry().center()) or self.app.primaryScreen()
        if screen is None:
            return
        target = place_panel(
            self.pet.frameGeometry(), self.panel.size(), screen.availableGeometry()
        )
        self.panel.setGeometry(target)

    def _follow_pet(self, position: QPoint) -> None:
        del position
        if self.panel.isVisible():
            self._position_panel()

    def _save_pet_position(self, position: QPoint) -> None:
        self._settle_pet(position)

    def _settle_pet(self, position: QPoint) -> None:
        """Clamp the pet onto a screen, persist any change, and re-anchor the panel."""
        screens = [screen.availableGeometry() for screen in self.app.screens()]
        position = clamp_to_available_geometry(position, self.pet.size(), screens)
        if self.pet.pos() != position:
            self.pet.move(position)
        if (self.settings.pet_x, self.settings.pet_y) != (position.x(), position.y()):
            self.settings = replace(self.settings, pet_x=position.x(), pet_y=position.y())
            self._save_settings()
        if self.panel.isVisible():
            self._position_panel()

    def _save_settings(self) -> None:
        try:
            self.settings_store.save(self.settings)
        except OSError:
            logger.warning("Cannot save settings", exc_info=True)

    def _screen_added(self, screen) -> None:
        screen.availableGeometryChanged.connect(self._screen_geometry_changed)
        self._screen_geometry_changed()

    def _screen_removed(self, screen) -> None:
        del screen
        self._screen_geometry_changed()

    def _screen_geometry_changed(self, *args) -> None:
        del args
        self._settle_pet(self.pet.pos())

    def _tasks_changed(self) -> None:
        unfinished = self._has_unfinished_tasks()
        if unfinished is None:
            return
        self._had_unfinished = unfinished
        if unfinished and self.celebrate_timer.isActive():
            self.celebrate_timer.stop()
        self._apply_pet_attention(unfinished)

    def _completion_changed(self, todo_id: int, completed: bool) -> None:
        del todo_id, completed
        unfinished = self._has_unfinished_tasks()
        if unfinished is None:
            return
        celebrate = self._had_unfinished is True and not unfinished
        self._had_unfinished = unfinished
        if celebrate:
            self.pet.set_state("celebrate")
            self.celebrate_timer.start()
        elif unfinished and self.celebrate_timer.isActive():
            self.celebrate_timer.stop()
        self._apply_pet_attention(unfinished)

    def _update_pet_attention(self) -> None:
        unfinished = self._has_unfinished_tasks()
        if unfinished is None:
            return
        self._had_unfinished = unfinished
        self._apply_pet_attention(unfinished)

    def _has_unfinished_tasks(self) -> bool | None:
        """Only today's open tasks drive the pet's attention and celebration.

        Older carry-over tasks are shown in the panel but deliberately ignored
        here; otherwise one stale task keeps the red dot on forever and the
        "all done" celebration can never happen.

        Returns None when the database cannot be read: callers then keep the
        pet as it is rather than treating the failure as "all done" (which
        would clear the attention state and could even trigger a celebration).
        """
        try:
            return self.database.has_unfinished_on(self._today_provider())
        except sqlite3.Error:
            logger.warning("Cannot read today's task state", exc_info=True)
            return None

    def _apply_pet_attention(self, unfinished: bool) -> None:
        self.pet.set_attention_visible(unfinished)
        if not self.celebrate_timer.isActive():
            self.pet.set_state("attention" if unfinished else "idle")

    def _run_first_launch(self) -> None:
        """Greet brand-new users once; upgrading users are only marked done."""
        if self.settings.onboarding_done:
            return
        try:
            existing_user = self.database.has_any_tasks()
        except sqlite3.Error:
            logger.warning("Cannot check for existing tasks; skipping onboarding", exc_info=True)
            return
        self.settings = replace(self.settings, onboarding_done=True)
        self._save_settings()
        if existing_user:
            return
        logger.info("First launch: adding the welcome task")
        try:
            self.database.add(WELCOME_TASK, self._today_provider())
        except sqlite3.Error:
            logger.warning("Cannot add the welcome task", exc_info=True)
        self._update_pet_attention()
        # Open the panel once the pet is on screen so it can anchor to it.
        QTimer.singleShot(300, self.show_today)
        self.tray.showMessage(WELCOME_TITLE, WELCOME_MESSAGE, QSystemTrayIcon.MessageIcon.Information)

    def _update_available(self, release: Release) -> None:
        self.update_action.setText(f"下载新版本 {release.version}")
        self.update_action.setVisible(True)
        if self.settings.notified_version == release.version:
            return
        self.settings = replace(self.settings, notified_version=release.version)
        self._save_settings()
        self.tray.showMessage(
            "TodoCheck 有新版本",
            f"{release.version} 已发布，可在菜单中选择“下载新版本”。",
            QSystemTrayIcon.MessageIcon.Information,
        )

    def open_update_page(self) -> None:
        release = self.update_checker.latest
        if release is not None:
            QDesktopServices.openUrl(QUrl(release.url))

    def _set_check_updates(self, enabled: bool) -> None:
        self.settings = replace(self.settings, check_updates=enabled)
        self._save_settings()
        if enabled:
            self.update_checker.start()
        else:
            self.update_checker.stop()

    def _check_day_rollover(self) -> None:
        """Catch a missed midnight (sleep, clock change) and move to the new day."""
        today = self._today_provider()
        if today != self._current_day:
            logger.info("Date changed from %s to %s; refreshing", self._current_day, today)
            self.refresh_for_new_day()

    def _schedule_midnight_refresh(self) -> None:
        now = self._now_provider()
        next_refresh = datetime.combine(
            now.date() + timedelta(days=1), time.min
        ) + timedelta(seconds=1)
        milliseconds = max(1, int((next_refresh - now).total_seconds() * 1000))
        self.midnight_timer.start(min(milliseconds, 2_147_483_647))

    def _tray_activated(self, reason: QSystemTrayIcon.ActivationReason) -> None:
        # On macOS a click on the menu-bar item opens its menu (which has
        # "显示今日任务"); toggling the panel as well would fight the menu.
        if IS_MACOS:
            return
        if reason in (
            QSystemTrayIcon.ActivationReason.Trigger,
            QSystemTrayIcon.ActivationReason.DoubleClick,
        ):
            self.toggle_panel()

    def _set_startup_enabled(self, enabled: bool) -> None:
        previous = not enabled
        try:
            self.startup_manager.set_enabled(enabled)
        except OSError:
            logger.warning("Cannot change launch-at-login", exc_info=True)
            self.startup_action.setChecked(previous)
            self.pet.set_startup_enabled(previous)
            self.tray.showMessage(
                "TodoCheck",
                "无法修改开机启动设置，请检查当前用户权限。",
                QSystemTrayIcon.MessageIcon.Warning,
            )
            return
        self.startup_action.setChecked(enabled)
        self.pet.set_startup_enabled(enabled)
        self.settings = replace(self.settings, launch_at_startup=enabled)
        self._save_settings()
