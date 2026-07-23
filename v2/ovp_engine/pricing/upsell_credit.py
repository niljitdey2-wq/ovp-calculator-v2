"""Upsell trade-in credit -- replaces compute_map's STEP 2 (old engine :1195-1261): per-running-
service pro-rata trade-in credit, Star/Leader-3yr 100%-credit special case, matrix-flat trade-in,
same-service-Pro-upgrade override (0 credit, 1:1 day retention), and Tenure-Adj day conversion.

Correctness improvement over the old inline version: `run_tenure_days` now comes from
catalog.get_tenure_days(u.tenure_label) -- a fact on the Tenures table, independent of whether the
running (old) service still has a current-month Rate Card row. The old code scanned
ctx.sheet_data for a row matching the running service's concat string and silently fell back to a
hardcoded 365 days if that row no longer existed (e.g. a retired service) -- a real, if narrow,
correctness gap the schema fix removes structurally rather than papering over.
"""
from dataclasses import dataclass, field
from datetime import datetime
from typing import Optional

from ..catalog.models import RateCardEntry
from ..catalog.repository import CatalogRepository
from ..core.parsing import parse_num
from .deal import DealInput

_STAR_LEADER_SERVICES = ("im star", "im leader", "preferred star", "preferred leader")


@dataclass(frozen=True)
class UpsellCreditResult:
    credit_amount: float
    notes: list = field(default_factory=list)


def _days_consumed_minus_grace(start_date_str: str, end_date_str: str) -> Optional[int]:
    try:
        s = datetime.strptime(start_date_str, "%d/%m/%Y")
        e = datetime.strptime(end_date_str, "%d/%m/%Y")
        return max(0, (e - s).days - 8)
    except (ValueError, TypeError):
        return None


def compute_upsell_credit(
    catalog: CatalogRepository,
    entry: RateCardEntry,
    deal: DealInput,
    base_cost: float,
    matrix_flat_tradein: bool,
) -> UpsellCreditResult:
    svc_lower = deal.service.strip().lower()
    ten_lower = deal.tenure.strip().lower()
    new_base = entry.service_name.strip().lower()
    new_base_no_pro = new_base.replace("pro", "").strip()

    credit_amount = 0.0
    notes: list[str] = []

    for u in deal.upsell_services:
        run_svc_name = (u.service_name or "").strip()
        run_tenure_label = (u.tenure_label or "").strip()
        display = f"{run_svc_name}-{run_tenure_label}" if run_tenure_label else run_svc_name
        u_ldp = parse_num(u.ldp) or 0.0

        run_tenure_days = max(1, catalog.get_tenure_days(run_tenure_label) or 365)

        effective_days_used = run_tenure_days
        days_consumed = 0
        dc = _days_consumed_minus_grace((u.start_date or "").strip(), (u.end_date or "").strip())
        if dc is not None:
            days_consumed = dc
            effective_days_used = dc

        old_base = run_svc_name.lower()
        is_new_sl_3yr = any(s in svc_lower for s in _STAR_LEADER_SERVICES) and ("3" in ten_lower)
        is_old_sl_1yr = any(s in old_base for s in _STAR_LEADER_SERVICES) and (run_tenure_days <= 366)
        is_same_svc_pro_upgrade = ("pro" not in old_base) and ("pro" in new_base) and (new_base_no_pro == old_base)

        if matrix_flat_tradein:
            notes.append(f"[{run_svc_name.upper()} -> Flat Matrix Swap Applied]")
        elif is_same_svc_pro_upgrade:
            remaining_days = max(0, run_tenure_days - days_consumed)
            notes.append(f"[{old_base.upper()} -> Pro: +{remaining_days} Days Retained 1:1]")
        elif is_new_sl_3yr and is_old_sl_1yr and effective_days_used <= 120 and u_ldp > 0:
            credit_amount += u_ldp
            notes.append(f"[{display} 100% Cr: {u_ldp:,.0f}]")
        elif u_ldp > 0 and days_consumed >= 0:
            old_daily_rate = u_ldp / run_tenure_days
            amount_consumed = days_consumed * old_daily_rate
            c_amt = max(0.0, u_ldp - amount_consumed)
            if u.adj_type == "Tenure Adj":
                new_td = catalog.get_tenure_days(entry.tenure_label) or 365
                new_daily_rate = base_cost / new_td if new_td > 0 else 1.0
                extra_days = int(c_amt / new_daily_rate)
                notes.append(f"[{display} -> +{extra_days} Days Added]")
            else:
                credit_amount += c_amt
                notes.append(f"[{display} ProRata: {c_amt:,.0f}]")

    return UpsellCreditResult(credit_amount=credit_amount, notes=notes)
