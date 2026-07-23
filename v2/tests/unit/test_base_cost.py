from ovp_engine.catalog.models import RateCardEntry, RenewalEligibility
from ovp_engine.catalog.repository import CatalogRepository
from ovp_engine.core.months import MonthIndex
from ovp_engine.eligibility.migration_matrix import MigrationMatrixRepository
from ovp_engine.pricing.base_cost import compute_base_cost
from ovp_engine.pricing.deal import DealInput

from .fixtures import InMemoryDataSource, months_rows


def _entry(**overrides) -> RateCardEntry:
    base = dict(
        service_name="MDC", service_id="MDC", tenure_label="1 Year", tenure_id="1Y",
        package_label=None, package_id=None, month_id="Jun'26",
        price=32000.0, renewal_pct=None, renewal_special_price=28000.0,
        discount_on_map=None, full_payment_disc=None, part_payment_disc=None,
        myr_applicable=False, myr_discount=None,
        offer_20_eligible=False, offer_33_eligible=False, higher_or_lower="Lower",
        remarks_1="", remarks_2="", remarks_3="",
    )
    base.update(overrides)
    return RateCardEntry(**base)


def _elig(**overrides) -> RenewalEligibility:
    base = dict(
        service_name="MDC", tenure_label="1 Year", package_label=None, month_id="Jun'26",
        hike_eligible=True, discounted_mrp_eligible=True,
    )
    base.update(overrides)
    return RenewalEligibility(**base)


def _empty_catalog_matrix_months():
    src = InMemoryDataSource({"Months": months_rows()})
    return CatalogRepository(InMemoryDataSource({})), MigrationMatrixRepository(InMemoryDataSource({})), MonthIndex.from_rows(months_rows())


def test_new_sale_returns_mrp():
    catalog, matrix, months = _empty_catalog_matrix_months()
    entry = _entry()
    deal = DealInput(category="", service="MDC", tenure="1 Year", receipt_type="New Sale")
    result = compute_base_cost(catalog, matrix, months, entry, None, deal, "New Sale", "Jun'26")
    assert result.base_cost == 32000.0
    assert result.allow_promo is True
    assert result.matrix_triggered is False


def test_renewal_discounted_mrp_wins_lower_path():
    catalog, matrix, months = _empty_catalog_matrix_months()
    entry = _entry(renewal_special_price=None, higher_or_lower="Lower")
    elig = _elig(hike_eligible=False, discounted_mrp_eligible=True)
    deal = DealInput(category="", service="MDC", tenure="1 Year", receipt_type="Renewal", ldp="10000")
    result = compute_base_cost(catalog, matrix, months, entry, elig, deal, "Renewal", "Jun'26",
                                renewal_discount_rate=0.10)
    # discounted_mrp = 32000*(1-0.10) = 28800, lowest of [28800] since special/hike unavailable
    assert result.base_cost == 32000.0  # base_cost is raw MRP when the discounted-MRP path wins
    assert result.allow_promo is True


def test_renewal_special_price_wins():
    catalog, matrix, months = _empty_catalog_matrix_months()
    entry = _entry(renewal_special_price=28000.0, higher_or_lower="Lower")
    elig = _elig(hike_eligible=False, discounted_mrp_eligible=True)
    deal = DealInput(category="", service="MDC", tenure="1 Year", receipt_type="Renewal", ldp="10000")
    result = compute_base_cost(catalog, matrix, months, entry, elig, deal, "Renewal", "Jun'26",
                                renewal_discount_rate=0.0)
    # discounted_mrp = 32000 (0% rate); special=28000 is lower -> special wins
    assert result.base_cost == 28000.0
    assert result.allow_promo is False
    assert "Special Price Base" in result.note_prefix


def test_renewal_hike_wins_when_eligible():
    catalog, matrix, months = _empty_catalog_matrix_months()
    entry = _entry(renewal_pct=0.5, renewal_special_price=None, higher_or_lower="Higher")
    elig = _elig(hike_eligible=True, discounted_mrp_eligible=True)
    deal = DealInput(category="", service="MDC", tenure="1 Year", receipt_type="Renewal", ldp="30000")
    result = compute_base_cost(catalog, matrix, months, entry, elig, deal, "Renewal", "Jun'26",
                                renewal_discount_rate=0.0)
    # candidates: discounted_mrp=32000, hike=30000*1.5=45000; Higher wins -> hike
    assert result.base_cost == 45000.0
    assert result.allow_promo is False
    assert "Hiked LDP Base" in result.note_prefix


def test_renewal_hike_excluded_when_not_eligible():
    catalog, matrix, months = _empty_catalog_matrix_months()
    entry = _entry(renewal_pct=0.5, renewal_special_price=None, higher_or_lower="Higher")
    elig = _elig(hike_eligible=False, discounted_mrp_eligible=True)  # hike disallowed by Renewal Eligibility
    deal = DealInput(category="", service="MDC", tenure="1 Year", receipt_type="Renewal", ldp="30000")
    result = compute_base_cost(catalog, matrix, months, entry, elig, deal, "Renewal", "Jun'26",
                                renewal_discount_rate=0.0)
    # only discounted_mrp=32000 is a candidate -> wins by default even under "Higher" comparison
    assert result.base_cost == 32000.0
    assert result.allow_promo is True


def test_convert_to_myr_pro_rata_scaling_no_promo():
    catalog, matrix, months = _empty_catalog_matrix_months()
    entry = _entry(renewal_pct=None, renewal_special_price=None, higher_or_lower="Lower")
    deal = DealInput(category="", service="MDC", tenure="2 Year", receipt_type="Convert to MYR",
                      ldp="10000", last_deal_tenure="1 Year")
    result = compute_base_cost(catalog, matrix, months, entry, None, deal, "Convert to MYR", "Jun'26")
    # base_ren_cost = min(mrp=32000) = 32000 (no special/hike candidates); scaled 1yr->2yr = x2
    assert result.base_cost == 64000.0
    assert result.allow_promo is False
    assert "MYR Conversion" in result.note_prefix


def test_matrix_special_price_triggers_for_renewal_self_reference():
    matrix_src = InMemoryDataSource({
        "Migration Matrix": [{
            "matrix_id": "M1", "current_service_name": "MDC", "current_tenure_label": "1 Year",
            "current_package_label": None, "new_service_name": "MDC", "new_tenure_label": "1 Year",
            "new_package_label": None, "path": "SPECIAL_PRICE", "pricing_value": 28000,
            "required_ldp_operator": None, "required_ldp_value": None,
            "valid_from_month_id": "Jun'26", "valid_to_month_id": "Jul'26", "active": "Y",
        }],
    })
    catalog = CatalogRepository(InMemoryDataSource({}))
    matrix = MigrationMatrixRepository(matrix_src)
    months = MonthIndex.from_rows(months_rows())
    entry = _entry()
    deal = DealInput(category="", service="MDC", tenure="1 Year", receipt_type="Renewal", ldp="10000")
    result = compute_base_cost(catalog, matrix, months, entry, None, deal, "Renewal", "Jun'26")
    assert result.matrix_triggered is True
    assert result.base_cost == 28000.0
    assert result.allow_promo is False
    assert result.matrix_flat_tradein is False  # Renewal never sets the trade-in flag


def test_matrix_special_price_sets_trade_in_flag_for_upsell():
    matrix_src = InMemoryDataSource({
        "Migration Matrix": [{
            "matrix_id": "M1", "current_service_name": "SS", "current_tenure_label": "1 Year",
            "current_package_label": None, "new_service_name": "MDC", "new_tenure_label": "1 Year",
            "new_package_label": None, "path": "SPECIAL_PRICE", "pricing_value": 20000,
            "required_ldp_operator": None, "required_ldp_value": None,
            "valid_from_month_id": "Jun'26", "valid_to_month_id": "Jul'26", "active": "Y",
        }],
    })
    catalog = CatalogRepository(InMemoryDataSource({}))
    matrix = MigrationMatrixRepository(matrix_src)
    months = MonthIndex.from_rows(months_rows())
    entry = _entry()
    from ovp_engine.pricing.deal import UpsellRunningService
    deal = DealInput(
        category="", service="MDC", tenure="1 Year", receipt_type="Upsell",
        upsell_services=(UpsellRunningService(service_name="SS", tenure_label="1 Year", ldp="15000",
                                               start_date="01/01/2025", end_date="01/06/2026"),),
    )
    result = compute_base_cost(catalog, matrix, months, entry, None, deal, "Upsell", "Jun'26")
    assert result.matrix_triggered is True
    assert result.base_cost == 20000.0
    assert result.matrix_flat_tradein is True
