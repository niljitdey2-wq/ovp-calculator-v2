"""DealInput -- one "Product Card" worth of user input. Frozen (request-scoped, immutable,
consistent with the rest of the redesign -- neither dataclass was ever mutated in place in the
old code anyway).

Interface change from the old engine, deliberate and necessary: the old `UpsellRunningService.svc`
and `DealInput.ext_run_svc` each held a single hand-typed "Service Concat w Tenure" string (e.g.
"IM STAR-1 Year"), because that's what the old wide Deal Price sheet baked into one column. v2 has
no such column -- Rate Card/Migration Matrix store service and tenure as separate fields -- so
reintroducing a concatenated string here would just resurrect the exact stringly-typed hack this
rewrite exists to remove. Both are split into explicit `service_name`/`tenure_label` pairs below.
This means the (out-of-scope-for-this-pass) GUI cutover will need to supply two fields instead of
one for upsell running services and Extension's current service; Non Pro to Pro Migration only
uses `ext_run_service_name` (its table has no tenure column, matching the old NonProMap's shape).
"""
from dataclasses import dataclass, fields
from typing import Optional

from ..core.errors import ValidationError


@dataclass(frozen=True)
class UpsellRunningService:
    service_name: str = ""
    tenure_label: str = ""
    ldp: str = ""
    start_date: str = ""  # DD/MM/YYYY
    end_date: str = ""    # DD/MM/YYYY
    adj_type: str = ""    # "" or "Tenure Adj"


@dataclass(frozen=True)
class DealInput:
    category: str
    service: str          # service_name
    tenure: str            # tenure_label
    receipt_type: str      # New Sale | Renewal | Upsell | Extension | Non Pro to Pro | Convert to MYR
    ldp: str = ""                        # Renewal / Convert to MYR: entered Last Deal price
    cat_name: str = ""                   # Category Name selection; "Other" triggers the custom-name escape hatch
    cat_name_other: str = ""             # free-text name typed when cat_name == "Other"
    cat_dist: str = ""
    last_deal_tenure: str = "1 Year"     # Convert to MYR: old tenure
    upsell_services: tuple[UpsellRunningService, ...] = ()  # used when receipt_type == "Upsell"
    ext_run_service_name: str = ""       # Extension / Non Pro to Pro: current running service
    ext_run_tenure_label: str = ""       # Extension only: current running service's tenure (Migration Matrix match)
    ext_ldp: str = ""                    # Extension / Non Pro to Pro: current LDP

    @classmethod
    def from_dict(cls, data: dict) -> "DealInput":
        """Fixed: validates keys against the dataclass's actual field set and raises a named
        ValidationError, instead of letting an unexpected key blow up as a bare TypeError from
        **data splatting."""
        data = dict(data)
        raw_upsells = data.pop("upsell_services", []) or []
        upsell_services = tuple(
            u if isinstance(u, UpsellRunningService) else UpsellRunningService(**u)
            for u in raw_upsells
        )
        valid_fields = {f.name for f in fields(cls)} - {"upsell_services"}
        unexpected = set(data.keys()) - valid_fields
        if unexpected:
            raise ValidationError(f"Unexpected DealInput field(s): {sorted(unexpected)}")
        return cls(upsell_services=upsell_services, **data)


def resolve_cat_name(deal: DealInput) -> str:
    """Mirrors the desktop app's 'Other' escape hatch for a free-text Category Name."""
    return deal.cat_name_other.strip() if deal.cat_name == "Other" else deal.cat_name
