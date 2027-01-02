import datetime as dt
import json
import re
from pathlib import Path

from schedule_metadata import DAYS, PDF_FILES

TIMETABLE_START = 6 * 60
TIMETABLE_END = 22 * 60
SLOT_MINUTES = 15
CLOSED_LABEL = "Pływalnia nieczynna"
UNKNOWN_LANES_LABEL = "Dyżur świąteczny – brak danych o wolnych torach"
_TIME = r"(\d{1,2})[:.](\d{2})"
_INTERVAL_RE = re.compile(rf"^\s*{_TIME}(?:\s*[-–—]\s*{_TIME})?\s*$")

def parse_interval(value):
    match = _INTERVAL_RE.match(value)
    if not match:
        return None
    start_hour, start_minute, end_hour, end_minute = match.groups()
    start = int(start_hour) * 60 + int(start_minute)
    end = int(end_hour) * 60 + int(end_minute) if end_hour else start + SLOT_MINUTES
    return start, end

def format_interval(start, end):
    return " – ".join(f"{minutes // 60:02d}:{minutes % 60:02d}" for minutes in (start, end))

def weekday_name(date):
    parsed = dt.datetime.strptime(date, "%d.%m.%Y")
    if parsed.strftime("%d.%m.%Y") != date:
        raise ValueError(f"Date must use DD.MM.YYYY: {date}")
    return DAYS[parsed.weekday()]

def load_closures(path):
    duty_hours_by_date = json.loads(Path(path).read_text(encoding="utf-8"))["dutyHoursByDate"]
    for date, duty_hours in duty_hours_by_date.items():
        weekday_name(date)
        for pool_name, hours in duty_hours.items():
            interval = parse_interval(hours)
            if pool_name.lower() not in PDF_FILES or not interval or interval[0] >= interval[1]:
                raise ValueError(f"Invalid duty hours for {pool_name} on {date}: {hours}")
    return duty_hours_by_date

def closed_entry(date, start, end):
    return {"day": weekday_name(date), "time": format_interval(start, end),
            "availableLanes": CLOSED_LABEL, "date": date}

def unknown_lanes_entry(date, start, end):
    return {"day": weekday_name(date), "time": format_interval(start, end),
            "availableLanes": UNKNOWN_LANES_LABEL, "date": date, "lanesUnknown": True}

def entries_within(entries, start, end):
    return [entry for entry in entries
            if (interval := parse_interval(entry["time"])) and start <= interval[0] and interval[1] <= end]

def duty_day_entries(date, hours, printed_entries):
    start, end = parse_interval(hours)
    entries = entries_within(printed_entries, start, end) or [unknown_lanes_entry(date, start, end)]
    if start > TIMETABLE_START:
        entries.insert(0, closed_entry(date, TIMETABLE_START, start))
    if end < TIMETABLE_END:
        entries.append(closed_entry(date, end, TIMETABLE_END))
    return entries

def apply_closures(pool_name, schedule, covered_dates, duty_hours_by_date, is_standing_timetable):
    overridden_dates = [date for date in covered_dates if date in duty_hours_by_date]
    result = [entry for entry in schedule if entry.get("date") not in overridden_dates]
    for date in overridden_dates:
        hours = duty_hours_by_date[date].get(pool_name)
        if hours is None:
            result.append(closed_entry(date, TIMETABLE_START, TIMETABLE_END))
            continue
        printed_entries = [] if is_standing_timetable else [
            entry for entry in schedule if entry.get("date") == date]
        result.extend(duty_day_entries(date, hours, printed_entries))
    return result
