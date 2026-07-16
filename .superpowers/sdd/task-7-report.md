# Task 7 Report

## Status

Implemented the lightweight Todo panel, custom task rows, pixel-inspired styling, inline CRUD, five-second delete undo, calendar/list switching, past-date read-only behavior, and midnight dashboard rollover. Removed the legacy `MainWindow` and migrated its rollover regression test.

## TDD evidence

- RED: `python -m unittest tests.test_todo_panel -v` failed with `ModuleNotFoundError: No module named 'app.todo_panel'`.
- GREEN: focused panel suite passed (6 tests).
- RED: migrated midnight rollover test failed because `selected_date` remained on the previous day.
- GREEN: rollover test passed after tracking the last observed current date.
- Full suite: 49 tests passed.

## Font assets

TodoCheck bundles the official Ark Pixel Font `2026.07.01` Simplified Chinese proportional 12px TTF from the upstream GitHub release. The release OFL license and provenance README are included beside it, with verified archive, font, and license SHA-256 hashes. Automated tests recompute the bundled font hash, load the real font through Qt, verify all static TodoCheck UI copy glyphs, and retain the `Microsoft YaHei` fallback for load failure.

## Verification

- `D:\Document\todo\.venv\Scripts\python.exe -m unittest tests.test_todo_panel -v`
- `D:\Document\todo\.venv\Scripts\python.exe -m unittest discover -s tests -v`
- `git diff --check`

## Review fixes

- Bundled `ark-pixel-12px-proportional-zh_cn.ttf` from the official pinned `2026.07.01` release, its `OFL.txt` as `LICENSE-OFL`, and provenance with archive/font/license SHA-256 hashes. Automated `QRawFont` coverage verifies every character in TodoCheck's static UI copy; the unsupported decorative `×` was replaced with the supported, explicit `删除` label.
- A repeated deletion now hard-finalizes the prior pending deletion before starting a fresh five-second undo window for the new deletion. Expiry uses an injected `datetime` clock and deterministically purges expired soft deletions.
- Added the controller contract `can_dismiss_from_outside_click()` / `request_outside_dismissal()`: outside dismissal emits `dismiss_requested` only when no inline task-title editor owns focus.
- Cached font registration with `@lru_cache(maxsize=1)` and moved the cleanly typed `datetime` dependency to module scope.

### Review RED/GREEN evidence

- RED: the expanded focused suite failed for missing dismissal methods, missing deterministic clock injection, absent font-cache controls, absent font assets, and the repeated-deletion row still remaining in SQLite.
- GREEN: 14 targeted behavioral/loading tests passed after dismissal, undo replacement/expiry, clock injection, and caching fixes.
- RED: bundled-font glyph coverage reported `×` as the sole missing UI-copy glyph; the explicit delete-label test expected `删除` but received `×`.
- GREEN: the full focused panel/styles suite passed after switching the control copy to `删除`; real bundled-font loading and full copy coverage also passed.
- RED: provenance still named `2026.05.07`, and the timer regression observed `CoarseTimer` plus premature undo-state clearing at 4.999 seconds.
- GREEN: the pinned official `2026.07.01` archive/font/license replaced the prior release, provenance hashes were updated and recomputed in tests, and `PreciseTimer` now re-arms for any remaining undo interval before purging at the five-second cutoff.
