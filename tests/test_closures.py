import datetime as dt
import json
from pathlib import Path
from unittest.mock import patch

import pytest
from closures import CLOSED_LABEL, UNKNOWN_LANES_LABEL, load_closures
from master_aggregator import aggregate_data
from schedule_metadata import PDF_FILES, dates_from_text, open_ended_start_from_text

DUTY_HOURS_BY_DATE = load_closures(Path(__file__).parent.parent / 'closures.json')
STANDING_TITLE = 'Harmonogram od 12 listopada 2026'
POOLS = ['mewa', 'delfin', 'olimpijczyk', 'neptun']


def aggregate(tmp_path, titles, today, times=('08:00', '13:45', '14:00', '21:45', '22:00')):
    days = {day: 'dostępna' for day in dates_from_text('od 21 do 27 grudnia 2026')}
    files = {}
    for name in titles:
        files[name] = tmp_path / f'{name}_data.json'
        files[name].write_text(json.dumps([{'time': time, 'days': days} for time in times]))
    title_by_pdf = {PDF_FILES[name]: title for name, title in titles.items()}
    with patch('master_aggregator.read_metadata', side_effect=lambda path: (dates_from_text(title_by_pdf[path.name]), {})), \
         patch('master_aggregator.open_ended_start',
               side_effect=lambda path: open_ended_start_from_text(title_by_pdf[path.name])):
        aggregate_data(files, tmp_path / 'output.json', today=today, duty_hours_by_date=DUTY_HOURS_BY_DATE)
    return {pool['name']: pool for pool in json.loads((tmp_path / 'output.json').read_text())}


def rows_on(pool, date):
    return [(entry['time'], entry['availableLanes']) for entry in pool['schedule'] if entry['date'] == date]


def test_operator_notice_dates_are_recorded():
    assert DUTY_HOURS_BY_DATE == {
        '24.12.2026': {}, '25.12.2026': {}, '26.12.2026': {'Delfin': '14:00 – 22:00'},
        '31.12.2026': {}, '01.01.2027': {}, '06.01.2027': {'Mewa': '10:00 – 22:00'},
    }


def test_closures_override_standing_timetables_of_every_pool(tmp_path):
    pools = aggregate(tmp_path, dict.fromkeys(POOLS, STANDING_TITLE), dt.date(2026, 12, 23))
    assert len(pools) == 4
    for pool in pools.values():
        for date in ['24.12.2026', '25.12.2026', '31.12.2026', '01.01.2027']:
            assert rows_on(pool, date) == [('06:00 – 22:00', CLOSED_LABEL)]
        assert ('08:00', 'dostępna') in rows_on(pool, '27.12.2026')
        assert ('08:00', 'dostępna') in rows_on(pool, '30.12.2026')


def test_standing_lane_counts_are_not_reused_for_duty_hours(tmp_path):
    pools = aggregate(tmp_path, dict.fromkeys(POOLS, STANDING_TITLE), dt.date(2026, 12, 30))
    assert rows_on(pools['Mewa'], '06.01.2027') == [
        ('06:00 – 10:00', CLOSED_LABEL), ('10:00 – 22:00', UNKNOWN_LANES_LABEL)]
    for name in ['Delfin', 'Olimpijczyk', 'Neptun']:
        assert rows_on(pools[name], '06.01.2027') == [('06:00 – 22:00', CLOSED_LABEL)]


def test_dated_timetable_keeps_its_printed_lanes_only_inside_duty_hours(tmp_path):
    titles = dict.fromkeys(POOLS, 'Harmonogram od 21 do 27 grudnia 2026')
    pools = aggregate(tmp_path, titles, dt.date(2026, 12, 23))
    assert rows_on(pools['Delfin'], '26.12.2026') == [
        ('06:00 – 14:00', CLOSED_LABEL), ('14:00', 'dostępna'), ('21:45', 'dostępna')]
    assert rows_on(pools['Neptun'], '26.12.2026') == [('06:00 – 22:00', CLOSED_LABEL)]


def test_closures_do_not_extend_an_expired_timetable(tmp_path):
    pool = aggregate(tmp_path, {'mewa': 'Harmonogram od 14 do 20 grudnia 2026'}, dt.date(2026, 12, 23))['Mewa']
    assert max(entry['date'] for entry in pool['schedule']) == '20.12.2026'


@pytest.mark.parametrize('duty_hours_by_date', [
    {'24.13.2026': {}}, {'1.1.2027': {}}, {'26.12.2026': {'Delfn': '14:00 – 22:00'}},
    {'26.12.2026': {'Delfin': 'od 14'}}, {'26.12.2026': {'Delfin': '22:00 – 14:00'}},
])
def test_invalid_closures_stop_the_build(tmp_path, duty_hours_by_date):
    path = tmp_path / 'closures.json'
    path.write_text(json.dumps({'dutyHoursByDate': duty_hours_by_date}))
    with pytest.raises(ValueError):
        load_closures(path)
