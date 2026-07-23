"""Generic value-parsing helpers.

`find_col`/`get_dict_val` from the old engine are deliberately NOT ported: they existed to
resolve alias/whitespace-drifted column names across a wide, inconsistent sheet. v2 headers
are fixed by schema, so every repository reads columns by their exact name directly.
"""
from typing import Any, Optional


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


def clean_str(val: Any) -> str:
    """Blank convention: None/""/"-"/"none"/"nan" all collapse to "" (not applicable)."""
    if val is None:
        return ""
    s = str(val).strip()
    if s.lower() in ("none", "nan", "-", ""):
        return ""
    return s
