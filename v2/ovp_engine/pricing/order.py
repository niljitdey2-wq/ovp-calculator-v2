"""Order assembly -- replaces price_order (~280 lines), shrunk to orchestration now that
combo/waterfall/tax logic is extracted into their own modules.

`ctx` is duck-typed here (not imported) to avoid a circular import with context.py, which itself
imports this module. It must expose: deal_month (str), month_index (MonthIndex), catalog
(CatalogRepository), combos (ComboRepository), matrix (MigrationMatrixRepository), nonpro
(NonProRepository), priority (PriorityRepository), offers (OffersRepository) -- exactly
PricingContext's shape.
"""
from datetime import date

from ..core.errors import ValidationError
from ..eligibility.combos import enumerate_matchings, find_combo_candidates
from .base_cost import effective_base_cost
from .combo_engine import pick_cheapest_track, price_track
from .deal import DealInput, resolve_cat_name
from .map_calculator import resolve_rate_card_entry
from .priority_waterfall import compute_preferred_overrides, eligible_offer_indices
from .tax import apply_gst_tds, apply_payment_discount, apply_post_tax_cashback_spillover
from .validation import validate_order


def _build_deal_row(ctx, deal: DealInput, receipt_type: str, global_proforma: str = "No") -> dict:
    """Replaces deal_to_dict. `cat_value` is always "" -- Category Value is confirmed dead and
    dropped from the v2 schema entirely (the old get_cat_value always returned "" in practice
    anyway, since the live sheet never had that column either)."""
    adj_2 = ""
    adj_3 = ""
    if receipt_type == "Upsell":
        if global_proforma == "Yes":
            final_ldp_str = "Global Proforma Adj Applied"
        else:
            upsell_strings = [
                f"{(u.service_name or '').strip()}-{(u.tenure_label or '').strip()} "
                f"(LDP: {(u.ldp or '').strip()} [{(u.adj_type or '').strip()}])"
                for u in deal.upsell_services
                if (u.service_name or "").strip() and not (u.service_name or "").strip().startswith("—")
            ]
            final_ldp_str = upsell_strings[0] if upsell_strings else ""
            adj_2 = upsell_strings[1] if len(upsell_strings) > 1 else ""
            adj_3 = upsell_strings[2] if len(upsell_strings) > 2 else ""
    elif receipt_type in ("Extension", "Non Pro to Pro"):
        svc_val = (deal.ext_run_service_name or "").strip()
        ldp_val = (deal.ext_ldp or "").strip()
        final_ldp_str = f"{svc_val} (LDP: {ldp_val}) [{receipt_type}]" if svc_val and not svc_val.startswith("—") else ""
    elif receipt_type in ("Renewal", "Convert to MYR"):
        final_ldp_str = (deal.ldp or "").strip()
    else:
        final_ldp_str = ""

    pkg = ctx.catalog.get_package_for_category_name(deal.cat_name)
    package_str = pkg.package_label if pkg else ""

    return {
        "category": deal.category,
        "service": deal.service,
        "tenure": deal.tenure,
        "ldp": final_ldp_str,
        "adj_svc_2": adj_2,
        "adj_svc_3": adj_3,
        "receipt_type": receipt_type,
        "cat_name": resolve_cat_name(deal),
        "cat_value": "",
        "cat_dist": (deal.cat_dist or "").strip(),
        "package": package_str,
        "last_deal_tenure": deal.last_deal_tenure if receipt_type == "Convert to MYR" else "",
        "proforma_adj": global_proforma if receipt_type == "Upsell" else "",
    }


def price_order(
    ctx,
    glid: str,
    deals: list[DealInput],
    payment_type: str = "Full",
    tds: bool = False,
    cashback: float = 0.0,
    global_proforma: str = "No",
    global_proforma_adj: float = 0.0,
    active_star_count: str = "0",
    active_pref_count: str = "0",
) -> dict:
    """Prices a full order (all deal cards). Raises ValidationError (message = validation errors
    joined by newlines) if the order is invalid."""
    errors = []
    if not glid:
        errors.append("GLID is required")
    elif not glid.isdigit() or int(glid) <= 0:
        errors.append("GLID must be a valid whole number (no decimals or letters)")
    if not deals:
        errors.append("Add at least one deal")
    if cashback < 0:
        errors.append("Cashback cannot be negative.")
    if global_proforma == "Yes" and global_proforma_adj < 0:
        errors.append("Proforma Adj Amount cannot be negative.")

    errors.extend(validate_order(ctx.catalog, deals, ctx.deal_month, global_proforma))
    if errors:
        raise ValidationError("\n".join(errors))

    global_cb = cashback
    global_adj_amt = global_proforma_adj if global_proforma == "Yes" else 0.0

    month_info = ctx.month_index.get(ctx.deal_month)
    deal_month_start: date = month_info.start_date if month_info else date.today()

    rows_cache = {i: resolve_rate_card_entry(ctx.catalog, deal, ctx.deal_month) for i, deal in enumerate(deals)}

    # --- IM STAR / PREFERRED PRIORITY WATERFALL ---
    target_indices = eligible_offer_indices(deals, rows_cache, ctx.offers, deal_month_start)

    def _base_cost_fn(i: int) -> float:
        entry = rows_cache.get(i)
        renewal_elig = ctx.catalog.find_renewal_eligibility(entry) if entry else None
        return effective_base_cost(
            ctx.catalog, ctx.matrix, ctx.month_index, entry, renewal_elig,
            deals[i], deals[i].receipt_type, ctx.deal_month, global_proforma,
        )

    preferred_overrides = compute_preferred_overrides(
        deals, rows_cache, target_indices, ctx.priority, _base_cost_fn,
        ctx.offers, deal_month_start, active_star_count, active_pref_count,
    )

    # --- COMBO DETECTION (multi-track mutually exclusive simulator) ---
    cart_pairs = {
        (rows_cache[i].service_name, rows_cache[i].tenure_label)
        for i in range(len(deals)) if rows_cache.get(i)
    }
    possible_pairs = []
    if global_cb <= 0:
        active_rules = ctx.combos.active_pairs_for_month(ctx.deal_month, ctx.month_index)
        possible_pairs = find_combo_candidates(cart_pairs, active_rules)

    all_matchings = enumerate_matchings(possible_pairs)
    track_dicts = []
    for matching in all_matchings:
        d_combo: dict = {}
        for pair_set, disc in matching:
            for s in pair_set:
                d_combo[s] = max(d_combo.get(s, 0.0), disc)
        track_dicts.append(d_combo)

    track_results = [
        price_track(
            deals, rows_cache, combo_dict, preferred_overrides,
            ctx.catalog, ctx.matrix, ctx.nonpro, ctx.month_index, ctx.deal_month,
            payment_type, global_cb, global_proforma, global_adj_amt,
        )
        for combo_dict in track_dicts
    ]
    deal_items = pick_cheapest_track(track_results)

    # --- PAYMENT DISCOUNT / TAX ---
    apply_payment_discount(deal_items)
    deal_items.sort(key=lambda x: x.index)
    apply_gst_tds(deal_items, tds)
    total_post_tax, cashback_warning = apply_post_tax_cashback_spillover(deal_items, global_cb)

    # --- FINAL ASSEMBLY ---
    cb_str = f"{cashback:,.0f}" if cashback else ""
    rows = []
    for item in deal_items:
        deal = item.deal
        i = item.index
        entry = rows_cache.get(i)
        r1, r2, r3 = ctx.catalog.get_remarks(entry)

        row_out = _build_deal_row(ctx, deal, deal.receipt_type, global_proforma)
        row_out["payment_type"] = payment_type
        row_out["tds"] = "Yes" if tds else "No"
        row_out["cashback"] = cb_str if i == 0 else ""

        if cashback_warning and i == 0:
            warn_msg = f"[WARNING: Cashback (Rs {global_cb:,.0f}) exceeded total Post-Tax MAP (Rs {total_post_tax:,.0f}).]"
            r1 = f"{warn_msg} {r1}".strip()
            item.note += " [Capped at 0]"

        row_out.update({
            "price": item.mrp, "map": item.final_map, "note": item.note,
            "remarks1": r1, "remarks2": r2, "remarks3": r3,
        })
        rows.append(row_out)

    total_mrp = sum(r["price"] for r in rows)
    total_map = sum(r["map"] for r in rows)
    if total_mrp >= 100000.0 and rows:
        existing_remark = rows[0].get("remarks1", "").strip()
        msg = "[OVERALL ORDER]: Eligible for 10% Cashback."
        rows[0]["remarks1"] = f"{msg} {existing_remark}" if existing_remark else msg

    # Smart date fetcher: exact date picked in the first Upsell row's end date.
    receipt_date = "N/A"
    for deal in deals:
        if deal.receipt_type == "Upsell" and deal.upsell_services:
            ed = (deal.upsell_services[0].end_date or "").strip()
            if ed:
                receipt_date = ed
                break

    return {
        "glid": glid,
        "receipt_date": receipt_date,
        "rows": rows,
        "total_mrp": total_mrp,
        "total_map": total_map,
        "cashback_warning": cashback_warning,
    }
