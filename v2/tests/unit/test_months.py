from datetime import date

from ovp_engine.core.months import MonthIndex


def _rows():
    return [
        {"month_id": "Jun'26", "month_start_date": date(2026, 6, 1), "sort_order": 1},
        {"month_id": "Jul'26", "month_start_date": date(2026, 7, 1), "sort_order": 2},
        {"month_id": "Aug'26", "month_start_date": date(2026, 8, 1), "sort_order": 3},
        # documentation row: dropped typo month, blank sort_order -- must be silently skipped
        {"month_id": "Aug'39", "month_start_date": "DROPPED -- typo", "sort_order": None},
    ]


def test_from_rows_skips_malformed_documentation_row():
    idx = MonthIndex.from_rows(_rows())
    assert [m.month_id for m in idx.all_months_sorted()] == ["Jun'26", "Jul'26", "Aug'26"]


def test_compare_orders_by_sort_order_not_string():
    idx = MonthIndex.from_rows(_rows())
    assert idx.compare("Jun'26", "Aug'26") == -1
    assert idx.compare("Aug'26", "Jun'26") == 1
    assert idx.compare("Jun'26", "Jun'26") == 0


def test_compare_unknown_month_is_neutral():
    idx = MonthIndex.from_rows(_rows())
    assert idx.compare("Jun'26", "Dec'99") == 0


def test_is_within_bounded_both_sides():
    idx = MonthIndex.from_rows(_rows())
    assert idx.is_within("Jun'26", "May'26", "Jul'26") is True
    assert idx.is_within("Aug'26", "May'26", "Jul'26") is False


def test_is_within_unbounded_sides():
    idx = MonthIndex.from_rows(_rows())
    assert idx.is_within("Aug'26", None, None) is True
    assert idx.is_within("Aug'26", "Jul'26", None) is True
    assert idx.is_within("Jun'26", "Jul'26", None) is False


def test_is_within_unknown_month_id_fails_closed():
    idx = MonthIndex.from_rows(_rows())
    assert idx.is_within("Dec'99", "Jun'26", "Aug'26") is False
