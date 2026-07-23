"""Per-deal pricing orchestration. Replaces get_price and the ~360-line compute_map.

compute_map here delegates STEP 1 (base cost) to base_cost.compute_base_cost, the Non-Pro-to-Pro
discount showdown to eligibility.nonpro, Platinum stacking to
catalog.get_package_for_category_name(...).extra_discount_pct (was: hardcoded `* 0.10`), Ad-Pro
detection stays a substring match on the deal's own service/category text (matches the old
code -- it was never a catalog lookup), and STEP 2 to upsell_credit.compute_upsell_credit. This
function's own body is layering/sequencing, not six business concerns reimplemented inline.
"""
from dataclasses import dataclass
from typing import Optional

from ..catalog.models import RateCardEntry
from ..catalog.repository import CatalogRepository
from ..core.months import MonthIndex
from ..eligibility.migration_matrix import MigrationMatrixRepository
from ..eligibility.nonpro import NonProRepository
from .base_cost import compute_base_cost
from .deal import DealInput
from .policy import is_strict_base_month
from .upsell_credit import compute_upsell_credit


@dataclass(frozen=True)
class MapResult:
    mrp: float
    payable_amount: float
    note: str
    excess_credit: float
    pay_disc: float


def _resolve_package_label(catalog: CatalogRepository, deal: DealInput) -> Optional[str]:
    if not catalog.service_requires_category_name(deal.service):
        return None
    pkg = catalog.get_package_for_category_name(deal.cat_name)
    return pkg.package_label if pkg else None


def resolve_rate_card_entry(catalog: CatalogRepository, deal: DealInput, deal_month: str) -> Optional[RateCardEntry]:
    """Replaces get_sheet_row's call-site contract: resolves the package preference (per-service,
    via Services.requires_category_name) before delegating to CatalogRepository.find_rate_card_entry.
    Every pricing path (get_price, compute_map, order.py, validation.py, the GUI) funnels through
    this one function, so passing deal.cat_dist here is what makes Cat/Dist a real rate-card
    discriminator everywhere at once."""
    package_label = _resolve_package_label(catalog, deal)
    return catalog.find_rate_card_entry(
        deal.service, deal.tenure, deal_month, package_label=package_label, cat_dist=deal.cat_dist
    )


def get_price(catalog: CatalogRepository, deal: DealInput, deal_month: str) -> float:
    entry = resolve_rate_card_entry(catalog, deal, deal_month)
    return entry.price if entry else 0.0


def compute_map(
    catalog: CatalogRepository,
    matrix: MigrationMatrixRepository,
    nonpro: NonProRepository,
    months: MonthIndex,
    deal: DealInput,
    receipt_type: str,
    deal_month: str,
    promo_override: Optional[float] = None,
    global_payment: str = "Full",
    global_cb: float = 0.0,
    apply_combo_math: bool = False,
    combo_discount: float = 0.0,
    global_proforma: str = "No",
) -> MapResult:
    entry = resolve_rate_card_entry(catalog, deal, deal_month)
    if entry is None:
        return MapResult(0.0, 0.0, "", 0.0, 0.0)

    mrp = entry.price
    svc_lower = deal.service.strip().lower()
    note = ""

    # --- Platinum / Ad-Pro detection ---
    platinum_pkg = catalog.get_package_for_category_name(deal.cat_name)
    is_platinum = bool(platinum_pkg) and platinum_pkg.package_label.strip().lower() == "platinum"
    platinum_extra_pct = platinum_pkg.extra_discount_pct if is_platinum else 0.0
    # Ad-Pro detection is a plain substring match on the deal's own text, exactly as before --
    # never a catalog lookup, so it isn't affected by Services.service_category at all.
    is_ad_pro = ("im ad pro" in svc_lower) or ("im ad pro" in deal.category.strip().lower())

    sheet_max_disc = min(1.0, (entry.discount_on_map or 0.0) + catalog.max_promo_discount(entry))

    used_override = promo_override is not None
    if is_ad_pro:
        max_promo_disc = 0.0
        apply_combo_math = False
    elif promo_override is not None:
        max_promo_disc = promo_override
    else:
        max_promo_disc = sheet_max_disc

    renewal_elig = catalog.find_renewal_eligibility(entry)

    # --- STEP 1: BASE COST ---
    matrix_flat_tradein = False
    if apply_combo_math and combo_discount > 0:
        base_cost = mrp
        note_prefix = f"Combo Base {base_cost:,.0f}"
        allow_promo = False
    else:
        result = compute_base_cost(
            catalog, matrix, months, entry, renewal_elig, deal, receipt_type, deal_month,
            renewal_discount_rate=max_promo_disc, global_proforma=global_proforma,
        )
        base_cost, note_prefix = result.base_cost, result.note_prefix
        allow_promo = False if is_ad_pro else result.allow_promo
        matrix_flat_tradein = result.matrix_flat_tradein

        if receipt_type == "Convert to MYR":
            myr_disc_val = entry.myr_discount or 0.0
            if myr_disc_val > 0:
                base_cost = base_cost * (1.0 - myr_disc_val)
                note_prefix += f" - MYR Promo {myr_disc_val * 100:.0f}%"

    # --- STRICT BASE PRICE ENFORCEMENT (Sep'26 onward) ---
    is_strict_base = is_strict_base_month(deal_month)
    if is_strict_base:
        if receipt_type != "Convert to MYR":
            base_cost = mrp
            note_prefix = f"Base MRP {mrp:,.0f}"
        apply_combo_math = False
        allow_promo = False
        promo_override = None

    # --- APPLY PROMO BLOCK ---
    if apply_combo_math and combo_discount > 0:
        promo_price = base_cost * (1.0 - combo_discount)
        note += f"{note_prefix} - Combo Discount {combo_discount * 100:.0f}%"
    else:
        if not allow_promo:
            max_promo_disc = 0.0

        np2p_note = ""
        if receipt_type == "Non Pro to Pro" and not is_strict_base:
            rule = nonpro.find_rule(deal.ext_run_service_name, deal.service, deal_month, months)
            np2p_disc = rule.discount_on_map if rule else 0.0
            if rule:
                np2p_note = " [Remaining Days Retained 1:1]"
            if np2p_disc > max_promo_disc:
                max_promo_disc = np2p_disc
                used_override = True
                note_prefix = f"NP2P Base {base_cost:,.0f}"

        promo_price = base_cost * (1.0 - max_promo_disc)

        if max_promo_disc > 0:
            if used_override:
                note += f"{note_prefix} - Promo {max_promo_disc * 100:.0f}%"
            else:
                note += f"{note_prefix} - Promo {max_promo_disc * 100:.1f}%"
        else:
            if not allow_promo:
                note += f"{note_prefix} [No Promos Allowed]"
            elif promo_override == 0.0:
                note += f"{note_prefix} - Preferred (0% Disc)"
            else:
                note += f"{note_prefix}"

        if is_platinum and not is_strict_base:
            promo_price = max(0.0, promo_price - (base_cost * platinum_extra_pct))
            note += f" - Platinum Flat {platinum_extra_pct * 100:.0f}%"

        note += np2p_note

    # --- STEP 2: PRO-RATA CREDIT (Upsell trade-in) ---
    credit_amount = 0.0
    if receipt_type == "Upsell":
        if global_proforma == "Yes":
            note += " [Global Proforma Adj Applied]"
        else:
            credit_result = compute_upsell_credit(catalog, entry, deal, base_cost, matrix_flat_tradein)
            credit_amount = credit_result.credit_amount
            if credit_amount > 0:
                note += f" - Total Credit {credit_amount:,.0f}"
            if credit_result.notes:
                note += " " + " + ".join(credit_result.notes)

    excess_credit = 0.0
    if credit_amount > promo_price:
        excess_credit = credit_amount - promo_price
        payable_amount = 0.0
    else:
        payable_amount = promo_price - credit_amount

    # --- Payment-discount percentage (applied by pricing/tax.py at the order level) ---
    raw_pay_disc = 0.0
    if global_payment == "Full":
        raw_pay_disc = entry.full_payment_disc or 0.0
    elif global_payment == "Part":
        raw_pay_disc = entry.part_payment_disc or 0.0
    base_pay_disc = min(1.0, (raw_pay_disc / 100.0 if raw_pay_disc > 1 else raw_pay_disc))

    # Cashback rule: force to 2% ONLY IF the item is normally eligible for a payment discount.
    if global_cb > 0:
        pay_disc = 0.02 if base_pay_disc > 0 else 0.0
    else:
        pay_disc = base_pay_disc

    return MapResult(mrp, payable_amount, note, excess_credit, pay_disc)
