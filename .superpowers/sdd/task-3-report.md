# Task 3 RED/GREEN Report

## Scope

Implemented only settings JSON persistence and screen-safe pet positioning:

- `AppSettings`
- `SettingsStore.load()` and `SettingsStore.save()`
- `clamp_to_available_geometry()`

## RED

Created `tests/test_settings.py` first with the two required acceptance tests, then ran:

```text
D:\Document\todo\.venv\Scripts\python.exe -m unittest tests.test_settings -v
```

Observed the expected failure before any production implementation:

```text
ModuleNotFoundError: No module named 'app.settings'
Ran 1 test in 0.000s
FAILED (errors=1)
```

Before adding production code, expanded the tests to cover the remaining brief requirements:

- settings JSON round-trip and removal of `settings.json.tmp` after replacement
- corrupt JSON fallback to defaults
- nearest-screen selection
- 24-pixel lower-right primary-screen inset when no saved position exists

The module remained absent, so these tests were still RED for the same expected reason.

## GREEN

Added `app/settings.py` with:

- the required frozen `AppSettings` defaults
- UTF-8 JSON loading with safe default fallback for missing, unreadable, malformed, or structurally invalid files
- same-directory `settings.json.tmp` writing followed by `Path.replace()`
- nearest-rectangle selection and inclusive Qt rectangle-bound clamping
- primary work-area lower-right default placement with a 24-pixel inset

Focused verification:

```text
D:\Document\todo\.venv\Scripts\python.exe -m unittest tests.test_settings -v
Ran 6 tests in 0.012s
OK
```

Full verification:

```text
D:\Document\todo\.venv\Scripts\python.exe -m unittest discover -v
Ran 19 tests in 0.201s
OK
```

Diff hygiene:

```text
git diff --check
```

Exited successfully with no whitespace errors.

## Self-review

- Changes are limited to the Task 3 module, its focused tests, and this report.
- `PetWindow` and pet asset paths were not touched.
- Rectangle maximum coordinates use `right - width + 1` and `bottom - height + 1`, matching Qt's inclusive `QRect.right()`/`bottom()` semantics and the brief.
- The first rectangle is treated as primary only for the no-saved-position case, as required.
- With an empty screen list, the function preserves an existing point or returns the origin; the brief does not prescribe another fallback.
