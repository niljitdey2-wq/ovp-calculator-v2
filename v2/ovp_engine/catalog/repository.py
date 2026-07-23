"""CatalogRepository — the single biggest consolidation in the v2 rewrite.

Collapses 10 old-engine loaders (load_sheet_data, load_category_dump, plus the ColumnMap/
CategoryDumpMap resolve() side effects) and get_sheet_row/get_max_sheet_discount/
get_package_from_dump/get_remarks into one class, loaded + indexed once per PricingContext.
"""
from typing import Optional

from ..core.parsing import clean_str, parse_bool_flag, parse_num
from ..data.source import DataSource
from ..data import tables
from .models import (
    CategoryDumpEntry,
    Package,
    PromoDiscount,
    RateCardEntry,
    RenewalEligibility,
    Service,
    Tenure,
)


def _pkg_key(package_label: Optional[str]) -> Optional[str]:
    """Normalizes a package label for use as an index key: blank/None -> None."""
    v = clean_str(package_label)
    return v or None


class CatalogRepository:
    def __init__(self, source: DataSource):
        self._services: dict[str, Service] = {}
        for row in source.get_rows(tables.SERVICES):
            svc = Service(
                service_id=clean_str(row.get("service_id")),
                service_name=clean_str(row.get("service_name")),
                service_category=clean_str(row.get("service_category")),
                requires_category_name=parse_bool_flag(row.get("requires_category_name")),
                active=parse_bool_flag(row.get("active")),
            )
            if svc.service_name:
                self._services[svc.service_name] = svc

        self._tenures: dict[str, Tenure] = {}
        for row in source.get_rows(tables.TENURES):
            t = Tenure(
                tenure_id=clean_str(row.get("tenure_id")),
                tenure_label=clean_str(row.get("tenure_label")),
                tenure_days=int(parse_num(row.get("tenure_days")) or 0),
            )
            if t.tenure_label:
                self._tenures[t.tenure_label] = t

        self._packages: dict[str, Package] = {}
        for row in source.get_rows(tables.PACKAGES):
            p = Package(
                package_id=clean_str(row.get("package_id")),
                package_label=clean_str(row.get("package_label")),
                extra_discount_pct=parse_num(row.get("extra_discount_pct")) or 0.0,
            )
            if p.package_label:
                self._packages[p.package_label] = p

        self._rate_card_index: dict[tuple[str, str, str], list[RateCardEntry]] = {}
        for row in source.get_rows(tables.RATE_CARD):
            entry = RateCardEntry(
                service_name=clean_str(row.get("service_name")),
                service_id=clean_str(row.get("service_id")),
                tenure_label=clean_str(row.get("tenure_label")),
                tenure_id=clean_str(row.get("tenure_id")),
                package_label=_pkg_key(row.get("package_label")),
                package_id=clean_str(row.get("package_id")) or None,
                month_id=clean_str(row.get("month_id")),
                price=parse_num(row.get("price")) or 0.0,
                renewal_pct=parse_num(row.get("renewal_pct")),
                renewal_special_price=parse_num(row.get("renewal_special_price")),
                discount_on_map=parse_num(row.get("discount_on_map")),
                full_payment_disc=parse_num(row.get("full_payment_disc")),
                part_payment_disc=parse_num(row.get("part_payment_disc")),
                myr_applicable=parse_bool_flag(row.get("myr_applicable")),
                myr_discount=parse_num(row.get("myr_discount")),
                offer_20_eligible=parse_bool_flag(row.get("offer_20_eligible")),
                offer_33_eligible=parse_bool_flag(row.get("offer_33_eligible")),
                higher_or_lower=clean_str(row.get("higher_or_lower")),
                remarks_1=clean_str(row.get("remarks_1")),
                remarks_2=clean_str(row.get("remarks_2")),
                remarks_3=clean_str(row.get("remarks_3")),
                cat_dist=_pkg_key(row.get("cat_dist")),
            )
            key = (entry.service_name, entry.tenure_label, entry.month_id)
            self._rate_card_index.setdefault(key, []).append(entry)

        self._renewal_eligibility_index: dict[tuple[str, str, Optional[str], str], RenewalEligibility] = {}
        for row in source.get_rows(tables.RENEWAL_ELIGIBILITY):
            re_entry = RenewalEligibility(
                service_name=clean_str(row.get("service_name")),
                tenure_label=clean_str(row.get("tenure_label")),
                package_label=_pkg_key(row.get("package_label")),
                month_id=clean_str(row.get("month_id")),
                hike_eligible=parse_bool_flag(row.get("hike_eligible")),
                discounted_mrp_eligible=parse_bool_flag(row.get("discounted_mrp_eligible")),
            )
            key = (re_entry.service_name, re_entry.tenure_label, re_entry.package_label, re_entry.month_id)
            self._renewal_eligibility_index[key] = re_entry

        self._promo_index: dict[tuple[str, str, Optional[str], str], list[PromoDiscount]] = {}
        for row in source.get_rows(tables.PROMO_DISCOUNTS):
            svc_name = clean_str(row.get("service_name"))
            if not svc_name:
                continue  # tolerate the header-only/empty table that exists today
            promo = PromoDiscount(
                service_name=svc_name,
                tenure_label=clean_str(row.get("tenure_label")),
                package_label=_pkg_key(row.get("package_label")),
                month_id=clean_str(row.get("month_id")),
                discount_rank=int(parse_num(row.get("discount_rank")) or 0),
                discount_pct=parse_num(row.get("discount_pct")) or 0.0,
            )
            key = (promo.service_name, promo.tenure_label, promo.package_label, promo.month_id)
            self._promo_index.setdefault(key, []).append(promo)

        self._category_dump: dict[str, CategoryDumpEntry] = {}
        for row in source.get_rows(tables.CATEGORY_DUMP):
            cat_name = clean_str(row.get("category_name"))
            if not cat_name:
                continue
            entry = CategoryDumpEntry(
                category_name=cat_name,
                package_label=_pkg_key(row.get("package_label")),
                # package_id is unreliable in the live-migrated data (unresolved placeholder values) --
                # package_label is the trustworthy join key, kept here only for completeness/traceability.
                package_id=clean_str(row.get("package_id")) or None,
            )
            self._category_dump[cat_name] = entry

    # ── lookups ──────────────────────────────────────────────
    def service_requires_category_name(self, service_name: str) -> bool:
        """Replaces the hardcoded CATS_NEEDING_CATNAME category-level set with a per-service flag."""
        svc = self._services.get(service_name)
        return svc.requires_category_name if svc else False

    def get_service(self, service_name: str) -> Optional[Service]:
        return self._services.get(service_name)

    def get_tenure_days(self, tenure_label: str) -> Optional[int]:
        t = self._tenures.get(tenure_label)
        return t.tenure_days if t else None

    def get_package(self, package_label: str) -> Optional[Package]:
        return self._packages.get(_pkg_key(package_label)) if package_label else None

    def get_package_for_category_name(self, cat_name: str) -> Optional[Package]:
        """Replaces get_package_from_dump. Mirrors the old "Other"/blank escape-hatch handling:
        takes the raw cat_name selection (not the resolved free-text substitute)."""
        selected = clean_str(cat_name)
        if not selected or selected == "Other" or selected.startswith("—"):
            return None
        entry = self._category_dump.get(selected)
        if not entry or not entry.package_label:
            return None
        return self._packages.get(entry.package_label)

    def find_rate_card_entry(
        self,
        service_name: str,
        tenure_label: str,
        month_id: str,
        package_label: Optional[str] = None,
        cat_dist: Optional[str] = None,
    ) -> Optional[RateCardEntry]:
        """Replaces get_sheet_row. Exact month_id match -- Rate Card already has one explicit row
        per month, so the old ColumnMap.update_dynamic_keys chronological-fallback subsystem has
        no equivalent here; it's structurally obsolete, not reimplemented.
        package_label and cat_dist are both optional discriminators on top of the (service, tenure,
        month) index key -- when a row's cat_dist is set, it's a genuine composite-key dimension
        (like package_label), not just a display label. Preference order: exact match on both ->
        cat_dist alone -> package_label alone (existing behavior) -> first candidate. Rows that
        never set cat_dist are completely unaffected, since cd is falsy for them."""
        candidates = self._rate_card_index.get((service_name, tenure_label, month_id), [])
        if not candidates:
            return None
        pkg = _pkg_key(package_label)
        cd = _pkg_key(cat_dist)
        if pkg and cd:
            for c in candidates:
                if c.package_label == pkg and c.cat_dist == cd:
                    return c
        if cd:
            for c in candidates:
                if c.cat_dist == cd:
                    return c
        if pkg:
            for c in candidates:
                if c.package_label == pkg:
                    return c
        return candidates[0]

    def find_renewal_eligibility(self, entry: RateCardEntry) -> Optional[RenewalEligibility]:
        """1:1 join against a resolved Rate Card row by (service, tenure, package, month)."""
        key = (entry.service_name, entry.tenure_label, entry.package_label, entry.month_id)
        return self._renewal_eligibility_index.get(key)

    def max_promo_discount(self, entry: RateCardEntry) -> float:
        """Replaces get_max_sheet_discount. MAX(discount_pct) from Promo Discounts for this
        (service,tenure,package,month) -- no Discount-1..10 column scan, no hardcoded cap of 10."""
        key = (entry.service_name, entry.tenure_label, entry.package_label, entry.month_id)
        vals = []
        for p in self._promo_index.get(key, []):
            v = p.discount_pct
            if v is None or v <= 0:
                continue
            if v > 1:
                v = v / 100.0
            vals.append(v)
        return max(vals) if vals else 0.0

    def get_remarks(self, entry: Optional[RateCardEntry]) -> tuple[str, str, str]:
        if not entry:
            return "", "", ""
        return entry.remarks_1, entry.remarks_2, entry.remarks_3

    # ── catalog-browse queries (GUI dropdown support; not required by pricing) ──
    def list_categories(self) -> list[str]:
        return sorted({s.service_category for s in self._services.values() if s.service_category})

    def list_services_for_category(self, category: str) -> list[str]:
        return sorted({s.service_name for s in self._services.values() if s.service_category == category})

    def list_tenures_for_service(self, service_name: str) -> list[str]:
        return sorted({key[1] for key in self._rate_card_index.keys() if key[0] == service_name})

    def list_cat_dist_for_service_month(self, service_name: str, month_id: str) -> list[str]:
        """Distinct non-blank Cat/Dist values on offer for this service in this deal month --
        GUI dropdown support. Filtered by service + month (not tenure): a service that doesn't
        differentiate by Cat/Dist has no entry with cat_dist set, so this returns []."""
        values = set()
        for (svc, _tenure, month), entries in self._rate_card_index.items():
            if svc != service_name or month != month_id:
                continue
            for e in entries:
                if e.cat_dist:
                    values.add(e.cat_dist)
        return sorted(values)

    def list_category_dump_names(self) -> list[str]:
        """All known business Category Names (Category Dump tab) -- GUI autocomplete support for
        the Category Name field on STAR/LEADER/IM AD PRO-style deals."""
        return sorted(self._category_dump.keys())

    def list_service_tenure_labels(self, sep: str = " — ") -> list[str]:
        """Every real (service_name, tenure_label) pair on offer, as "{service}{sep}{tenure}"
        strings -- v2 has no baked "Service Concat w Tenure" column (unlike the old wide sheet),
        so this is generated at runtime for GUI autocomplete fields (Extension/Upsell running
        service) that need a single combined pick from a service+tenure pair. Callers split the
        result back into two fields on `sep`."""
        return sorted({f"{svc}{sep}{ten}" for svc, ten, _month in self._rate_card_index.keys()})
