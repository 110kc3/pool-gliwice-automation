import datetime as dt
import json
from pathlib import Path
from unittest.mock import patch

import pytest
from closures import CLOSED_LABEL, UNKNOWN_LANES_LABEL, load_closures
from master_aggregator import aggregate_data
from schedule_metadata import DAYS, PDF_FILES, UPCOMING_PDF_FILES, dates_from_text, open_ended_start_from_text

DUTY_HOURS_BY_DATE = load_closures(Path(__file__).parent.parent / 'closures.json')
OLD_STANDING = 'Harmonogram od 12 listopada 2026'
NEW_STANDING = 'Harmonogram od 7 stycznia 2027'


def aggregate(tmp_path, today, title, upcoming_title, pool='delfin', duty_hours_by_date=None):
    def write(name, value):
        (tmp_path / name).write_text(json.dumps([{'time': '08:00', 'days': dict.fromkeys(DAYS, value)}]))
    write(f'{pool}_data.json', '4 tory')
    write(f'{pool}_next_data.json', '7 tory')
    (tmp_path / UPCOMING_PDF_FILES[pool]).write_bytes(b'')
    titles = {PDF_FILES[pool]: title, UPCOMING_PDF_FILES[pool]: upcoming_title}
    with patch('master_aggregator.read_metadata', side_effect=lambda path: (dates_from_text(titles[path.name]), {})), \
         patch('master_aggregator.open_ended_start',
               side_effect=lambda path: open_ended_start_from_text(titles[path.name])):
        aggregate_data({pool: tmp_path / f'{pool}_data.json'}, tmp_path / 'output.json', today=today,
                       duty_hours_by_date=duty_hours_by_date)
    return json.loads((tmp_path / 'output.json').read_text())[0]


def days_showing(pool, value):
    return [entry['date'][:5] for entry in pool['schedule'] if entry['availableLanes'] == value]


@pytest.mark.parametrize('today', [dt.date(2027, 1, 4), dt.date(2027, 1, 6), dt.date(2027, 1, 8)])
def test_new_standing_timetable_applies_from_its_first_day_in_the_current_week(tmp_path, today):
    pool = aggregate(tmp_path, today, OLD_STANDING, NEW_STANDING)
    assert days_showing(pool, '4 tory') == ['04.01', '05.01', '06.01']
    assert days_showing(pool, '7 tory') == [f'{day:02d}.01' for day in range(7, 18)]
    assert pool['weekRange'] == '04.01.2027 – 06.01.2027'
    assert list(pool['dates'].values()) == ['04.01.2027', '05.01.2027', '06.01.2027']
    assert pool['upcomingWeekRange'] == '07.01.2027 – 17.01.2027'
    assert pool['upcomingSourcePdf'] == 'delfin_next.pdf'


def test_new_standing_timetable_in_the_following_week_keeps_the_same_window(tmp_path):
    pool = aggregate(tmp_path, dt.date(2027, 1, 3), OLD_STANDING, NEW_STANDING)
    assert days_showing(pool, '4 tory') == ['28.12', '29.12', '30.12', '31.12', '01.01', '02.01', '03.01',
                                           '04.01', '05.01', '06.01']
    assert days_showing(pool, '7 tory') == ['07.01', '08.01', '09.01', '10.01']


def test_dated_week_keeps_its_days_and_the_new_standing_timetable_follows_it(tmp_path):
    pool = aggregate(tmp_path, dt.date(2027, 1, 4), 'Harmonogram od 4 do 10 stycznia 2027', NEW_STANDING)
    assert days_showing(pool, '4 tory') == [f'{day:02d}.01' for day in range(4, 11)]
    assert days_showing(pool, '7 tory') == [f'{day:02d}.01' for day in range(11, 18)]


def test_closures_apply_on_both_sides_of_a_cut_week(tmp_path):
    christmas = aggregate(tmp_path, dt.date(2026, 12, 21), OLD_STANDING, 'Harmonogram od 25 grudnia 2026',
                          duty_hours_by_date=DUTY_HOURS_BY_DATE)
    assert days_showing(christmas, CLOSED_LABEL) == ['24.12', '25.12', '26.12', '31.12', '01.01']
    assert days_showing(christmas, UNKNOWN_LANES_LABEL) == ['26.12']
    assert days_showing(christmas, '4 tory') == ['21.12', '22.12', '23.12']
    assert days_showing(christmas, '7 tory') == ['27.12', '28.12', '29.12', '30.12', '02.01', '03.01']

    epiphany = aggregate(tmp_path, dt.date(2027, 1, 4), OLD_STANDING, NEW_STANDING, pool='mewa',
                         duty_hours_by_date=DUTY_HOURS_BY_DATE)
    assert days_showing(epiphany, UNKNOWN_LANES_LABEL) == ['06.01']
    assert days_showing(epiphany, '4 tory') == ['04.01', '05.01']
    assert days_showing(epiphany, '7 tory') == [f'{day:02d}.01' for day in range(7, 18)]
