# Task 7 Report

## Status

Implemented the lightweight Todo panel, custom task rows, pixel-inspired styling, inline CRUD, five-second delete undo, calendar/list switching, past-date read-only behavior, and midnight dashboard rollover. Removed the legacy `MainWindow` and migrated its rollover regression test.

## TDD evidence

- RED: `python -m unittest tests.test_todo_panel -v` failed with `ModuleNotFoundError: No module named 'app.todo_panel'`.
- GREEN: focused panel suite passed (6 tests).
- RED: migrated midnight rollover test failed because `selected_date` remained on the previous day.
- GREEN: rollover test passed after tracking the last observed current date.
- Full suite: 49 tests passed.

## Font concern

The exact pinned Ark Pixel Font release `2026.07.01` could not be obtained from the official upstream repository. The official release page exposed `2026.05.07` as the latest discoverable release, so no unpinned or invented binary was committed. `styles.load_fonts()` gracefully falls back to `Microsoft YaHei`, as required. Bundling the exact TTF, `LICENSE-OFL`, and provenance README remains an unmet release asset concern until the pinned release exists or the product owner approves a different official tag.

Official upstream: https://github.com/TakWolf/ark-pixel-font/releases

## Verification

- `D:\Document\todo\.venv\Scripts\python.exe -m unittest tests.test_todo_panel -v`
- `D:\Document\todo\.venv\Scripts\python.exe -m unittest discover -s tests -v`
- `git diff --check`
