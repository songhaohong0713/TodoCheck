# Task 6 Report: Pixel Calendar and Panel Placement Geometry

## Scope

- Added `CalendarView` with a Python `date` selection signal, future-date/month restrictions, brown today outline, red incomplete markers, green complete markers, and a red/green-only legend model.
- Added deterministic panel placement that tries the pet's right side, flips left, and clamps/shrinks to the supplied work area.
- Added focused calendar and geometry tests. No panel-layer task editing behavior was introduced.

## RED evidence

Command:

```text
D:\Document\todo\.venv\Scripts\python.exe -m unittest tests.test_calendar_view tests.test_geometry -v
```

Result before production implementation: exit code 1. Both test modules failed to import with the expected errors:

```text
ModuleNotFoundError: No module named 'app.calendar_view'
ModuleNotFoundError: No module named 'app.geometry'
```

## GREEN evidence

Focused command:

```text
D:\Document\todo\.venv\Scripts\python.exe -m unittest tests.test_calendar_view tests.test_geometry -v
```

Result: exit code 0, 9 tests run, all passed.

Full command:

```text
D:\Document\todo\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

Result: exit code 0, 42 tests run, all passed.

Additional check: `git diff --check` exited 0 with no whitespace errors.

## Self-review

- Future dates are bounded by `QCalendarWidget.maximumDate()` and guarded again before emitting `date_selected`.
- The next-month button is disabled only on the current month and re-enabled on historical months.
- Status storage is copied on input/output so callers cannot mutate calendar state without repainting.
- Placement uses inclusive `QRect` coordinates consistently and handles work areas smaller than the requested panel by shrinking to fit.
- The implementation is limited to Task 6's new modules and tests; integration into the future panel layer remains intentionally out of scope.

## Review fix: today's outline must not fill the cell

### RED evidence

Command:

```text
D:\Document\todo\.venv\Scripts\python.exe -m unittest tests.test_calendar_view.CalendarViewTests.test_today_outline_does_not_fill_the_cell_background -v
```

Result before the fix: exit code 1. The rendered interior pixel was opaque black:

```text
AssertionError: QColor("black") == image.pixelColor(40, 10)
Ran 1 test in 0.292s
FAILED (failures=1)
```

### GREEN evidence

The same command after changing the outline brush to `Qt.BrushStyle.NoBrush`: exit code 0:

```text
Ran 1 test in 0.013s
OK
```

Post-fix focused verification ran 10 tests with exit code 0; full discovery ran 43 tests with exit code 0.
