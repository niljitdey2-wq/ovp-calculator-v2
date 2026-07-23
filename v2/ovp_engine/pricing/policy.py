"""Small home for hardcoded business-date rules that aren't really about catalog data."""
from datetime import datetime

STRICT_BASE_CUTOFF_MONTH = "Sep'26"


def is_strict_base_month(deal_month: str, cutoff: str = STRICT_BASE_CUTOFF_MONTH) -> bool:
    """Replaces the ad hoc `datetime.strptime(ColumnMap.month_var, "%b'%y") >= ...` check inside
    compute_map. Deliberately NOT routed through MonthIndex: this is a fixed policy cutover date
    that must keep applying to every month from Sep'26 onward forever, whether or not "Sep'26"
    itself is ever added as a real, sellable row in the Months tab -- a pure string/date
    comparison is the correct and simpler tool here, not a catalog lookup."""
    try:
        return datetime.strptime(deal_month.strip(), "%b'%y") >= datetime.strptime(cutoff, "%b'%y")
    except (ValueError, AttributeError):
        return False
