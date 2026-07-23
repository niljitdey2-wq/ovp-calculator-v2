"""Shared synthetic-data helpers for Tier 1 unit tests -- no xlsx/network access needed."""
from ovp_engine.data.source import DataSource


class InMemoryDataSource(DataSource):
    def __init__(self, tables: dict[str, list[dict]]):
        self._tables = tables

    def get_rows(self, tab_name: str) -> list[dict]:
        return self._tables.get(tab_name, [])


def months_rows():
    return [
        {"month_id": "Jun'26", "month_start_date": "2026-06-01", "sort_order": 1},
        {"month_id": "Jul'26", "month_start_date": "2026-07-01", "sort_order": 2},
        {"month_id": "Aug'26", "month_start_date": "2026-08-01", "sort_order": 3},
    ]
