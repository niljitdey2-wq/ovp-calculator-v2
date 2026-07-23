"""THE single base-cost implementation: Matrix-check -> Renewal-showdown -> Convert-to-MYR
pro-rata scaling. Consolidates get_effective_base_cost (old engine :818-921) and compute_map's
STEP 1 (:955-1136) -- previously two independently-maintained copies of the same algorithm with
real drift risk (get_effective_base_cost never applied the MYR-promo adjustment that compute_map's
copy did). Both callers now call this exact function; there is no second implementation anywhere
in this package.

The one deliberate parameterization that lets one function serve both callers correctly:
`renewal_discount_rate` -- the discount rate used for the Renewal showdown's "discounted MRP"
candidate. The real pricing path (map_calculator.compute_map) resolves this from whatever promo
override/combo/ad-pro state is active for the order; the priority-waterfall tie-breaker
(`effective_base_cost`) always passes the Rate Card row's own natural max discount, matching the
old get_effective_base_cost exactly (it predates promo overrides existing at all, since it's used
to help decide who *gets* those overrides in the first place).

The MYR-specific promo discount (`entry.myr_discount`) is deliberately NOT applied inside this
function -- get_effective_base_cost never applied it either. map_calculator.compute_map applies
it as its own explicit extra step after calling this, on top of the shared base cost.
"""
from dataclasses import dataclass
from datetime import datetime
from typing import Optional

from ..catalog.models import RateCardEntry, RenewalEligibility
from ..catalog.repository import CatalogRepository
from ..core.months import MonthIndex
from ..core.parsing import parse_num
from ..eligibility.migration_matrix import MigrationMatrixRepository
from .deal import DealInput


@dataclass(frozen=True)
class BaseCostResult:
    base_cost: float
    note_prefix: str
    allow_promo: bool
    matrix_flat_tradein: bool
    matrix_triggered: bool


def _days_consumed(start_date_str: str, end_date_str: str) -> Optional[int]:
    try:
        s = datetime.strptime(start_date_str, "%d/%m/%Y")
        e = datetime.strptime(end_date_str, "%d/%m/%Y")
        return (e - s).days
    except (ValueError, TypeError):
        return None


def _parse_tenure_years(deal: DealInput) -> tuple[int, int]:
    old_y_str = deal.last_deal_tenure.split()[0] if deal.last_deal_tenure else "1"
    new_y_str = deal.tenure.split()[0] if deal.tenure else old_y_str
    try:
        old_yrs = max(1, int(old_y_str))
    except (ValueError, IndexError):
        old_yrs = 1
    try:
        new_yrs = max(1, int(new_y_str))
    except (ValueError, IndexError):
        new_yrs = 1
    return old_yrs, new_yrs


def compute_base_cost(
    catalog: CatalogRepository,
    matrix: MigrationMatrixRepository,
    months: MonthIndex,
    entry: RateCardEntry,
    renewal_elig: Optional[RenewalEligibility],
    deal: DealInput,
    receipt_type: str,
    deal_month: str,
    renewal_discount_rate: float = 0.0,
    global_proforma: str = "No",
) -> BaseCostResult:
    mrp = entry.price
    ldp_raw = (deal.ldp or "").strip()
    ldp = parse_num(ldp_raw) if ldp_raw else 0.0

    if receipt_type == "New Sale":
        return BaseCostResult(mrp, f"Base {mrp:,.0f}", allow_promo=True, matrix_flat_tradein=False, matrix_triggered=False)

    matrix_triggered = False
    matrix_flat_tradein = False
    base_cost = mrp
    allow_promo = True
    note_prefix = ""

    # --- MATRIX CHECK (Upsell, Extension, Renewal) ---
    if receipt_type in ("Upsell", "Extension", "Renewal"):
        run_service_name, run_tenure_label = "", ""
        u_ldp = 0.0
        days_consumed = None

        if receipt_type == "Renewal":
            run_service_name, run_tenure_label = entry.service_name, entry.tenure_label  # old service = new service
            u_ldp = ldp
        elif receipt_type == "Extension":
            run_service_name = (deal.ext_run_service_name or "").strip()
            run_tenure_label = (deal.ext_run_tenure_label or "").strip()
            u_ldp = parse_num(deal.ext_ldp) or 0.0
        elif receipt_type == "Upsell" and global_proforma == "No" and deal.upsell_services:
            first = deal.upsell_services[0]
            run_service_name = (first.service_name or "").strip()
            run_tenure_label = (first.tenure_label or "").strip()
            u_ldp = parse_num(first.ldp) or 0.0
            days_consumed = _days_consumed((first.start_date or "").strip(), (first.end_date or "").strip())

        matrix_rule = matrix.find_rule(
            run_service_name, run_tenure_label, entry.service_name, entry.tenure_label,
            ldp=u_ldp, days_consumed=days_consumed, month_id=deal_month, months=months,
        )

        if matrix_rule:
            matrix_triggered = True
            if matrix_rule.path == "SPECIAL_PRICE":
                sp = matrix_rule.pricing_value
                if sp:
                    base_cost = sp
                    allow_promo = False
                    note_prefix = f"Matrix Flat Rate Base {base_cost:,.0f}"
                    matrix_flat_tradein = receipt_type != "Renewal"
                else:
                    base_cost = mrp
                    note_prefix = f"New Svc Base {base_cost:,.0f}"
            elif matrix_rule.path == "DISCOUNT_ON_BASE":
                dp = matrix_rule.pricing_value
                if dp:
                    base_cost = mrp * (1.0 - dp)
                    allow_promo = False
                    note_prefix = f"Matrix Base {base_cost:,.0f} (-{dp * 100:.0f}%)"
                else:
                    base_cost = mrp
                    note_prefix = f"New Svc Base {base_cost:,.0f}"
            else:
                base_cost = mrp
                note_prefix = f"New Svc Base {base_cost:,.0f}"

    # --- RENEWAL SHOWDOWN / CONVERT-TO-MYR / plain New-Svc base (if Matrix didn't trigger) ---
    if not matrix_triggered:
        if receipt_type == "Renewal":
            take_higher = "higher" in entry.higher_or_lower.strip().lower()
            # A missing Renewal Eligibility join defaults to the old blank-Renewal-Path fallback:
            # hike disallowed, discounted-MRP allowed -- shouldn't happen in practice (v2 coverage
            # is 1:1 with Rate Card) but kept for defensive parity with old behavior.
            allow_hike = renewal_elig.hike_eligible if renewal_elig else False
            allow_discount = renewal_elig.discounted_mrp_eligible if renewal_elig else True

            discounted_mrp = mrp * (1.0 - renewal_discount_rate)
            valid_prices = []
            if allow_discount:
                valid_prices.append(discounted_mrp)
            if entry.renewal_special_price is not None:
                valid_prices.append(entry.renewal_special_price)
            if allow_hike and ldp > 0 and entry.renewal_pct is not None:
                valid_prices.append(ldp * (1 + entry.renewal_pct))
            if not valid_prices:
                valid_prices = [mrp]

            winner = max(valid_prices) if take_higher else min(valid_prices)
            comp_text = "Highest" if take_higher else "Lowest"

            if abs(winner - discounted_mrp) < 0.01 and allow_discount:
                base_cost = mrp
                allow_promo = True
                if renewal_discount_rate > 0:
                    note_prefix = f"MRP Base {base_cost:,.0f} ({comp_text} path won: Disc. MRP)"
                else:
                    note_prefix = f"MRP Base {base_cost:,.0f} ({comp_text} path won)"
            elif entry.renewal_special_price is not None and abs(winner - entry.renewal_special_price) < 0.01:
                base_cost = winner
                allow_promo = False
                note_prefix = f"Special Price Base {base_cost:,.0f} ({comp_text} path won)"
            else:
                base_cost = winner
                allow_promo = False
                note_prefix = f"Hiked LDP Base {base_cost:,.0f} ({comp_text} path won)"

        elif receipt_type == "Convert to MYR":
            take_higher = "higher" in entry.higher_or_lower.strip().lower()
            valid_prices = [mrp]
            if entry.renewal_special_price is not None:
                valid_prices.append(entry.renewal_special_price)
            if ldp > 0 and entry.renewal_pct is not None:
                valid_prices.append(ldp * (1 + entry.renewal_pct))
            base_ren_cost = max(valid_prices) if take_higher else min(valid_prices)
            allow_promo = False

            old_yrs, new_yrs = _parse_tenure_years(deal)
            base_cost = (base_ren_cost / old_yrs) * new_yrs
            note_prefix = (
                f"[MYR Conversion: {old_yrs}Yr to {new_yrs}Yr] "
                f"Base {base_ren_cost:,.0f} / {old_yrs} x {new_yrs} = {base_cost:,.0f}"
            )

        else:
            base_cost = mrp
            if receipt_type == "Extension":
                note_prefix = f"New Svc Base {base_cost:,.0f} [Extension]"
            elif receipt_type == "Non Pro to Pro":
                note_prefix = f"New Svc Base {base_cost:,.0f} [Non Pro to Pro]"
            else:
                note_prefix = f"New Svc Base {base_cost:,.0f}"

    return BaseCostResult(base_cost, note_prefix, allow_promo, matrix_flat_tradein, matrix_triggered)


def effective_base_cost(
    catalog: CatalogRepository,
    matrix: MigrationMatrixRepository,
    months: MonthIndex,
    entry: Optional[RateCardEntry],
    renewal_elig: Optional[RenewalEligibility],
    deal: DealInput,
    receipt_type: str,
    deal_month: str,
    global_proforma: str = "No",
) -> float:
    """Replaces get_effective_base_cost. Used ONLY as the priority-waterfall tie-breaker cost --
    always uses the Rate Card row's own natural max discount (never a promo override), since this
    runs before overrides are decided.

    Note: the old get_effective_base_cost had an explicit early-return short-circuit for
    receipt=="Upsell" and global_proforma=="Yes" (`return mrp`). It's NOT reproduced here as a
    special case because it's redundant, not skipped: with global_proforma=="Yes", compute_base_cost's
    own Upsell branch never populates a running-service pair (that requires global_proforma=="No"),
    so its Migration Matrix lookup gets blank inputs, finds no rule, and falls through to the
    plain `base_cost = mrp` branch anyway -- same numeric answer via the general path, verified
    by tracing both old implementations for this exact scenario."""
    if entry is None:
        return 0.0
    renewal_discount_rate = min(1.0, (entry.discount_on_map or 0.0) + catalog.max_promo_discount(entry))
    result = compute_base_cost(
        catalog, matrix, months, entry, renewal_elig, deal, receipt_type, deal_month,
        renewal_discount_rate=renewal_discount_rate, global_proforma=global_proforma,
    )
    return result.base_cost
