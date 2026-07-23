"""Payment discount / GST-TDS / post-tax cashback spillover -- replaces the PAYMENT DISCOUNT,
TAX CALCULATION, and POST-TAX CASHBACK SPILLOVER inline blocks that used to live in price_order."""
from .combo_engine import TrackItem


def apply_payment_discount(items: list[TrackItem]) -> None:
    for item in items:
        if item.pay_disc > 0:
            item.subtotal = item.subtotal * (1 - item.pay_disc)
            item.note += f" - PayDisc {item.pay_disc * 100:.1f}%"


def apply_gst_tds(items: list[TrackItem], tds: bool) -> None:
    for item in items:
        subtotal = item.subtotal
        gst_amount = subtotal * 0.18
        tds_amount = (subtotal * 0.02) if tds else 0.0
        item.final_map = subtotal + gst_amount - tds_amount
        item.note += " + 18% GST"
        if tds:
            item.note += " - 2% TDS"


def apply_post_tax_cashback_spillover(items: list[TrackItem], global_cb: float) -> tuple[float, bool]:
    total_post_tax = sum(item.final_map for item in items)
    cb_remaining = global_cb
    cashback_warning = global_cb > total_post_tax and total_post_tax > 0

    items.sort(key=lambda x: x.final_map, reverse=True)
    for item in items:
        if cb_remaining <= 0:
            break
        if item.final_map > 0:
            deduct = min(item.final_map, cb_remaining)
            item.final_map -= deduct
            cb_remaining -= deduct
            if deduct > 0:
                item.note += f"  [Post-Tax CB: -{deduct:,.0f}]"
    items.sort(key=lambda x: x.index)

    return total_post_tax, cashback_warning
