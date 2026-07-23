"""Combo pair lookup + the mutually-exclusive-pairing generator.

v2's Combos tab stores service_name_1/tenure_label_1/service_name_2/tenure_label_2 as plain
columns (not the old sheet's baked "Service Concat w Tenure 1/2" strings), so cart matching is a
direct tuple comparison -- no runtime key-concatenation is needed here at all (a simplification
vs. the original design sketch, which assumed a synthetic combo key would still be necessary).
"""
from dataclasses import dataclass
from typing import Optional

from ..core.months import MonthIndex
from ..core.parsing import clean_str, parse_bool_flag, parse_num
from ..data.source import DataSource
from ..data import tables

CartPair = tuple[str, str]  # (service_name, tenure_label)


@dataclass(frozen=True)
class ComboRule:
    combo_id: str
    service_name_1: str
    tenure_label_1: str
    service_name_2: str
    tenure_label_2: str
    discount_pct: float
    valid_from_month_id: Optional[str]
    valid_to_month_id: Optional[str]
    active: bool


class ComboRepository:
    def __init__(self, source: DataSource):
        self._rules: list[ComboRule] = []
        for row in source.get_rows(tables.COMBOS):
            self._rules.append(
                ComboRule(
                    combo_id=clean_str(row.get("combo_id")),
                    service_name_1=clean_str(row.get("service_name_1")),
                    tenure_label_1=clean_str(row.get("tenure_label_1")),
                    service_name_2=clean_str(row.get("service_name_2")),
                    tenure_label_2=clean_str(row.get("tenure_label_2")),
                    discount_pct=parse_num(row.get("discount_pct")) or 0.0,
                    valid_from_month_id=clean_str(row.get("valid_from_month_id")) or None,
                    valid_to_month_id=clean_str(row.get("valid_to_month_id")) or None,
                    active=parse_bool_flag(row.get("active")),
                )
            )

    def active_pairs_for_month(self, month_id: str, months: MonthIndex) -> list[ComboRule]:
        return [
            r for r in self._rules
            if r.active and months.is_within(month_id, r.valid_from_month_id, r.valid_to_month_id)
        ]


def find_combo_candidates(
    cart_pairs: set[CartPair], rules: list[ComboRule]
) -> list[tuple[frozenset[CartPair], float]]:
    """Every combo rule whose both sides are present in the cart (and differ)."""
    candidates = []
    for r in rules:
        p1: CartPair = (r.service_name_1, r.tenure_label_1)
        p2: CartPair = (r.service_name_2, r.tenure_label_2)
        if p1 != p2 and p1 in cart_pairs and p2 in cart_pairs:
            candidates.append((frozenset((p1, p2)), r.discount_pct))
    return candidates


def enumerate_matchings(
    pairs: list[tuple[frozenset[CartPair], float]]
) -> list[list[tuple[frozenset[CartPair], float]]]:
    """Every valid permutation of mutually-exclusive combo pairs (a cart item can only be
    consumed by one combo at a time). Replaces the `get_matchings` closure that used to live
    inside price_order -- now a pure, named, independently-unit-testable function."""
    all_matchings: list[list[tuple[frozenset[CartPair], float]]] = []

    def _recurse(remaining, current_matching, used_items):
        all_matchings.append(current_matching)
        for j, (pair_set, disc) in enumerate(remaining):
            if not pair_set.intersection(used_items):
                _recurse(remaining[j + 1:], current_matching + [(pair_set, disc)], used_items.union(pair_set))

    _recurse(pairs, [], set())
    return all_matchings
