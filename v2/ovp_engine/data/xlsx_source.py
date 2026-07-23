"""Reads OVP_v2_Sheet.xlsx directly — the backbone of local development and the golden-master
test harness, and a stand-in for AppsScriptDataSource until the v2 sheet is live in Google Sheets.
"""
import warnings
from pathlib import Path
from typing import Union

from ..core.errors import DataLoadError


class XlsxDataSource:
    def __init__(self, path: Union[str, Path]):
        self._path = Path(path)
        try:
            with warnings.catch_warnings():
                warnings.simplefilter("ignore")
                from openpyxl import load_workbook
                self._wb = load_workbook(str(self._path), data_only=True)
        except Exception as e:
            raise DataLoadError(f"Could not open workbook {self._path}: {e}") from e

    def get_rows(self, tab_name: str) -> list[dict]:
        try:
            ws = self._wb[tab_name]
        except KeyError as e:
            raise DataLoadError(f"Tab not found in workbook: {tab_name!r}") from e

        rows_iter = ws.iter_rows(values_only=True)
        try:
            headers = next(rows_iter)
        except StopIteration:
            return []

        rows: list[dict] = []
        for values in rows_iter:
            if all(v is None for v in values):
                continue
            row = {str(h): v for h, v in zip(headers, values) if h is not None}
            rows.append(row)
        return rows
