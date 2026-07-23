"""Multi-track cart simulation -- replaces the `generate_track_items` closure that used to live
inside price_order, now a named, independently-testable function taking explicit arguments."""
from dataclasses import dataclass, field
from typing import Optional

from ..catalog.models import RateCardEntry
from ..catalog.repository import CatalogRepository
from ..core.months import MonthIndex
from ..eligibility.combos import CartPair
from ..eligibility.migration_matrix import MigrationMatrixRepository
from ..eligibility.nonpro import NonProRepository
from .deal import DealInput
from .map_calculator import compute_map


@dataclass
class TrackItem:
    index: int
    deal: DealInput
    mrp: float
    subtotal: float
    note: str
    excess_credit: float
    pay_disc: float
    final_map: float = 0.0


def price_track(
    deals: list[DealInput],
    rows_cache: dict[int, Optional[RateCardEntry]],
    combo_dict: dict[CartPair, float],
    preferred_overrides: dict[int, float],
    catalog: CatalogRepository,
    matrix: MigrationMatrixRepository,
    nonpro: NonProRepository,
    months: MonthIndex,
    deal_month: str,
    global_payment: str,
    global_cb: float,
    global_proforma: str,
    global_adj_amt: float,
) -> tuple[list[TrackItem], tuple[float, float]]:
    items: list[TrackItem] = []
    for i, deal in enumerate(deals):
        promo_override = preferred_overrides.get(i)
        entry = rows_cache.get(i)
        item_pair: Optional[CartPair] = (entry.service_name, entry.tenure_label) if entry else None
        is_eligible = item_pair is not None and item_pair in combo_dict
        item_disc = combo_dict.get(item_pair, 0.0) if item_pair else 0.0

        result = compute_map(
            catalog, matrix, nonpro, months, deal, deal.receipt_type, deal_month,
            promo_override=promo_override, global_payment=global_payment, global_cb=global_cb,
            apply_combo_math=is_eligible, combo_discount=item_disc, global_proforma=global_proforma,
        )
        items.append(TrackItem(
            index=i, deal=deal, mrp=result.mrp, subtotal=result.payable_amount,
            note=result.note, excess_credit=result.excess_credit, pay_disc=result.pay_disc,
        ))

    # Spillover inside the specific track
    tot_excess = sum(x.excess_credit for x in items)
    if global_proforma == "Yes":
        tot_excess += global_adj_amt

    if tot_excess > 0:
        items.sort(key=lambda x: x.subtotal, reverse=True)
        for x in items:
            if tot_excess <= 0:
                break
            if x.subtotal > 0:
                deduct = min(x.subtotal, tot_excess)
                x.subtotal -= deduct
                tot_excess -= deduct
                if deduct > 0:
                    x.note += f"  [Spillover Credit: -{deduct:,.0f}]"

    items.sort(key=lambda x: x.index)
    cart_total = sum(x.subtotal for x in items)
    total_remaining_excess = sum(x.excess_credit for x in items)
    effective_cart_cost = (cart_total, -total_remaining_excess)  # tie-breaker tuple
    return items, effective_cart_cost


def pick_cheapest_track(
    track_results: list[tuple[list[TrackItem], tuple[float, float]]]
) -> list[TrackItem]:
    """Replaces the "simulate every permutation, crown the cheapest" loop at the end of the old
    combo section."""
    best_items: Optional[list[TrackItem]] = None
    best_cost = (float("inf"), float("inf"))
    for items, cost in track_results:
        if cost < best_cost:
            best_cost = cost
            best_items = items
    return best_items if best_items is not None else []
