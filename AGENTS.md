# Repository instructions

AGENTS.md is canonical and CLAUDE.md must remain byte-identical.

This file provides guidance to coding agents working in this repository.

## General Development Guidelines

**Core Pattern:** The application follows a strict separation of concerns:
1.  **Data Source:** Raw data is provided in multiple JSON files (`mewa_data.json`, `delfin_data.json`, `olimpijczyk_data.json`, `neptun_data.json`).
2.  **Backend Processing (Python):** `master_aggregator.py` orchestrates the entire process. It reads raw data, standardizes field names, and outputs a single, predictable `data.json` file.
3.  **Frontend Consumption (JavaScript):** `script.js` consumes the final `data.json` file.

## ⚙️ Development Commands & Workflow

*   **Build/Test**: Run `python -m pytest tests -q`, `node tests/test_availability.mjs`, and `node --test --test-reporter=dot tests/test_schedule_regressions.mjs tests/test_service_worker.mjs` before any large changes.
*   **Run Full Pipeline**: The standard workflow for development is:
    1.  Ensure all raw JSON data files are present and up-to-date.
    2.  Execute `python master_aggregator.py`.
    3.  Run the test suites above.
    4.  If successful, the resulting `data.json` should be consumed by the frontend.

## 📐 High-Level Architecture
The system is a classic three-tier structure:
*   **Data Layer**: JSON files at the root directory.
*   **Business Logic Layer**: Handled by Python scripts (`master_aggregator.py` and `parse_*.py`) which process and normalize the data.
*   **Presentation Layer**: Handled by the static frontend (`index.html`, `style.css`, `script.js`).

## 🐛 Known Weaknesses & Fixes (Post-Bug-Fix Sprint)
*   **Data Contract Enforcement**: The critical point is the schema of `data.json`. Any change to the expected structure (e.g., renaming `availableLanes`) **must** be mirrored on the frontend, or the frontend will break silently.
*   **CI/CD**: The CI workflow installs pinned dependencies via `pip install -r requirements.txt` inside a venv on Python 3.12, sets up Java (required by `tabula-py`), and runs both the Python (`pytest`) and frontend (`node tests/test_availability.mjs`) suites before parsing, aggregating, and deploying.

**Pro Tip**: When debugging data flow, start by checking `data.json` immediately after running `master_aggregator.py`.

## Schedule correctness contracts

- Each pool uses its own canonical PDF for availability, dates, and configuration. Never replace missing dates with the current week or another pool's dates.
- When the operator already publishes the following week, the downloader stores it as `<pool>_next.pdf`, parsers write `<pool>_next_data.json`, and the aggregator appends those entries to the same pool with their own dates (`upcomingWeekRange`). Printed days of a dated canonical week always win: an upcoming file adds only days after them. The upcoming file is deleted when the operator no longer lists a future week.
- An open-ended title (`od 12 listopada 2026`, no end date and no dated column) is a standing timetable: it applies from its first day through the current and following week until the operator publishes a replacement, whose dates take precedence. A replacement that starts mid-week cuts the current week at its first day, and it then covers the rest of that week and the following week; closures apply on both sides of the cut. A timetable with any printed date or an end date is never repeated.
- `closures.json` holds holiday closures from the operator's notice and wins over every pool's timetable. Each date under `dutyHoursByDate` closes all pools except those listed with their duty hours. `closures.py` applies it inside the aggregator, so scheduled runs keep it, and invalid content stops the build. Duty hours keep lane counts only from a timetable with printed dates; a standing timetable gives no evidence for them, so they are published with `lanesUnknown: true`, shown as `?` and never recommended. Closures apply only to dates a pool's timetable covers. Add new dates when the operator publishes a notice; old dates are harmless.
- The Neptun and Olimpijczyk parsers assign cells to days by their x-position in Tabula's JSON output (`pdf_utils.read_table_rows`, `values_by_day`), because merged cells (holiday closures) remove cells from a row and shift positional columns.
- Missing/unknown intervals are not available. Recommendations require full visit coverage and minimum lane availability throughout the interval.
- Relative dates use Europe/Warsaw. Expired and undated records remain visible only in source timetables, not recommendations.
- Olimpijczyk can use 20 lanes in its split 25m configuration; preserve per-entry `totalLanes` and `laneLength`.
- The push/PR test workflow does not deploy. The update workflow runs twice a day and runs all suites before publication.

## Code style

- Do not add comments to code. Make code self-explanatory through descriptive
  names, small focused functions and clear control flow. Put rationale and usage
  explanations in Markdown documentation.
