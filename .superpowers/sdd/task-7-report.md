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

## Review fixes

- Superseded the unavailable `2026.07.01` font pin with the verified official latest release, `2026.05.07`. Bundled `ark-pixel-12px-proportional-zh_cn.ttf`, its release `OFL.txt` as `LICENSE-OFL`, and provenance with asset/font SHA-256 hashes. Automated `QRawFont` coverage verifies every character in TodoCheck's static UI copy; the unsupported decorative `×` was replaced with the supported, explicit `删除` label.
- A repeated deletion now hard-finalizes the prior pending deletion before starting a fresh five-second undo window for the new deletion. Expiry uses an injected `datetime` clock and deterministically purges expired soft deletions.
- Added the controller contract `can_dismiss_from_outside_click()` / `request_outside_dismissal()`: outside dismissal emits `dismiss_requested` only when no inline task-title editor owns focus.
- Cached font registration with `@lru_cache(maxsize=1)` and moved the cleanly typed `datetime` dependency to module scope.

### Review RED/GREEN evidence

- RED: the expanded focused suite failed for missing dismissal methods, missing deterministic clock injection, absent font-cache controls, absent font assets, and the repeated-deletion row still remaining in SQLite.
- GREEN: 14 targeted behavioral/loading tests passed after dismissal, undo replacement/expiry, clock injection, and caching fixes.
- RED: bundled-font glyph coverage reported `×` as the sole missing UI-copy glyph; the explicit delete-label test expected `删除` but received `×`.
- GREEN: the full focused panel/styles suite passed after switching the control copy to `删除`; real bundled-font loading and full copy coverage also passed.
