from __future__ import annotations

import json
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import Sequence

from PySide6.QtCore import QPoint, QRect, QSize


@dataclass(frozen=True)
class AppSettings:
    pet_id: str = "chicken_default"
    pet_x: int | None = None
    pet_y: int | None = None
    launch_at_startup: bool = False
    reduce_motion: bool = False
    onboarding_done: bool = False
    check_updates: bool = True
    notified_version: str | None = None


class SettingsStore:
    def __init__(self, path: Path) -> None:
        self.path = path

    def load(self) -> AppSettings:
        try:
            data = json.loads(self.path.read_text(encoding="utf-8"))
        except (OSError, UnicodeError, json.JSONDecodeError):
            return AppSettings()
        if not isinstance(data, dict):
            return AppSettings()

        defaults = AppSettings()
        pet_id = data.get("pet_id")
        pet_x = data.get("pet_x")
        pet_y = data.get("pet_y")
        launch_at_startup = data.get("launch_at_startup")
        reduce_motion = data.get("reduce_motion")
        onboarding_done = data.get("onboarding_done")
        check_updates = data.get("check_updates")
        notified_version = data.get("notified_version")
        return AppSettings(
            pet_id=(
                pet_id
                if isinstance(pet_id, str) and pet_id.strip()
                else defaults.pet_id
            ),
            pet_x=pet_x if isinstance(pet_x, int) and not isinstance(pet_x, bool) else None,
            pet_y=pet_y if isinstance(pet_y, int) and not isinstance(pet_y, bool) else None,
            launch_at_startup=(
                launch_at_startup
                if isinstance(launch_at_startup, bool)
                else defaults.launch_at_startup
            ),
            reduce_motion=(
                reduce_motion
                if isinstance(reduce_motion, bool)
                else defaults.reduce_motion
            ),
            onboarding_done=(
                onboarding_done
                if isinstance(onboarding_done, bool)
                else defaults.onboarding_done
            ),
            check_updates=(
                check_updates
                if isinstance(check_updates, bool)
                else defaults.check_updates
            ),
            notified_version=notified_version if isinstance(notified_version, str) else None,
        )

    def save(self, settings: AppSettings) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        temporary_path = self.path.with_name(f"{self.path.name}.tmp")
        temporary_path.write_text(
            json.dumps(asdict(settings), ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
        temporary_path.replace(self.path)


def clamp_to_available_geometry(
    point: QPoint | None,
    size: QSize,
    screens: Sequence[QRect],
) -> QPoint:
    if not screens:
        return QPoint(point) if point is not None else QPoint()

    if point is None:
        primary = screens[0]
        return QPoint(
            primary.right() - size.width() + 1 - 24,
            primary.bottom() - size.height() + 1 - 24,
        )

    def distance_squared(rect: QRect) -> int:
        nearest_x = min(max(point.x(), rect.left()), rect.right())
        nearest_y = min(max(point.y(), rect.top()), rect.bottom())
        return (point.x() - nearest_x) ** 2 + (point.y() - nearest_y) ** 2

    nearest = min(screens, key=distance_squared)
    maximum_x = nearest.right() - size.width() + 1
    maximum_y = nearest.bottom() - size.height() + 1
    return QPoint(
        min(max(point.x(), nearest.left()), maximum_x),
        min(max(point.y(), nearest.top()), maximum_y),
    )
