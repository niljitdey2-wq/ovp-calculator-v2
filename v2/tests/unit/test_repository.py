from ovp_engine.catalog.repository import CatalogRepository

from .fixtures import InMemoryDataSource


def _rate_card_row(**overrides):
    base = dict(
        service_name="MDC", service_id="MDC", tenure_label="1 Year", tenure_id="1Y",
        package_label=None, package_id=None, month_id="Jun'26", price=32000.0,
        renewal_pct=None, renewal_special_price=None, discount_on_map=None,
        full_payment_disc=None, part_payment_disc=None, myr_applicable="N", myr_discount=None,
        offer_20_eligible="N", offer_33_eligible="N", higher_or_lower="Lower",
        remarks_1="", remarks_2="", remarks_3="", cat_dist="",
    )
    base.update(overrides)
    return base


def test_cat_dist_differentiated_rows_resolve_by_cat_dist():
    catalog = CatalogRepository(InMemoryDataSource({
        "Rate Card": [
            _rate_card_row(price=32000.0, cat_dist="Delhi"),
            _rate_card_row(price=28000.0, cat_dist="Mumbai"),
        ],
    }))
    delhi = catalog.find_rate_card_entry("MDC", "1 Year", "Jun'26", cat_dist="Delhi")
    mumbai = catalog.find_rate_card_entry("MDC", "1 Year", "Jun'26", cat_dist="Mumbai")
    assert delhi.price == 32000.0
    assert mumbai.price == 28000.0


def test_service_without_cat_dist_data_is_unaffected():
    catalog = CatalogRepository(InMemoryDataSource({
        "Rate Card": [_rate_card_row(price=32000.0, cat_dist="")],
    }))
    entry = catalog.find_rate_card_entry("MDC", "1 Year", "Jun'26")
    assert entry.price == 32000.0
    assert entry.cat_dist is None
    # a stale/unmatched cat_dist selection still falls back to the only candidate
    entry_with_stale_selection = catalog.find_rate_card_entry("MDC", "1 Year", "Jun'26", cat_dist="Delhi")
    assert entry_with_stale_selection.price == 32000.0


def test_list_cat_dist_for_service_month():
    catalog = CatalogRepository(InMemoryDataSource({
        "Rate Card": [
            _rate_card_row(month_id="Jun'26", cat_dist="Delhi"),
            _rate_card_row(month_id="Jun'26", cat_dist="Mumbai"),
            _rate_card_row(month_id="Jul'26", cat_dist="Pune"),
            _rate_card_row(service_name="TRUSTSEAL", service_id="TRUSTSEAL", month_id="Jun'26", cat_dist=""),
        ],
    }))
    assert catalog.list_cat_dist_for_service_month("MDC", "Jun'26") == ["Delhi", "Mumbai"]
    assert catalog.list_cat_dist_for_service_month("MDC", "Jul'26") == ["Pune"]
    assert catalog.list_cat_dist_for_service_month("TRUSTSEAL", "Jun'26") == []
    assert catalog.list_cat_dist_for_service_month("MDC", "Aug'26") == []
