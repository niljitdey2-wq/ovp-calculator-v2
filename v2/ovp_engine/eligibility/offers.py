"""Offers lookup -- replaces _is_offer_active AND _parse_global_dates' type-string-matching
branches. `consumed_by_pricing` is a clean, data-driven Y/N switch for whether an offer type
actually gates a pricing decision: today only 20_PERCENT/33_PERCENT are Y (MDC_RENEWAL/COMBOS
are N -- parsed but never gated in the old engine either, matching the settled decision that this
gating was intended but never finished, deferred rather than dropped)."""
from dataclasses import dataclass
from datetime import date, datetime
from typing import Optional

from ..core.parsing import clean_str, parse_bool_flag
from ..data.source import DataSource
from ..data import tables


@dataclass(frozen=True)
class Offer:
    offer_type: str
    valid_till_date: Optional[date]
    consumed_by_pricing: bool


def _coerce_date(val) -> Optional[date]:
    if val is None:
        return None
    if isinstance(val, datetime):
        return val.date()
    if isinstance(val, date):
        return val
    try:
        return datetime.strptime(str(val).strip(), "%Y-%m-%d").date()
    except (ValueError, TypeError):
        return None


class OffersRepository:
    def __init__(self, source: DataSource):
        self._by_type: dict[str, list[Offer]] = {}
        for row in source.get_rows(tables.OFFERS):
            offer_type = clean_str(row.get("offer_type"))
            if not offer_type:
                continue
            offer = Offer(
                offer_type=offer_type,
                valid_till_date=_coerce_date(row.get("valid_till_date")),
                consumed_by_pricing=parse_bool_flag(row.get("consumed_by_pricing")),
            )
            self._by_type.setdefault(offer_type, []).append(offer)

    def is_active(self, offer_type: str, deal_month_start: date) -> bool:
        """Fails OPEN (True) when there's nothing to gate on -- matches _is_offer_active's
        `valid_till is None => True` default, and naturally makes MDC_RENEWAL/COMBOS a no-op
        (consumed_by_pricing=N) without special-casing those two types by name anywhere."""
        entries = self._by_type.get(offer_type, [])
        gating_entries = [e for e in entries if e.consumed_by_pricing]
        if not gating_entries:
            return True
        valid_till = gating_entries[0].valid_till_date
        if valid_till is None:
            return True
        return deal_month_start <= valid_till
