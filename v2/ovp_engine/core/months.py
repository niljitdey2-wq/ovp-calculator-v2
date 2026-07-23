"""Month lookup/range logic — replaces ColumnMap's chronological "closest prior month"
fallback and every ad hoc `datetime.strptime(month, "%b'%y")` comparison in the old engine.
"""
from dataclasses import dataclass
from datetime import date, datetime
from typing import Optional

from .parsing import clean_str


@dataclass(frozen=True)
class MonthInfo:
    month_id: str
    start_date: date
    sort_order: int


def _coerce_date(val) -> date:
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val
    return datetime.strptime(str(val).strip(), "%Y-%m-%d").date()


class MonthIndex:
    """Immutable, request-scoped month lookup — built once per PricingContext, never mutated."""

    def __init__(self, months: list[MonthInfo]):
        self._by_id: dict[str, MonthInfo] = {m.month_id: m for m in months}

    @classmethod
    def from_rows(cls, rows: list[dict]) -> "MonthIndex":
        """Silently skips rows that aren't real months (e.g. a documentation row marking a
        dropped typo month, with a text note in month_start_date and a blank sort_order) —
        such a row is retired data, not something callers need to see."""
        months = []
        for row in rows:
            month_id = clean_str(row.get("month_id"))
            if not month_id:
                continue
            sort_order_raw = row.get("sort_order")
            if sort_order_raw is None or clean_str(sort_order_raw) == "":
                continue
            try:
                sort_order = int(sort_order_raw)
                start_date = _coerce_date(row.get("month_start_date"))
            except (ValueError, TypeError):
                continue
            months.append(MonthInfo(month_id=month_id, start_date=start_date, sort_order=sort_order))
        return cls(months)

    def get(self, month_id: str) -> Optional[MonthInfo]:
        return self._by_id.get(month_id)

    def compare(self, a: str, b: str) -> int:
        """-1 if a before b, 0 if equal/unknown, 1 if a after b (by sort_order)."""
        ma, mb = self._by_id.get(a), self._by_id.get(b)
        if ma is None or mb is None:
            return 0
        if ma.sort_order < mb.sort_order:
            return -1
        if ma.sort_order > mb.sort_order:
            return 1
        return 0

    def is_within(self, month_id: str, from_id: Optional[str], to_id: Optional[str]) -> bool:
        """Range check by sort_order. Blank from_id/to_id means unbounded on that side.
        Replaces every `current_active_month not in rule_months` substring match
        (Migration Matrix Gatekeeper 3, Combos month filter, Non-Pro-to-Pro month filter)."""
        m = self._by_id.get(month_id)
        if m is None:
            return False
        from_id = clean_str(from_id)
        to_id = clean_str(to_id)
        if from_id:
            fm = self._by_id.get(from_id)
            if fm is not None and m.sort_order < fm.sort_order:
                return False
        if to_id:
            tm = self._by_id.get(to_id)
            if tm is not None and m.sort_order > tm.sort_order:
                return False
        return True

    def all_months_sorted(self) -> list[MonthInfo]:
        """Populates the Deal Month dropdown at runtime — the fix SHEET_SCHEMA_V2.md calls
        out (the old GUI hardcodes Jun'26..Dec'26 and never reads the Months sheet at all)."""
        return sorted(self._by_id.values(), key=lambda m: m.sort_order)
