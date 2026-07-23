"""Frozen dataclasses mirroring the v2 workbook's catalog tabs (Services, Tenures, Packages,
Rate Card, Renewal Eligibility, Promo Discounts, Category Dump) 1:1, with types normalized
(Y/N -> bool, percents/numbers -> float)."""
from dataclasses import dataclass
from typing import Optional


@dataclass(frozen=True)
class Service:
    service_id: str
    service_name: str
    service_category: str
    requires_category_name: bool
    active: bool


@dataclass(frozen=True)
class Tenure:
    tenure_id: str
    tenure_label: str
    tenure_days: int


@dataclass(frozen=True)
class Package:
    package_id: str
    package_label: str
    extra_discount_pct: float


@dataclass(frozen=True)
class RateCardEntry:
    service_name: str
    service_id: str
    tenure_label: str
    tenure_id: str
    package_label: Optional[str]
    package_id: Optional[str]
    month_id: str
    price: float
    renewal_pct: Optional[float]
    renewal_special_price: Optional[float]
    discount_on_map: Optional[float]
    full_payment_disc: Optional[float]
    part_payment_disc: Optional[float]
    myr_applicable: bool
    myr_discount: Optional[float]
    offer_20_eligible: bool
    offer_33_eligible: bool
    higher_or_lower: str  # "Higher" | "Lower" -- v2 forbids blank, no silent default needed
    remarks_1: str
    remarks_2: str
    remarks_3: str
    cat_dist: Optional[str] = None  # part of the composite key alongside package_label -- blank = doesn't vary by Cat/Dist


@dataclass(frozen=True)
class RenewalEligibility:
    service_name: str
    tenure_label: str
    package_label: Optional[str]
    month_id: str
    hike_eligible: bool
    discounted_mrp_eligible: bool


@dataclass(frozen=True)
class PromoDiscount:
    service_name: str
    tenure_label: str
    package_label: Optional[str]
    month_id: str
    discount_rank: int
    discount_pct: float


@dataclass(frozen=True)
class CategoryDumpEntry:
    category_name: str
    package_label: Optional[str]
    package_id: Optional[str]
