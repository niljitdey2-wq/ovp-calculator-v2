"""IM Star/Preferred discount-priority waterfall -- replaces the `get_priority` closure and the
inline priority-override loop that used to live inside price_order."""
from datetime import date
from typing import Callable, Optional

from ..catalog.models import RateCardEntry
from ..eligibility.offers import OffersRepository
from ..eligibility.priority import PriorityRepository
from .deal import DealInput


def eligible_offer_indices(
    deals: list[DealInput],
    rows_cache: dict[int, Optional[RateCardEntry]],
    offers: OffersRepository,
    deal_month_start: date,
) -> list[int]:
    is_20_active = offers.is_active("20_PERCENT", deal_month_start)
    is_33_active = offers.is_active("33_PERCENT", deal_month_start)
    indices = []
    for i in range(len(deals)):
        entry = rows_cache.get(i)
        if not entry:
            continue
        if (entry.offer_20_eligible and is_20_active) or (entry.offer_33_eligible and is_33_active):
            indices.append(i)
    return indices


def compute_preferred_overrides(
    deals: list[DealInput],
    rows_cache: dict[int, Optional[RateCardEntry]],
    eligible_indices: list[int],
    priority: PriorityRepository,
    base_cost_fn: Callable[[int], float],
    offers: OffersRepository,
    deal_month_start: date,
    active_star_count: str = "0",
    active_pref_count: str = "0",
) -> dict[int, float]:
    """Rank-then-cheapest sort via priority.get_rank + effective_base_cost as tie-breaker, then
    the slot-burning 20%/33%/0% state machine. Fully named and independently testable --
    previously nested entirely inside price_order."""
    if not eligible_indices:
        return {}

    is_20_active = offers.is_active("20_PERCENT", deal_month_start)
    is_33_active = offers.is_active("33_PERCENT", deal_month_start)

    base_star_count = 2 if active_star_count == "1+" else int(active_star_count)
    base_pref_count = 2 if active_pref_count == "1+" else int(active_pref_count)
    base_star_count += base_pref_count  # every active Preferred is implicitly an active IM Star+

    # Rank 1 goes first (burns slot). Tie-breaker: cheapest goes first (burns slot).
    eligibles = sorted(
        eligible_indices,
        key=lambda i: (priority.get_rank(deals[i].service), base_cost_fn(i)),
    )

    overrides: dict[int, float] = {}
    for i in eligibles:
        entry = rows_cache[i]
        is_20_eligible = entry.offer_20_eligible and is_20_active
        is_33_eligible = entry.offer_33_eligible and is_33_active

        if is_20_eligible:
            base_pref_count += 1
            base_star_count += 1
        else:
            base_star_count += 1

        if base_star_count >= 3:
            if is_33_eligible:
                overrides[i] = 0.33
            elif is_20_eligible:
                overrides[i] = 0.20  # stagnate at 20% if slot >= 3 but 33% is banned
            else:
                overrides[i] = 0.0
        elif base_pref_count == 2:
            if is_20_eligible:
                overrides[i] = 0.20
            else:
                overrides[i] = 0.0  # land on Slot #2 with 0% discount if 20% is banned

    return overrides
