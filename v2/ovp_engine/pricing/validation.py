"""Order validation -- replaces validate_order."""
from datetime import datetime

from ..catalog.repository import CatalogRepository
from ..core.parsing import parse_num
from .deal import DealInput, resolve_cat_name
from .map_calculator import resolve_rate_card_entry


def validate_order(
    catalog: CatalogRepository, deals: list[DealInput], deal_month: str, global_proforma: str = "No"
) -> list[str]:
    """Per-deal field validation. Returns a list of human-readable error strings (empty if valid)."""
    errors: list[str] = []
    for i, deal in enumerate(deals):
        if not deal.category:
            errors.append(f"Deal {i + 1}: select a Category")
        if not deal.service or deal.service.startswith("—"):
            errors.append(f"Deal {i + 1}: select a Product")
        if not deal.tenure:
            errors.append(f"Deal {i + 1}: select a Tenure")
        if not deal.receipt_type:
            errors.append(f"Deal {i + 1}: select a Receipt Type")
        # Replaces the hardcoded CATS_NEEDING_CATNAME category-level set with the per-service flag.
        if catalog.service_requires_category_name(deal.service) and not resolve_cat_name(deal).strip():
            errors.append(f"Deal {i + 1}: select a Category Name")

        if deal.receipt_type in ("Renewal", "Convert to MYR"):
            ldp_val = str(deal.ldp or "").strip()
            if not ldp_val or parse_num(ldp_val) is None:
                errors.append(f"Deal {i + 1}: enter a valid Last Deal (Rs) amount")

        if deal.receipt_type == "Convert to MYR":
            entry = resolve_rate_card_entry(catalog, deal, deal_month)
            if entry and not entry.myr_applicable:
                errors.append(
                    f"Deal {i + 1}: '{deal.service}' is not authorized for MYR Conversion in {deal_month}"
                )

        if deal.receipt_type == "Upsell" and global_proforma != "Yes":
            if not deal.upsell_services:
                errors.append(f"Deal {i + 1}: add at least one running service")
            for idx, u in enumerate(deal.upsell_services):
                s_val, l_val = (u.service_name or "").strip(), (u.ldp or "").strip()
                rd_val, ed_val = (u.start_date or "").strip(), (u.end_date or "").strip()
                if not s_val or s_val.startswith("—"):
                    errors.append(f"Deal {i + 1} (Svc {idx + 1}): select Svc")
                if not l_val:
                    errors.append(f"Deal {i + 1} (Svc {idx + 1}): enter LDP")
                if not rd_val:
                    errors.append(f"Deal {i + 1} (Svc {idx + 1}): enter Start Date")
                else:
                    try:
                        datetime.strptime(rd_val, "%d/%m/%Y")
                    except ValueError:
                        errors.append(f"Deal {i + 1} (Svc {idx + 1}): Start Date must be DD/MM/YYYY")
                if rd_val and ed_val and "DD/MM" not in rd_val and "DD/MM" not in ed_val:
                    try:
                        if datetime.strptime(ed_val, "%d/%m/%Y") < datetime.strptime(rd_val, "%d/%m/%Y"):
                            errors.append(f"Deal {i + 1} (Svc {idx + 1}): End Date cannot be before Start Date!")
                    except (ValueError, TypeError):
                        pass
    return errors
