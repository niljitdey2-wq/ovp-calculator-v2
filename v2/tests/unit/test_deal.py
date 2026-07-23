import pytest

from ovp_engine.core.errors import ValidationError
from ovp_engine.pricing.deal import DealInput, UpsellRunningService, resolve_cat_name


def test_from_dict_round_trips_valid_fields():
    d = DealInput.from_dict({
        "category": "STAR", "service": "IM STAR Pro", "tenure": "1 Year", "receipt_type": "New Sale",
    })
    assert d.service == "IM STAR Pro"
    assert d.upsell_services == ()


def test_from_dict_rehydrates_upsell_services():
    d = DealInput.from_dict({
        "category": "", "service": "MDC", "tenure": "1 Year", "receipt_type": "Upsell",
        "upsell_services": [{"service_name": "SS", "tenure_label": "1 Year", "ldp": "10000"}],
    })
    assert len(d.upsell_services) == 1
    assert isinstance(d.upsell_services[0], UpsellRunningService)
    assert d.upsell_services[0].service_name == "SS"


def test_from_dict_raises_validation_error_on_unexpected_key():
    with pytest.raises(ValidationError):
        DealInput.from_dict({
            "category": "", "service": "MDC", "tenure": "1 Year", "receipt_type": "New Sale",
            "totally_unexpected_field": "boom",
        })


def test_resolve_cat_name_other_escape_hatch():
    d = DealInput(category="", service="MDC", tenure="1 Year", receipt_type="New Sale",
                  cat_name="Other", cat_name_other="  Custom Name  ")
    assert resolve_cat_name(d) == "Custom Name"


def test_resolve_cat_name_normal_selection():
    d = DealInput(category="", service="MDC", tenure="1 Year", receipt_type="New Sale",
                  cat_name="Cold Storage Plant")
    assert resolve_cat_name(d) == "Cold Storage Plant"
