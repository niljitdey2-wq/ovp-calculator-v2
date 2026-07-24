"""Generic value-parsing helpers.

`find_col`/`get_dict_val` from the old engine are deliberately NOT ported: they existed to
resolve alias/whitespace-drifted column names across a wide, inconsistent sheet. v2 headers
are fixed by schema, so every repository reads columns by their exact name directly.
"""
from datetime import date, datetime, timedelta
from typing import Any, Optional

# Google Sheets stores date-only cells as local midnight; Apps Script's doGet serializes them
# via JS Date.toJSON(), which is always UTC (e.g. "2026-05-31T18:30:00.000Z" for a cell that
# reads "01/06/2026" in the sheet's Asia/Kolkata timezone). Shifting back by this offset before
# truncating to a date recovers the calendar date actually shown in the sheet -- taking .date()
# straight off the raw UTC value rolls it back to the previous day.
_SHEET_TZ_OFFSET = timedelta(hours=5, minutes=30)


def parse_num(val: Any) -> Optional[float]:
    """Parse a numeric value from a sheet cell (handles %, commas, blanks, and already-numeric cells)."""
    if val is None:
        return None
    if isinstance(val, bool):
        return None
    if isinstance(val, (int, float)):
        return float(val)
    s = str(val).strip().replace(",", "").replace("Rs", "").replace("INR", "")
    if s == "" or s == "-":
        return None
    if s.endswith("%"):
        try:
            return float(s[:-1]) / 100.0
        except Exception:
            return None
    try:
        return float(s)
    except Exception:
        return None


def parse_bool_flag(val: Any) -> bool:
    """Replaces every scattered `"Y" in str(x).strip().upper()` check on Y/N sheet flags."""
    if val is None:
        return False
    if isinstance(val, bool):
        return val
    return "Y" in str(val).strip().upper()


def coerce_date(val: Any) -> Optional[date]:
    """Parses a date cell from any DataSource. XlsxDataSource (openpyxl) yields real date/
    datetime objects; AppsScriptDataSource yields either a bare "YYYY-MM-DD" string or a full
    UTC ISO-8601 timestamp with a trailing "Z" (see _SHEET_TZ_OFFSET above) -- both string forms
    show up in practice depending on how the cell was typed/formatted in Sheets."""
    if val is None:
        return None
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val
    s = str(val).strip()
    if not s:
        return None
    if s.endswith("Z"):
        for fmt in ("%Y-%m-%dT%H:%M:%S.%fZ", "%Y-%m-%dT%H:%M:%SZ"):
            try:
                return (datetime.strptime(s, fmt) + _SHEET_TZ_OFFSET).date()
            except ValueError:
                continue
        return None
    try:
        return datetime.strptime(s, "%Y-%m-%d").date()
    except ValueError:
        return None


def clean_str(val: Any) -> str:
    """Blank convention: None/""/"-"/"none"/"nan" all collapse to "" (not applicable)."""
    if val is None:
        return ""
    s = str(val).strip()
    if s.lower() in ("none", "nan", "-", ""):
        return ""
    return s
