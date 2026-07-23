"""Reads tabs from the Google Apps Script web app — same wire contract as the current GS.txt's
doGet (GET ?sheet=<tab_name>, JSON array of header-keyed row objects), pointed at the v2 sheet
once it's live in Google Sheets. Not yet exercised — XlsxDataSource is what today's tests use.
"""
import requests

from ..core.errors import DataLoadError


class AppsScriptDataSource:
    def __init__(self, base_url: str, timeout: float = 15.0):
        self._base_url = base_url
        self._timeout = timeout

    def get_rows(self, tab_name: str) -> list[dict]:
        url = f"{self._base_url}?sheet={tab_name}"
        try:
            r = requests.get(url, timeout=self._timeout)
            data = r.json()
        except Exception as e:
            raise DataLoadError(f"Could not load {tab_name!r} from Apps Script: {e}") from e

        if isinstance(data, dict) and "error" in data:
            raise DataLoadError(f"Apps Script error loading {tab_name!r}: {data['error']}")
        if not isinstance(data, list):
            raise DataLoadError(f"Unexpected response loading {tab_name!r}: {data!r}")
        return data
