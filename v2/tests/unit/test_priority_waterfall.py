from datetime import date

from ovp_engine.catalog.models import RateCardEntry
from ovp_engine.eligibility.offers import OffersRepository
from ovp_engine.eligibility.priority import PriorityRepository
from ovp_engine.pricing.deal import DealInput
from ovp_engine.pricing.priority_waterfall import compute_preferred_overrides, eligible_offer_indices

from .fixtures import InMemoryDataSource


def _entry(service_name, offer_20=False, offer_33=False):
    return RateCardEntry(
        service_name=service_name, service_id=service_name, tenure_label="1 Year", tenure_id="1Y",
        package_label=None, package_id=None, month_id="Jun'26", price=10000.0,
        renewal_pct=None, renewal_special_price=None, discount_on_map=None,
        full_payment_disc=None, part_payment_disc=None, myr_applicable=False, myr_discount=None,
        offer_20_eligible=offer_20, offer_33_eligible=offer_33, higher_or_lower="Lower",
        remarks_1="", remarks_2="", remarks_3="",
    )


def _offers_20_active():
    return OffersRepository(InMemoryDataSource({
        "Offers": [
            {"offer_type": "20_PERCENT", "valid_till_date": "2035-12-30", "consumed_by_pricing": "Y"},
            {"offer_type": "33_PERCENT", "valid_till_date": "2035-12-30", "consumed_by_pricing": "Y"},
        ],
    }))


def _priority(ranks: dict):
    rows = [{"service_name": s, "priority_rank": r} for s, r in ranks.items()]
    return PriorityRepository(InMemoryDataSource({"Star Preferred Priority": rows}))


def test_three_20pct_eligible_deals_slot_burn_sequence():
    deals = [
        DealInput(category="", service="Svc1", tenure="1 Year", receipt_type="New Sale"),
        DealInput(category="", service="Svc2", tenure="1 Year", receipt_type="New Sale"),
        DealInput(category="", service="Svc3", tenure="1 Year", receipt_type="New Sale"),
    ]
    rows_cache = {
        0: _entry("Svc1", offer_20=True),
        1: _entry("Svc2", offer_20=True),
        2: _entry("Svc3", offer_20=True),
    }
    offers = _offers_20_active()
    priority = _priority({"Svc1": 1, "Svc2": 2, "Svc3": 3})
    deal_month_start = date(2026, 6, 1)

    target = eligible_offer_indices(deals, rows_cache, offers, deal_month_start)
    assert target == [0, 1, 2]

    overrides = compute_preferred_overrides(
        deals, rows_cache, target, priority, base_cost_fn=lambda i: rows_cache[i].price,
        offers=offers, deal_month_start=deal_month_start,
        active_star_count="0", active_pref_count="0",
    )
    # 1st item: burns slot 1, no override yet. 2nd: hits pref-slot 2 -> 20% override.
    # 3rd: star_count reaches 3 -> 20% stagnation (33% not eligible on any item here).
    assert 0 not in overrides
    assert overrides[1] == 0.20
    assert overrides[2] == 0.20


def test_no_eligible_deals_returns_empty_overrides():
    deals = [DealInput(category="", service="Svc1", tenure="1 Year", receipt_type="New Sale")]
    rows_cache = {0: _entry("Svc1", offer_20=False, offer_33=False)}
    offers = _offers_20_active()
    priority = _priority({})
    deal_month_start = date(2026, 6, 1)

    target = eligible_offer_indices(deals, rows_cache, offers, deal_month_start)
    assert target == []
    overrides = compute_preferred_overrides(
        deals, rows_cache, target, priority, base_cost_fn=lambda i: 0.0,
        offers=offers, deal_month_start=deal_month_start,
    )
    assert overrides == {}


def test_preexisting_active_star_count_shortcuts_straight_to_override():
    deals = [DealInput(category="", service="Svc1", tenure="1 Year", receipt_type="New Sale")]
    rows_cache = {0: _entry("Svc1", offer_20=True, offer_33=True)}
    offers = _offers_20_active()
    priority = _priority({"Svc1": 1})
    deal_month_start = date(2026, 6, 1)

    target = eligible_offer_indices(deals, rows_cache, offers, deal_month_start)
    overrides = compute_preferred_overrides(
        deals, rows_cache, target, priority, base_cost_fn=lambda i: 10000.0,
        offers=offers, deal_month_start=deal_month_start,
        active_star_count="1+", active_pref_count="0",
    )
    # active_star_count "1+" => base_star_count starts at 2; +1 from this item's own 20%-eligible
    # bump => 3 => hits the >=3 branch; item is both 20 and 33 eligible => 33% wins.
    assert overrides[0] == 0.33
