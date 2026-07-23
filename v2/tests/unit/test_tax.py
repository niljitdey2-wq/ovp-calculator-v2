from ovp_engine.pricing.combo_engine import TrackItem
from ovp_engine.pricing.deal import DealInput
from ovp_engine.pricing.tax import apply_gst_tds, apply_payment_discount, apply_post_tax_cashback_spillover


def _item(index, subtotal, pay_disc=0.0):
    deal = DealInput(category="", service="Svc", tenure="1 Year", receipt_type="New Sale")
    return TrackItem(index=index, deal=deal, mrp=subtotal, subtotal=subtotal, note="", excess_credit=0.0, pay_disc=pay_disc)


def test_apply_payment_discount_only_when_positive():
    items = [_item(0, 10000.0, pay_disc=0.02), _item(1, 5000.0, pay_disc=0.0)]
    apply_payment_discount(items)
    assert items[0].subtotal == 9800.0
    assert "PayDisc 2.0%" in items[0].note
    assert items[1].subtotal == 5000.0
    assert items[1].note == ""


def test_apply_gst_tds_no_tds():
    items = [_item(0, 10000.0)]
    apply_gst_tds(items, tds=False)
    assert items[0].final_map == 11800.0
    assert "18% GST" in items[0].note
    assert "TDS" not in items[0].note


def test_apply_gst_tds_with_tds():
    items = [_item(0, 10000.0)]
    apply_gst_tds(items, tds=True)
    # +18% GST -2% TDS = 10000 + 1800 - 200 = 11600
    assert items[0].final_map == 11600.0
    assert "2% TDS" in items[0].note


def test_post_tax_cashback_spillover_largest_item_first_then_restores_index_order():
    items = [_item(0, 5000.0), _item(1, 10000.0)]
    apply_gst_tds(items, tds=False)  # final_map: 5900, 11800
    total_post_tax, warning = apply_post_tax_cashback_spillover(items, global_cb=6000.0)
    assert total_post_tax == 5900.0 + 11800.0
    assert warning is False
    # largest item (index 1, 11800) absorbs the cashback first
    assert items[0].index == 0 and items[1].index == 1  # order restored
    assert items[1].final_map == 11800.0 - 6000.0
    assert items[0].final_map == 5900.0


def test_post_tax_cashback_spillover_warns_when_exceeding_total():
    items = [_item(0, 1000.0)]
    apply_gst_tds(items, tds=False)  # final_map = 1180
    total_post_tax, warning = apply_post_tax_cashback_spillover(items, global_cb=5000.0)
    assert warning is True
    assert items[0].final_map == 0.0
