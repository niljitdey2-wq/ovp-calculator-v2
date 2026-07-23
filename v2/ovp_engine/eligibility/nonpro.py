"""Non Pro to Pro Migration lookup -- replaces the inline loop inside compute_map's promo-showdown
block. v2's table has no tenure columns (matches the old NonProMap, which never had tenure either --
not a gap introduced by the schema fix)."""
from dataclasses import dataclass
from typing import Optional

from ..core.months import MonthIndex
from ..core.parsing import clean_str, parse_bool_flag, parse_num
from ..data.source import DataSource
from ..data import tables


@dataclass(frozen=True)
class NonProRule:
    current_service_name: str
    eligible_service_name: str
    discount_on_map: float
    valid_from_month_id: Optional[str]
    valid_to_month_id: Optional[str]
    active: bool


def _norm(s: str) -> str:
    return clean_str(s).casefold()


class NonProRepository:
    def __init__(self, source: DataSource):
        self._rules: list[NonProRule] = []
        for row in source.get_rows(tables.NONPRO_MIGRATION):
            self._rules.append(
                NonProRule(
                    current_service_name=clean_str(row.get("current_service_name")),
                    eligible_service_name=clean_str(row.get("eligible_service_name")),
                    discount_on_map=parse_num(row.get("discount_on_map")) or 0.0,
                    valid_from_month_id=clean_str(row.get("valid_from_month_id")) or None,
                    valid_to_month_id=clean_str(row.get("valid_to_month_id")) or None,
                    active=parse_bool_flag(row.get("active")),
                )
            )

    def list_current_service_names(self) -> list[str]:
        """Distinct active current_service_name values -- GUI dropdown support for the Non Pro to
        Pro 'current running service' field (not required by pricing)."""
        return sorted({r.current_service_name for r in self._rules if r.active and r.current_service_name})

    def find_rule(
        self, current_service_name: str, eligible_service_name: str, month_id: str, months: MonthIndex
    ) -> Optional[NonProRule]:
        c, e = _norm(current_service_name), _norm(eligible_service_name)
        for r in self._rules:
            if not r.active:
                continue
            if _norm(r.current_service_name) == c and _norm(r.eligible_service_name) == e:
                if months.is_within(month_id, r.valid_from_month_id, r.valid_to_month_id):
                    return r
        return None
