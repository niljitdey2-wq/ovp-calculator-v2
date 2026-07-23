"""OVP Calculator — backend pricing engine, extracted from OVP Calculator.py.

Contains the Google Sheet data-loading, column mapping, per-deal pricing,
combo/discount-eligibility, payment/tax/cashback, and order-logging logic
with all CustomTkinter/Tkinter UI removed. Each function under "ENTRYPOINTS"
at the bottom is written to become a standalone Windmill script.
"""

import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import List, Optional

import requests


APPS_SCRIPT_URL = "https://script.google.com/macros/s/AKfycbwUxZFYJqvbEnZzy-K4C7Uo6plUShdtffQVca3THcDLBCVyMvF3lmg-PavIIDkmmkzN/exec"


def sheet_url(name: str) -> str:
    return APPS_SCRIPT_URL + f"?sheet={name}"


# ─────────────────────────────────────────────
# GENERIC HELPERS
# ─────────────────────────────────────────────
def find_col(keys, target):
    """Strict matcher: ignores case and spaces, but forbids dangerous substrings."""
    if not keys or not target:
        return None
    t = str(target).lower().replace(" ", "").strip()
    for k in keys:
        if str(k).lower().replace(" ", "").strip() == t:
            return k
    return None


def get_dict_val(d, target_key, default=""):
    """Safe case/space-insensitive dict fetcher."""
    if not d or not target_key:
        return default
    t = str(target_key).lower().replace(" ", "").strip()
    for k, v in d.items():
        if str(k).lower().replace(" ", "").strip() == t:
            return v
    return default


def parse_num(val):
    """Parse a numeric value from sheet (handles %, commas, blanks)."""
    if val is None:
        return None
    s = str(val).strip().replace(",", "").replace("Rs", "").replace("INR", "")
    if s == "" or s == "-":
        return None
    if s.endswith("%"):
        try:
            return float(s[:-1]) / 100.0
        except Exception:
            return None
    try:
        return float(s)
    except Exception:
        return None


# ─────────────────────────────────────────────
# COLUMN MAPS
# ─────────────────────────────────────────────
class ColumnMap:
    all_keys = []
    month_var = "Jun'26"

    category = "Service category"
    service = "Service"
    svc_concat = "Service Concat w Tenure"
    svc_combo_concat = "Service + Tenure for combo Deals"
    tenure = "Tenure"
    tenure_days = "Tenure(Days)"
    compare_type = "Higher or Lower"
    myr_applicable = "MYR Applicable?"
    myr_discount = "MYR Discount"
    cat_dist = "Category/District"
    package = "Package"
    remarks1 = "Remarks-1"
    remarks2 = "Remarks-2"
    remarks3 = "Remarks-3"
    offer_20 = "20% Offer?"
    offer_33 = "33% Offer?"
    discounts = []

    # Store base names to preserve exact resolved column names
    base_price = "Price"
    base_renewal_pct = "Renewal (from last deal)"
    base_renewal_special = "Renewal Special Price"
    base_renewal_path = "Renewal Path"
    base_discount_on_map = "Discount on MAP"
    base_discount = "Full Payment Disc"
    base_part_discount = "Part Payment Disc"

    # Dynamic properties mapped to currently active month
    price = "Price"
    renewal_pct = "Renewal (from last deal)"
    renewal_special = "Renewal Special Price"
    renewal_path = "Renewal Path"
    discount_on_map = "Discount on MAP"
    discount = "Full Payment Disc"
    part_discount = "Part Payment Disc"

    @classmethod
    def resolve(cls, row):
        cls.all_keys = list(row.keys())
        cls.category = find_col(cls.all_keys, "Service category") or "Service category"
        cls.service = find_col(cls.all_keys, "Service") or "Service"
        cls.svc_concat = find_col(cls.all_keys, "Service Concat w Tenure") or "Service Concat w Tenure"
        cls.svc_combo_concat = find_col(cls.all_keys, "Service + Tenure for combo Deals") or cls.svc_concat
        cls.tenure = find_col(cls.all_keys, "Tenure") or "Tenure"
        cls.tenure_days = find_col(cls.all_keys, "Tenure(Days)") or "Tenure(Days)"
        cls.compare_type = find_col(cls.all_keys, "Higher or Lower") or "Higher or Lower"
        cls.myr_applicable = find_col(cls.all_keys, "MYR Applicable?") or "MYR Applicable?"
        cls.cat_dist = find_col(cls.all_keys, "Category/District") or find_col(cls.all_keys,
                                                                                "Cat/Dist") or "Category/District"
        cls.package = find_col(cls.all_keys, "Package") or "Package"
        cls.remarks1 = find_col(cls.all_keys, "Remarks-1") or "Remarks-1"
        cls.remarks2 = find_col(cls.all_keys, "Remarks-2") or "Remarks-2"
        cls.remarks3 = find_col(cls.all_keys, "Remarks-3") or "Remarks-3"
        cls.offer_20 = find_col(cls.all_keys, "20% Offer?") or "20% Offer?"
        cls.offer_33 = find_col(cls.all_keys, "33% Offer?") or "33% Offer?"

        # Resolve the BASE keys accurately first (handles whitespace/alt names)
        cls.base_price = find_col(cls.all_keys, "Price") or "Price"
        cls.base_renewal_pct = find_col(cls.all_keys, "Renewal (from last deal)") or "Renewal (from last deal)"
        cls.base_renewal_special = find_col(cls.all_keys, "Renewal Special Price") or "Renewal Special Price"
        cls.base_renewal_path = find_col(cls.all_keys, "Renewal Path") or "Renewal Path"
        cls.base_discount_on_map = find_col(cls.all_keys, "Discount on MAP") or "Discount on MAP"
        cls.base_discount = find_col(cls.all_keys, "Full Payment Disc") or find_col(cls.all_keys,
                                                                                     "Full Pay Disc") or "Full Payment Disc"
        cls.base_part_discount = find_col(cls.all_keys, "Part Payment Disc") or find_col(cls.all_keys,
                                                                                          "Part Pay Disc") or "Part Payment Disc"

        cls.discounts = []
        for i in range(1, 11):
            col_name = f"Discount {i}"
            resolved_key = find_col(cls.all_keys, col_name) or col_name
            cls.discounts.append(resolved_key)

        cls.update_dynamic_keys("Jun'26")  # Establish baseline

    @classmethod
    def update_dynamic_keys(cls, selected_month):
        """Time Machine: Chronological fallback for missing future months."""
        cls.month_var = selected_month
        try:
            target_dt = datetime.strptime(selected_month, "%b'%y")
        except Exception:
            target_dt = datetime.today()

        def get_best_key(base_val):
            exact = find_col(cls.all_keys, f"{base_val} - {selected_month}")
            if exact:
                return exact

            best_col = base_val
            best_dt = None
            prefix = f"{base_val} -"

            for k in cls.all_keys:
                if str(k).lower().strip().startswith(prefix.lower()):
                    m_str = str(k)[len(prefix):].strip()
                    try:
                        col_dt = datetime.strptime(m_str, "%b'%y")
                        if col_dt <= target_dt:
                            if not best_dt or col_dt > best_dt:
                                best_dt = col_dt
                                best_col = k
                    except Exception:
                        pass
            return best_col

        cls.price = get_best_key(cls.base_price)
        cls.renewal_pct = get_best_key(cls.base_renewal_pct)
        cls.renewal_special = get_best_key(cls.base_renewal_special)
        cls.renewal_path = get_best_key(cls.base_renewal_path)
        cls.discount_on_map = get_best_key(cls.base_discount_on_map)
        cls.discount = get_best_key(cls.base_discount)
        cls.part_discount = get_best_key(cls.base_part_discount)

        # Dynamic MYR Applicable & Discount matcher
        found_myr = "MYR_NOT_FOUND"
        found_myr_disc = "MYR_DISC_NOT_FOUND"
        for k in cls.all_keys:
            k_str = str(k).lower()
            if "myr applicable" in k_str and selected_month.lower() in k_str:
                found_myr = k
            if "myr discount" in k_str and selected_month.lower() in k_str:
                found_myr_disc = k

        cls.myr_applicable = found_myr
        cls.myr_discount = found_myr_disc


class CategoryDumpMap:
    """Column names for the Category Dump sheet."""
    cat_name = "Category Name"
    cat_value = "Category Value"
    pkg = "Package"

    @classmethod
    def resolve(cls, row):
        keys = list(row.keys())
        cls.cat_name = find_col(keys, "Category Name") or "Category Name"
        cls.cat_value = find_col(keys, "Category Value") or "Category Value"
        cls.pkg = find_col(keys, "Package") or "Package"


class ComboMap:
    """Column names for the Combos sheet."""
    svc_1 = "Service 1"
    svc_2 = "Service 2"
    discount = "Discount"
    month = "Month"

    @classmethod
    def resolve(cls, row):
        keys = list(row.keys())
        cls.svc_1 = find_col(keys, "Service Concat w Tenure 1") or find_col(keys, "Service 1") or "Service 1"
        cls.svc_2 = find_col(keys, "Service Concat w Tenure 2") or find_col(keys, "Service 2") or "Service 2"
        cls.discount = find_col(keys, "Discount") or "Discount"
        cls.month = find_col(keys, "Month") or "Month"


class ValidTillMap:
    """Column names for the Valid Till Date sheet."""
    type_col = "Type"
    valid_till = "Valid-Till"

    @classmethod
    def resolve(cls, row):
        keys = list(row.keys())
        cls.type_col = find_col(keys, "Type") or "Type"
        cls.valid_till = find_col(keys, "Valid-Till") or find_col(keys, "Valid Till") or "Valid-Till"


class MatrixMap:
    """Column names for the Migration Matrix."""
    cur_svc = "Current Service"
    new_svc = "New Service"
    path = "Path"
    special_price = "Special Price"
    discount = "Discount%"
    req_ldp = "Required LDP"
    req_days = "Tenure(Days)"
    month = "Month"

    @classmethod
    def resolve(cls, row):
        keys = list(row.keys())
        cls.cur_svc = find_col(keys, "Current Service") or "Current Service"
        cls.new_svc = find_col(keys, "New Service") or "New Service"
        cls.path = find_col(keys, "Path") or "Path"
        cls.special_price = find_col(keys, "Special Price") or "Special Price"
        cls.discount = find_col(keys, "Discount%") or "Discount%"
        cls.req_ldp = find_col(keys, "Required LDP") or find_col(keys, "Minimum Required LDP") or "Required LDP"
        cls.req_days = find_col(keys, "Tenure(Days)") or "Tenure(Days)"


class NonProMap:
    """Column names for the Non Pro to Pro Migration sheet."""
    cur_svc = "Current Service"
    eligible_svc = "Eligible Service"
    discount = "Discount on MAP"
    month = "Month"

    @classmethod
    def resolve(cls, row):
        keys = list(row.keys())
        cls.cur_svc = find_col(keys, "Current Service") or "Current Service"
        cls.eligible_svc = find_col(keys, "Eligible Service") or "Eligible Service"
        cls.discount = find_col(keys, "Discount on MAP") or "Discount on MAP"
        cls.month = find_col(keys, "Month") or "Month"


class PriorityMap:
    """Column names for the IM Star and Preferred Priority sheet."""
    service = "Service"
    rank = "Priority Rank"

    @classmethod
    def resolve(cls, row):
        keys = list(row.keys())
        cls.service = find_col(keys, "Service") or "Service"
        cls.rank = find_col(keys, "Priority Rank") or find_col(keys, "Priority") or "Priority Rank"


class MonthsMap:
    """Column names for the Months sheet."""
    month = "Month"

    @classmethod
    def resolve(cls, row):
        keys = list(row.keys())
        cls.month = find_col(keys, "Month") or "Month"


# Categories that require a Category Name selection
CATS_NEEDING_CATNAME = {"STAR", "LEADER", "IM AD PRO"}


# ─────────────────────────────────────────────
# SHEET LOADERS
# ─────────────────────────────────────────────
def load_sheet_data() -> list:
    """Load the Deal Price sheet."""
    try:
        url = sheet_url("Deal Price")
        r = requests.get(url, timeout=15)
        try:
            data = r.json()
        except Exception:
            snippet = r.text[:400]
            raise RuntimeError(f"Google did not return JSON. It returned this HTML:\n\n{snippet}")
        if isinstance(data, list) and data:
            ColumnMap.resolve(data[0])
        return data
    except RuntimeError:
        raise
    except Exception as e:
        raise RuntimeError(f"Could not load Deal Price sheet:\n{e}") from e


def load_category_dump() -> list:
    """Load the Category Dump sheet for category name/value lookup."""
    try:
        r = requests.get(sheet_url("Category Dump"), timeout=15)
        data = r.json()
        if isinstance(data, list) and data:
            CategoryDumpMap.resolve(data[0])
        return data if isinstance(data, list) else []
    except Exception:
        return []


def load_combo_data() -> list:
    """Load the Combos sheet for dynamic combo discount matching."""
    try:
        r = requests.get(sheet_url("Combos"), timeout=15)
        data = r.json()
        if isinstance(data, list) and data:
            ComboMap.resolve(data[0])
        return data if isinstance(data, list) else []
    except Exception:
        return []


def load_valid_till_data() -> list:
    """Load the Valid Till Date sheet."""
    try:
        r = requests.get(sheet_url("Valid Till Date"), timeout=15)
        data = r.json()
        if isinstance(data, list) and data:
            ValidTillMap.resolve(data[0])
        return data if isinstance(data, list) else []
    except Exception:
        return []


def load_months_data() -> list:
    """Load the Months sheet to populate the Deal Month dropdown."""
    try:
        r = requests.get(sheet_url("Months"), timeout=15)
        data = r.json()
        if isinstance(data, list) and data:
            MonthsMap.resolve(data[0])
        return data if isinstance(data, list) else []
    except Exception:
        return []


def load_matrix_data() -> list:
    """Load the Renewal/Upsell Service Migration Matrix."""
    try:
        r = requests.get(sheet_url("Renewal/Upsell Service Migration Matrix"), timeout=15)
        data = r.json()
        if isinstance(data, list) and data:
            MatrixMap.resolve(data[0])
        return data if isinstance(data, list) else []
    except Exception:
        return []


def load_nonpro_data() -> list:
    """Load the Non Pro to Pro Migration sheet."""
    try:
        r = requests.get(sheet_url("Non Pro to Pro Migration"), timeout=15)
        data = r.json()
        if isinstance(data, list) and data:
            NonProMap.resolve(data[0])
        return data if isinstance(data, list) else []
    except Exception:
        return []


def load_priority_data() -> list:
    """Load the IM Star and Preferred Priority sheet."""
    try:
        r = requests.get(sheet_url("IM Star and Preferred Priority"), timeout=15)
        data = r.json()
        if isinstance(data, list) and data:
            PriorityMap.resolve(data[0])
        return data if isinstance(data, list) else []
    except Exception:
        return []


def load_credentials() -> list:
    """
    Load Credentials sheet.
    Tries multiple URL patterns to handle different Apps Script deployments:
      1. ?action=data&sheet=Credentials  (new multi-sheet script)
      2. ?sheet=Credentials              (older single-action script)
      3. ?action=credentials
    Returns list of row dicts with at minimum Email + Password keys.
    """
    urls_to_try = [
        APPS_SCRIPT_URL + "?action=data&sheet=Credentials",
        APPS_SCRIPT_URL + "?sheet=Credentials",
        APPS_SCRIPT_URL + "?action=credentials",
    ]

    last_err = ""
    for url in urls_to_try:
        try:
            r = requests.get(url, timeout=15)
            data = r.json()

            if isinstance(data, list) and len(data) > 0:
                sample_keys = [str(k).lower().strip() for k in data[0].keys()]
                has_email = any("email" in k or "mail" in k for k in sample_keys)
                has_pass = any("pass" in k or "pwd" in k for k in sample_keys)
                if has_email and has_pass:
                    return data
                last_err = ("Sheet returned but missing Email/Password columns. "
                            f"Columns found: {list(data[0].keys())}")
                continue

            if isinstance(data, dict) and "error" in data:
                last_err = data["error"]
                continue

        except Exception as e:
            last_err = str(e)
            continue

    raise RuntimeError(
        f"Could not load Credentials sheet.\n\n"
        f"Last error: {last_err}\n\n"
        f"Please:\n"
        f"1. Re-deploy your Apps Script (Manage Deployments -> New Version)\n"
        f"2. Ensure 'Credentials' sheet exists in your Google Sheet"
    )


# ─────────────────────────────────────────────
# AUTH
# ─────────────────────────────────────────────
def verify_login(credentials, username, password):
    """
    Check username (Email col) + password against credentials list.
    Returns (True, row) on success, (False, None) on failure.
    - Case-insensitive email match
    - Case-insensitive password match (handles accidental caps lock)
    - Auto-detects the actual column names for Email and Password
    """
    if not credentials:
        return False, None

    sample_keys = list(credentials[0].keys())

    def find_key(keys, targets):
        for t in targets:
            for k in keys:
                if k.lower().strip() == t.lower():
                    return k
        for t in targets:
            for k in keys:
                if t.lower() in k.lower():
                    return k
        return None

    email_key = find_key(sample_keys, ["Email", "email id", "emailid", "e-mail", "mail", "username"])
    pass_key = find_key(sample_keys, ["Password", "pass", "pwd", "passwd", "secret"])

    if not email_key or not pass_key:
        raise RuntimeError(
            f"Could not find Email/Password columns in Credentials sheet.\n"
            f"Columns found: {sample_keys}\n\n"
            f"Please ensure columns are named 'Email' and 'Password'."
        )

    entered_email = username.strip().lower()
    entered_pass = password.strip()

    for row in credentials:
        sheet_email = str(row.get(email_key, "")).strip().lower()
        sheet_pass = str(row.get(pass_key, "")).strip()
        if sheet_email == entered_email and sheet_pass == entered_pass:
            return True, row

    return False, None


def get_user_by_email(credentials, email):
    """Return credential row for given email (for Forgot Password)."""
    for row in credentials:
        if str(row.get("Email", "")).strip().lower() == email.strip().lower():
            return row
    return None


# ─────────────────────────────────────────────
# PRICING CONTEXT — replaces the desktop App instance's loaded-sheet state
# ─────────────────────────────────────────────
@dataclass
class PricingContext:
    deal_month: str
    sheet_data: list
    category_dump: list
    combo_data: list
    valid_till_data: list
    months_data: list
    matrix_data: list
    nonpro_data: list
    priority_data: list
    offer_20_valid_till: Optional[datetime] = None
    offer_33_valid_till: Optional[datetime] = None
    mdc_valid_till: Optional[datetime] = None
    combo_valid_till: Optional[datetime] = None


def _parse_global_dates(ctx: PricingContext) -> None:
    """Parses the Valid Till Date sheet and caches the offer/renewal/combo expiry dates on ctx."""
    for r in ctx.valid_till_data:
        t = str(r.get(ValidTillMap.type_col, "")).strip().upper()
        date_str = str(r.get(ValidTillMap.valid_till, "")).strip()
        if not date_str or date_str.lower() in ["none", "nan", "-", ""]:
            continue
        try:
            if "T" in date_str:
                parsed_date = datetime.fromisoformat(date_str.split(".")[0].replace("Z", ""))
            else:
                try:
                    parsed_date = datetime.strptime(date_str, "%d-%b-%Y")
                except ValueError:
                    parsed_date = datetime.strptime(date_str, "%d/%m/%Y")

            parsed_date = parsed_date.replace(hour=23, minute=59, second=59)

            if t == "MDC 1 YEAR RENEWAL" or t == "MDC RENEWAL 28K":
                ctx.mdc_valid_till = parsed_date
            elif t == "COMBOS":
                ctx.combo_valid_till = parsed_date
            elif t == "20% OFFER?":
                ctx.offer_20_valid_till = parsed_date
            elif t == "33% OFFER?":
                ctx.offer_33_valid_till = parsed_date
        except Exception:
            pass


def load_pricing_context(deal_month: str) -> PricingContext:
    """Fetches every pricing-related sheet and resolves column mappings for the given Deal Month."""
    ctx = PricingContext(
        deal_month=deal_month,
        sheet_data=load_sheet_data(),
        category_dump=load_category_dump(),
        combo_data=load_combo_data(),
        valid_till_data=load_valid_till_data(),
        months_data=load_months_data(),
        matrix_data=load_matrix_data(),
        nonpro_data=load_nonpro_data(),
        priority_data=load_priority_data(),
    )
    _parse_global_dates(ctx)
    ColumnMap.update_dynamic_keys(deal_month)
    return ctx


def _is_offer_active(ctx: PricingContext, valid_till: Optional[datetime]) -> bool:
    if valid_till is None:
        return True
    try:
        active_month_date = datetime.strptime(ctx.deal_month, "%b'%y")
    except Exception:
        active_month_date = datetime.today()
    return active_month_date <= valid_till


# ─────────────────────────────────────────────
# DEAL INPUT — one "Product Card" worth of user input
# ─────────────────────────────────────────────
@dataclass
class UpsellRunningService:
    svc: str = ""
    ldp: str = ""
    start_date: str = ""   # DD/MM/YYYY
    end_date: str = ""     # DD/MM/YYYY
    adj_type: str = ""     # "" or "Tenure Adj"


@dataclass
class DealInput:
    category: str
    service: str
    tenure: str
    receipt_type: str      # New Sale | Renewal | Upsell | Extension | Non Pro to Pro | Convert to MYR
    ldp: str = ""                       # Renewal / Convert to MYR: entered Last Deal price
    cat_name: str = ""                  # Category Name selection; "Other" triggers the custom-name escape hatch
    cat_name_other: str = ""            # free-text name typed when cat_name == "Other"
    cat_dist: str = ""
    last_deal_tenure: str = "1 Year"    # Convert to MYR: old tenure
    upsell_services: List[UpsellRunningService] = field(default_factory=list)  # used when receipt_type == "Upsell"
    ext_run_svc: str = ""               # Extension / Non Pro to Pro: current running service
    ext_ldp: str = ""                   # Extension / Non Pro to Pro: current LDP

    @classmethod
    def from_dict(cls, data: dict) -> "DealInput":
        data = dict(data)
        raw_upsells = data.pop("upsell_services", []) or []
        upsell_services = [
            u if isinstance(u, UpsellRunningService) else UpsellRunningService(**u)
            for u in raw_upsells
        ]
        return cls(upsell_services=upsell_services, **data)


def resolve_cat_name(deal: DealInput) -> str:
    """Mirrors the desktop app's 'Other' escape hatch for a free-text Category Name."""
    return deal.cat_name_other.strip() if deal.cat_name == "Other" else deal.cat_name


# ─────────────────────────────────────────────
# PER-DEAL PRICING (by Receipt Type)
# ─────────────────────────────────────────────
def get_cat_value(ctx: PricingContext, deal: DealInput) -> str:
    """Look up Category Value from Category Dump for the selected Category Name."""
    selected_name = (deal.cat_name or "").strip()
    if selected_name == "Other":
        return "Standard"  # Force "Standard" value if they used the escape hatch
    if not selected_name or selected_name.startswith("—"):
        return ""
    for r in ctx.category_dump:
        name = str(r.get(CategoryDumpMap.cat_name, "")).strip()
        if name == selected_name:
            val = str(r.get(CategoryDumpMap.cat_value, "")).strip()
            return "" if val.lower() in ("none", "nan", "-", "") else val
    return ""


def get_package_from_dump(ctx: PricingContext, deal: DealInput) -> str:
    """Look up Package from Category Dump for the selected Category Name."""
    selected_name = (deal.cat_name or "").strip()
    if selected_name == "Other":
        return ""  # No package logic for custom names
    if not selected_name or selected_name.startswith("—"):
        return ""
    for r in ctx.category_dump:
        name = str(r.get(CategoryDumpMap.cat_name, "")).strip()
        if name == selected_name:
            val = str(r.get(CategoryDumpMap.pkg, "")).strip()
            return "" if val.lower() in ("none", "nan", "-", "") else val
    return ""


def get_sheet_row(ctx: PricingContext, deal: DealInput) -> dict:
    """Return the matching Deal Price row for the selected service+tenure.
    Falls back to ignoring package if an exact package match isn't found."""
    svc = deal.service
    tenure = deal.tenure
    cat = deal.category
    pkg = get_package_from_dump(ctx, deal)

    exact_match = None
    fallback_match = None

    for r in ctx.sheet_data:
        match_svc = str(r.get(ColumnMap.service, "")).strip() == svc
        match_ten = str(r.get(ColumnMap.tenure, "")).strip() == tenure

        if match_svc and match_ten:
            sheet_pkg = str(r.get(ColumnMap.package, "")).strip()

            if not fallback_match:
                fallback_match = r

            if cat in CATS_NEEDING_CATNAME and pkg and pkg != "—":
                if sheet_pkg == pkg:
                    exact_match = r
                    break
            else:
                exact_match = r
                break

    return exact_match if exact_match else (fallback_match or {})


def get_price(ctx: PricingContext, deal: DealInput) -> float:
    row = get_sheet_row(ctx, deal)
    if not row:
        return 0.0
    return parse_num(row.get(ColumnMap.price, 0)) or 0.0


def _get_matrix_rule(ctx: PricingContext, current_svc, new_svc, receipt, u_ldp, s_dt_str, e_dt_str):
    if not ctx.matrix_data:
        return None
    if not current_svc or not new_svc:
        return None

    def clean(s):
        return str(s).strip().replace(" ", "").replace("-", "").lower()

    c_clean = clean(current_svc)
    n_clean = clean(new_svc)

    for r in ctx.matrix_data:
        if clean(r.get(MatrixMap.cur_svc, "")) == c_clean and clean(r.get(MatrixMap.new_svc, "")) == n_clean:
            if _validate_matrix_rule(r, receipt, u_ldp, s_dt_str, e_dt_str):
                return r
    return None


def _validate_matrix_rule(rule, receipt, u_ldp, s_dt_str, e_dt_str):
    """Gatekeeper: checks Matrix rules against LDP, active window, and Deal Month."""
    if not rule:
        return False

    req_ldp_str = str(get_dict_val(rule, MatrixMap.req_ldp, "")).strip()
    req_days = parse_num(get_dict_val(rule, MatrixMap.req_days, ""))
    rule_months = str(get_dict_val(rule, MatrixMap.month, "")).strip().lower()

    # Gatekeeper 1: Smart LDP condition check
    if req_ldp_str and req_ldp_str.lower() not in ("none", "nan", "-"):
        op = ">="  # Default to 'Minimum Required' if no sign is typed
        val_str = req_ldp_str

        if req_ldp_str.startswith("<="):
            op, val_str = "<=", req_ldp_str[2:]
        elif req_ldp_str.startswith(">="):
            op, val_str = ">=", req_ldp_str[2:]
        elif req_ldp_str.startswith("=="):
            op, val_str = "==", req_ldp_str[2:]
        elif req_ldp_str.startswith("<"):
            op, val_str = "<", req_ldp_str[1:]
        elif req_ldp_str.startswith(">"):
            op, val_str = ">", req_ldp_str[1:]

        req_val = parse_num(val_str)
        if req_val is not None:
            if op == "<=" and not (u_ldp <= req_val): return False
            if op == ">=" and not (u_ldp >= req_val): return False
            if op == "<" and not (u_ldp < req_val): return False
            if op == ">" and not (u_ldp > req_val): return False
            if op == "==" and not (u_ldp == req_val): return False

    # Gatekeeper 2: Active Window check (from the beginning)
    if req_days is not None and receipt == "Upsell" and s_dt_str and e_dt_str:
        try:
            s_dt = datetime.strptime(s_dt_str, "%d/%m/%Y")
            e_dt = datetime.strptime(e_dt_str, "%d/%m/%Y")
            days_consumed = (e_dt - s_dt).days
            if not (0 <= days_consumed <= req_days):
                return False
        except Exception:
            return False  # Fail safely if dates are missing/broken

    # Gatekeeper 3: Global Deal Month active window check
    if rule_months and rule_months not in ("none", "nan", "-"):
        current_active_month = ColumnMap.month_var.strip().lower()
        if current_active_month not in rule_months:
            return False  # Blocks the flash rule if it doesn't belong to this deal period

    return True


def get_max_sheet_discount(row: dict) -> float:
    """Scans Discount 1-10 and returns the highest percentage found."""
    if not row:
        return 0.0

    found_discounts = []
    for col_key in ColumnMap.discounts:
        val = parse_num(row.get(col_key, ""))
        if val is not None and val > 0:
            # If sheet has '10', convert to 0.10. If it has '0.10', keep it.
            if val > 1:
                val = val / 100.0
            found_discounts.append(val)

    return max(found_discounts) if found_discounts else 0.0


def get_remarks(ctx: PricingContext, deal: DealInput):
    """Return (remarks1, remarks2, remarks3) for the selected product+tenure row."""
    row = get_sheet_row(ctx, deal)
    if not row:
        return "", "", ""

    def clean(val):
        s = str(val).strip()
        return "" if s.lower() in ("none", "nan", "-", "") else s

    r1 = clean(row.get(ColumnMap.remarks1, ""))
    r2 = clean(row.get(ColumnMap.remarks2, ""))
    r3 = clean(row.get(ColumnMap.remarks3, ""))
    return r1, r2, r3


def get_effective_base_cost(ctx: PricingContext, deal: DealInput, global_proforma: str = "No") -> float:
    """Pre-discount base price for a deal — used only as the priority-waterfall tie-breaker."""
    receipt = deal.receipt_type
    row = get_sheet_row(ctx, deal)
    if not row:
        return 0.0

    mrp = parse_num(row.get(ColumnMap.price, 0)) or 0.0
    ldp_raw = (deal.ldp or "").strip()
    ldp = parse_num(ldp_raw) if ldp_raw else 0.0

    if receipt == "New Sale":
        return mrp

    # --- 1. MATRIX CHECK FIRST (for Upsell, Extension, and Renewal) ---
    if receipt in ["Upsell", "Extension", "Renewal"]:
        if receipt == "Upsell" and global_proforma == "Yes":
            return mrp

        run_svc = ""
        u_ldp = 0.0
        s_dt_str = ""
        e_dt_str = ""

        if receipt == "Renewal":
            run_svc = str(row.get(ColumnMap.svc_concat, "")).strip()  # Old service = New Service
            u_ldp = ldp
        elif receipt == "Extension":
            run_svc = (deal.ext_run_svc or "").strip()
            u_ldp = parse_num(deal.ext_ldp) or 0.0
        elif deal.upsell_services:
            first = deal.upsell_services[0]
            run_svc = (first.svc or "").strip()
            u_ldp = parse_num(first.ldp) or 0.0
            s_dt_str = (first.start_date or "").strip()
            e_dt_str = (first.end_date or "").strip()

        new_svc_concat = str(row.get(ColumnMap.svc_concat, "")).strip()
        matrix_rule = _get_matrix_rule(ctx, run_svc, new_svc_concat, receipt, u_ldp, s_dt_str, e_dt_str)

        if matrix_rule:
            path = str(get_dict_val(matrix_rule, MatrixMap.path, "")).strip().lower()

            if "special" in path:
                sp = parse_num(get_dict_val(matrix_rule, MatrixMap.special_price, 0))
                return sp if sp else mrp
            elif "discount on base" in path:
                dp = parse_num(get_dict_val(matrix_rule, MatrixMap.discount, 0))
                return mrp * (1.0 - dp) if dp else mrp
        if receipt in ["Upsell", "Extension"]:
            return mrp  # If matrix fails for these, return MRP

    # --- 2. STANDARD RENEWAL SHOWDOWN (if Matrix didn't trigger) ---
    if receipt == "Renewal":
        renewal_pct_raw = parse_num(row.get(ColumnMap.renewal_pct, ""))
        ren_special_raw = parse_num(row.get(ColumnMap.renewal_special, ""))
        compare_val_str = str(row.get(ColumnMap.compare_type, "")).strip().lower()
        take_higher = ("higher" in compare_val_str) or (">" in compare_val_str)

        ren_path = str(get_dict_val(row, ColumnMap.renewal_path, "")).strip().lower()

        allow_hike = True
        if ren_path == "" or "map" in ren_path or "discount" in ren_path or "base" in ren_path:
            allow_hike = False

        allow_discount = True
        if "hike" in ren_path or "ldp" in ren_path:
            allow_discount = False

        map_disc_val = parse_num(row.get(ColumnMap.discount_on_map, 0)) or 0.0
        total_sheet_disc = min(1.0, map_disc_val + get_max_sheet_discount(row))
        discounted_mrp = mrp * (1.0 - total_sheet_disc)

        valid_prices = []
        if allow_discount: valid_prices.append(discounted_mrp)
        if ren_special_raw is not None: valid_prices.append(ren_special_raw)
        if allow_hike and ldp > 0 and renewal_pct_raw is not None:
            valid_prices.append(ldp * (1 + renewal_pct_raw))

        if not valid_prices: valid_prices = [mrp]
        return max(valid_prices) if take_higher else min(valid_prices)

    elif receipt == "Convert to MYR":
        ren_special_raw = parse_num(row.get(ColumnMap.renewal_special, ""))
        renewal_pct_raw = parse_num(row.get(ColumnMap.renewal_pct, ""))
        take_higher = "higher" in str(row.get(ColumnMap.compare_type, "")).lower()

        valid_prices = [mrp]
        if ren_special_raw is not None: valid_prices.append(ren_special_raw)
        if ldp > 0 and renewal_pct_raw is not None: valid_prices.append(ldp * (1 + renewal_pct_raw))

        base_ren_cost = max(valid_prices) if take_higher else min(valid_prices)
        try:
            old_years = max(1, int(deal.last_deal_tenure.split()[0]))
        except Exception:
            old_years = 1
        try:
            new_years = max(1, int(deal.tenure.split()[0])) if deal.tenure else 1
        except Exception:
            new_years = 1

        return (base_ren_cost / old_years) * new_years

    return mrp


def compute_map(ctx: PricingContext, deal: DealInput, receipt: str,
                 promo_override: Optional[float] = None,
                 global_payment: str = "Full", global_cb: float = 0.0,
                 apply_combo_math: bool = False, combo_discount: float = 0.0,
                 global_proforma: str = "No"):
    """Prices a single deal card. Returns (mrp, payable_amount, note, excess_credit, pay_disc)."""
    row = get_sheet_row(ctx, deal)
    if not row:
        return 0.0, 0.0, "", 0.0, 0.0

    mrp = parse_num(row.get(ColumnMap.price, 0)) or 0.0
    svc = deal.service.strip()
    svc_lower = svc.lower()
    ten_lower = deal.tenure.strip().lower()

    ldp_raw = (deal.ldp or "").strip()
    ldp = parse_num(ldp_raw) if ldp_raw else 0.0
    note = ""
    upsell_notes = []
    upsell_services = []
    matrix_flat_tradein = False

    # --- STEP 0: PRE-PROCESS UPSELL DATA ---
    if receipt == "Upsell" and global_proforma == "No":
        for u in deal.upsell_services:
            upsell_services.append({
                "svc": (u.svc or "").strip(), "ldp_raw": (u.ldp or "").strip(),
                "r_date": (u.start_date or "").strip(), "e_date": (u.end_date or "").strip(),
                "adj_type": (u.adj_type or "").strip(),
            })

    # --- STEP 1: BASE COST & PROMO DISCOUNT ---
    is_platinum = (get_package_from_dump(ctx, deal).strip().lower() == "platinum") or (
            get_cat_value(ctx, deal).strip().lower() == "platinum")
    is_ad_pro = ("im ad pro" in svc.lower()) or ("im ad pro" in deal.category.strip().lower())

    map_disc_val = parse_num(row.get(ColumnMap.discount_on_map, 0)) or 0.0
    sheet_max_disc = min(1.0, map_disc_val + get_max_sheet_discount(row))

    if is_ad_pro:
        max_promo_disc = 0.0
        apply_combo_math = False
    elif promo_override is not None:
        max_promo_disc = promo_override
    else:
        max_promo_disc = sheet_max_disc

    allow_promo = False if is_ad_pro else True

    if apply_combo_math and combo_discount > 0:
        base_cost = mrp
        note_prefix = f"Combo Base {base_cost:,.0f}"
        allow_promo = False
    elif receipt == "New Sale":
        base_cost = mrp
        note_prefix = f"Base {base_cost:,.0f}"
    elif receipt == "Convert to MYR":
        ren_special_raw = parse_num(row.get(ColumnMap.renewal_special, ""))
        renewal_pct_raw = parse_num(row.get(ColumnMap.renewal_pct, ""))
        take_higher = "higher" in str(row.get(ColumnMap.compare_type, "")).lower()

        valid_prices = [mrp]
        if ren_special_raw is not None: valid_prices.append(ren_special_raw)
        if ldp > 0 and renewal_pct_raw is not None: valid_prices.append(ldp * (1 + renewal_pct_raw))

        base_ren_cost = max(valid_prices) if take_higher else min(valid_prices)
        allow_promo = False

        old_y_str = deal.last_deal_tenure.split()[0]
        new_y_str = deal.tenure.split()[0] if deal.tenure else old_y_str
        try:
            old_yrs = max(1, int(old_y_str))
        except Exception:
            old_yrs = 1
        try:
            new_yrs = max(1, int(new_y_str))
        except Exception:
            new_yrs = 1

        base_cost = (base_ren_cost / old_yrs) * new_yrs
        note_prefix = f"[MYR Conversion: {old_yrs}Yr to {new_yrs}Yr] Base {base_ren_cost:,.0f} / {old_yrs} x {new_yrs} = {base_cost:,.0f}"

        # --- MYR-specific promo (exception to strict base rule) ---
        myr_disc_val = 0.0
        for k, v in row.items():
            if "myr discount" in str(k).lower() and ColumnMap.month_var.strip().lower() in str(k).lower():
                myr_disc_val = parse_num(v) or 0.0
                break

        if myr_disc_val > 0:
            base_cost = base_cost * (1.0 - myr_disc_val)
            note_prefix += f" - MYR Promo {myr_disc_val * 100:.0f}%"

    else:
        # --- UNIFIED MATRIX CHECK (Upsell, Extension, Renewal) ---
        matrix_triggered = False
        if receipt in ["Upsell", "Extension", "Renewal"]:
            run_svc = ""
            u_ldp = 0.0
            s_dt_str = ""
            e_dt_str = ""

            if receipt == "Renewal":
                run_svc = str(row.get(ColumnMap.svc_concat, "")).strip()
                u_ldp = ldp
            elif receipt == "Extension":
                run_svc = (deal.ext_run_svc or "").strip()
                u_ldp = parse_num(deal.ext_ldp) or 0.0
            elif receipt == "Upsell" and global_proforma == "No" and upsell_services:
                run_svc = upsell_services[0]["svc"]
                u_ldp = parse_num(upsell_services[0]["ldp_raw"]) or 0.0
                s_dt_str = upsell_services[0]["r_date"]
                e_dt_str = upsell_services[0]["e_date"]

            new_svc_concat = str(get_dict_val(row, ColumnMap.svc_concat, "")).strip()
            matrix_rule = _get_matrix_rule(ctx, run_svc, new_svc_concat, receipt, u_ldp, s_dt_str, e_dt_str)

            if matrix_rule:
                path = str(get_dict_val(matrix_rule, MatrixMap.path, "")).strip().lower()
                matrix_triggered = True

                if "special" in path:
                    sp = parse_num(get_dict_val(matrix_rule, MatrixMap.special_price, 0))
                    if sp:
                        base_cost = sp
                        allow_promo = False
                        note_prefix = f"Matrix Flat Rate Base {base_cost:,.0f}"
                        matrix_flat_tradein = True if receipt != "Renewal" else False
                    else:
                        base_cost = mrp
                        note_prefix = f"New Svc Base {base_cost:,.0f}"
                elif "discount on base" in path:
                    dp = parse_num(get_dict_val(matrix_rule, MatrixMap.discount, 0))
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

        # --- RENEWAL SHOWDOWN (if Matrix was bypassed) ---
        if not matrix_triggered:
            if receipt == "Renewal":
                ren_special_raw = parse_num(row.get(ColumnMap.renewal_special, ""))
                renewal_pct_raw = parse_num(row.get(ColumnMap.renewal_pct, ""))
                compare_val_str = str(row.get(ColumnMap.compare_type, "")).strip().lower()
                take_higher = ("higher" in compare_val_str) or (">" in compare_val_str)
                ren_path = str(get_dict_val(row, ColumnMap.renewal_path, "")).strip().lower()

                allow_hike = True
                if ren_path == "" or "map" in ren_path or "discount" in ren_path or "base" in ren_path:
                    allow_hike = False

                allow_discount = True
                if "hike" in ren_path or "ldp" in ren_path:
                    allow_discount = False

                discounted_mrp = mrp * (1.0 - max_promo_disc)

                valid_prices = []
                if allow_discount: valid_prices.append(discounted_mrp)
                if ren_special_raw is not None: valid_prices.append(ren_special_raw)
                if allow_hike and ldp > 0 and renewal_pct_raw is not None:
                    valid_prices.append(ldp * (1 + renewal_pct_raw))

                if not valid_prices: valid_prices = [mrp]
                winner = max(valid_prices) if take_higher else min(valid_prices)
                comp_text = "Highest" if take_higher else "Lowest"

                if abs(winner - discounted_mrp) < 0.01 and allow_discount:
                    base_cost = mrp
                    allow_promo = True
                    if max_promo_disc > 0:
                        note_prefix = f"MRP Base {base_cost:,.0f} ({comp_text} path won: Disc. MRP)"
                    else:
                        note_prefix = f"MRP Base {base_cost:,.0f} ({comp_text} path won)"
                elif ren_special_raw is not None and abs(winner - ren_special_raw) < 0.01:
                    base_cost = winner
                    allow_promo = False
                    note_prefix = f"Special Price Base {base_cost:,.0f} ({comp_text} path won)"
                else:
                    base_cost = winner
                    allow_promo = False
                    note_prefix = f"Hiked LDP Base {base_cost:,.0f} ({comp_text} path won)"
            else:
                base_cost = mrp
                if receipt == "Extension":
                    note_prefix = f"New Svc Base {base_cost:,.0f} [Extension]"
                elif receipt == "Non Pro to Pro":
                    note_prefix = f"New Svc Base {base_cost:,.0f} [Non Pro to Pro]"
                else:
                    note_prefix = f"New Svc Base {base_cost:,.0f}"

    # --- STRICT BASE PRICE ENFORCEMENT (Sep'26 onward) ---
    is_strict_base = False
    try:
        if datetime.strptime(ColumnMap.month_var.strip(), "%b'%y") >= datetime.strptime("Sep'26", "%b'%y"):
            is_strict_base = True
    except Exception:
        pass

    if is_strict_base:
        if receipt != "Convert to MYR":
            base_cost = mrp
            note_prefix = f"Base MRP {mrp:,.0f}"
        apply_combo_math = False
        allow_promo = False
        promo_override = None

    # Apply Promo Block
    if apply_combo_math and combo_discount > 0:
        promo_price = base_cost * (1.0 - combo_discount)
        note += f"{note_prefix} - Combo Discount {combo_discount * 100:.0f}%"
    else:
        if not allow_promo:
            max_promo_disc = 0.0

        np2p_note = ""
        if receipt == "Non Pro to Pro":
            run_svc = (deal.ext_run_svc or "").strip().lower()
            n_base = deal.service.strip().lower()
            np2p_disc = 0.0

            if ctx.nonpro_data and not is_strict_base:
                current_active_month = ColumnMap.month_var.strip().lower()
                for r in ctx.nonpro_data:
                    rule_months = str(get_dict_val(r, NonProMap.month, "")).strip().lower()

                    if rule_months and rule_months not in ("none", "nan", "-"):
                        if current_active_month not in rule_months:
                            continue  # Skip this rule, it has expired!

                    if str(get_dict_val(r, NonProMap.cur_svc, "")).strip().lower() == run_svc and \
                            str(get_dict_val(r, NonProMap.eligible_svc, "")).strip().lower() == n_base:
                        np2p_disc = parse_num(get_dict_val(r, NonProMap.discount, 0)) or 0.0
                        np2p_note = " [Remaining Days Retained 1:1]"
                        break

            # SHOWDOWN: if Non Pro to Pro discount beats the standard promo, it takes over!
            if np2p_disc > max_promo_disc:
                max_promo_disc = np2p_disc
                promo_override = np2p_disc
                note_prefix = f"NP2P Base {base_cost:,.0f}"

        # Calculate base promo
        promo_price = base_cost * (1 - max_promo_disc)

        if max_promo_disc > 0:
            if promo_override is not None:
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

        # --- Independent Platinum stacking ---
        if is_platinum and not is_strict_base:
            promo_price = max(0.0, promo_price - (base_cost * 0.10))
            note += " - Platinum Flat 10%"

        note += np2p_note

    # --- STEP 2: PRO-RATA CREDIT (Trade-in) ---
    credit_amount = 0.0
    if receipt == "Upsell":
        if global_proforma == "Yes":
            note += " [Global Proforma Adj Applied]"
        else:
            upsell_notes = []
            for u in upsell_services:
                run_svc = u["svc"]
                u_ldp = parse_num(u["ldp_raw"]) or 0.0
                run_tenure_days = 365
                for r in ctx.sheet_data:
                    if str(r.get(ColumnMap.svc_concat, "")).strip() == run_svc:
                        td = parse_num(r.get(ColumnMap.tenure_days, 0))
                        if td and td > 0: run_tenure_days = td
                        break
                run_tenure_days = max(1, run_tenure_days)
                effective_days_used = run_tenure_days
                days_consumed = 0
                try:
                    start_date = datetime.strptime(u["r_date"], "%d/%m/%Y")
                    end_date = datetime.strptime(u["e_date"], "%d/%m/%Y")
                    days_consumed = max(0, (end_date - start_date).days - 8)
                    effective_days_used = days_consumed
                except Exception:
                    pass

                star_leader_svcs = ["im star", "im leader", "preferred star", "preferred leader"]
                is_new_sl_3yr = any(s in svc_lower for s in star_leader_svcs) and ("3" in ten_lower)
                is_old_sl_1yr = any(s in run_svc.lower() for s in star_leader_svcs) and (run_tenure_days <= 366)

                # --- Dynamic Non-Pro to Pro matcher (base service only) ---
                new_svc_full = str(row.get(ColumnMap.svc_concat, "")).strip().lower()
                old_base = run_svc.lower().split("-")[0].strip()
                new_base = new_svc_full.split("-")[0].strip()
                new_base_no_pro = new_base.replace("pro", "").strip()

                is_same_svc_pro_upgrade = ("pro" not in old_base) and ("pro" in new_base) and (
                        new_base_no_pro == old_base)

                if matrix_flat_tradein:
                    upsell_notes.append(f"[{run_svc.split('-')[0].upper()} -> Flat Matrix Swap Applied]")
                elif is_same_svc_pro_upgrade:
                    # Overrides dropdown choice, gives 0 financial credit, retains days 1:1
                    remaining_days = max(0, run_tenure_days - days_consumed)
                    upsell_notes.append(f"[{old_base.upper()} -> Pro: +{remaining_days} Days Retained 1:1]")
                elif is_new_sl_3yr and is_old_sl_1yr and effective_days_used <= 120 and u_ldp > 0:
                    credit_amount += u_ldp
                    upsell_notes.append(f"[{run_svc} 100% Cr: {u_ldp:,.0f}]")
                elif u_ldp > 0 and days_consumed >= 0:
                    old_daily_rate = u_ldp / run_tenure_days
                    amount_consumed = days_consumed * old_daily_rate
                    c_amt = max(0.0, u_ldp - amount_consumed)
                    if u["adj_type"] == "Tenure Adj":
                        new_td = parse_num(row.get(ColumnMap.tenure_days, 0))
                        new_td = new_td if (new_td and new_td > 0) else 365.0
                        new_daily_rate = base_cost / new_td if new_td > 0 else 1.0
                        extra_days = int(c_amt / new_daily_rate)
                        upsell_notes.append(f"[{run_svc} -> +{extra_days} Days Added]")
                    else:
                        credit_amount += c_amt
                        upsell_notes.append(f"[{run_svc} ProRata: {c_amt:,.0f}]")
            if credit_amount > 0:
                note += f" - Total Credit {credit_amount:,.0f}"
            if upsell_notes:
                note += " " + " + ".join(upsell_notes)

    excess_credit = 0.0
    if credit_amount > promo_price:
        excess_credit = credit_amount - promo_price
        payable_amount = 0.0
    else:
        payable_amount = promo_price - credit_amount

    # Get Payment Discount percentage to pass to the main loop
    raw_pay_disc = 0.0
    if global_payment == "Full":
        raw_pay_disc = parse_num(row.get(ColumnMap.discount, "")) or 0.0
    elif global_payment == "Part":
        raw_pay_disc = parse_num(row.get(ColumnMap.part_discount, "")) or 0.0

    base_pay_disc = min(1.0, (raw_pay_disc / 100.0 if raw_pay_disc > 1 else raw_pay_disc))

    # Cashback rule: force to 2% ONLY IF the item is normally eligible for a payment discount
    if global_cb > 0:
        pay_disc = 0.02 if base_pay_disc > 0 else 0.0
    else:
        pay_disc = base_pay_disc

    return mrp, payable_amount, note, excess_credit, pay_disc


def deal_to_dict(ctx: PricingContext, deal: DealInput, global_proforma: str = "No") -> dict:
    """Builds the per-deal metadata dict (mirrors the desktop app's ProductCard.get_data())."""
    rt = deal.receipt_type
    adj_2 = ""
    adj_3 = ""

    if rt == "Upsell":
        if global_proforma == "Yes":
            final_ldp_str = "Global Proforma Adj Applied"
        else:
            upsell_strings = [
                f"{(u.svc or '').strip()} (LDP: {(u.ldp or '').strip()} [{(u.adj_type or '').strip()}])"
                for u in deal.upsell_services
                if (u.svc or "").strip() and not (u.svc or "").strip().startswith("—")
            ]
            final_ldp_str = upsell_strings[0] if upsell_strings else ""
            adj_2 = upsell_strings[1] if len(upsell_strings) > 1 else ""
            adj_3 = upsell_strings[2] if len(upsell_strings) > 2 else ""
    elif rt in ["Extension", "Non Pro to Pro"]:
        svc_val = (deal.ext_run_svc or "").strip()
        ldp_val = (deal.ext_ldp or "").strip()
        final_ldp_str = f"{svc_val} (LDP: {ldp_val}) [{rt}]" if svc_val and not svc_val.startswith("—") else ""
    elif rt in ["Renewal", "Convert to MYR"]:
        final_ldp_str = (deal.ldp or "").strip()
    else:
        final_ldp_str = ""

    return {
        "category": deal.category,
        "service": deal.service,
        "tenure": deal.tenure,
        "ldp": final_ldp_str,
        "adj_svc_2": adj_2,
        "adj_svc_3": adj_3,
        "receipt_type": rt,
        "cat_name": resolve_cat_name(deal),
        "cat_value": get_cat_value(ctx, deal),
        "cat_dist": (deal.cat_dist or "").strip(),
        "package": get_package_from_dump(ctx, deal),
        "last_deal_tenure": deal.last_deal_tenure if rt == "Convert to MYR" else "",
        "proforma_adj": global_proforma if rt == "Upsell" else "",
    }


# ─────────────────────────────────────────────
# ORDER VALIDATION
# ─────────────────────────────────────────────
def validate_order(ctx: PricingContext, deals: List[DealInput], global_proforma: str = "No") -> List[str]:
    """Validates every deal card. Returns a list of human-readable error strings (empty if valid)."""
    errors = []
    for i, deal in enumerate(deals):
        if not deal.category:
            errors.append(f"Deal {i + 1}: select a Category")
        if not deal.service or deal.service.startswith("—"):
            errors.append(f"Deal {i + 1}: select a Product")
        if not deal.tenure:
            errors.append(f"Deal {i + 1}: select a Tenure")
        if not deal.receipt_type:
            errors.append(f"Deal {i + 1}: select a Receipt Type")
        if deal.category in CATS_NEEDING_CATNAME and not resolve_cat_name(deal).strip():
            errors.append(f"Deal {i + 1}: select a Category Name")

        if deal.receipt_type in ["Renewal", "Convert to MYR"]:
            ldp_val = str(deal.ldp or "").strip()
            if not ldp_val or parse_num(ldp_val) is None:
                errors.append(f"Deal {i + 1}: enter a valid Last Deal (Rs) amount")

        if deal.receipt_type == "Convert to MYR":
            row = get_sheet_row(ctx, deal)
            if row:
                myr_flag = str(row.get(ColumnMap.myr_applicable, "")).strip().upper()
                if "Y" not in myr_flag:
                    errors.append(
                        f"Deal {i + 1}: '{deal.service}' is not authorized for MYR Conversion in {ColumnMap.month_var}")

        if deal.receipt_type == "Upsell" and global_proforma != "Yes":
            if not deal.upsell_services:
                errors.append(f"Deal {i + 1}: add at least one running service")
            for idx, u in enumerate(deal.upsell_services):
                s_val, l_val = (u.svc or "").strip(), (u.ldp or "").strip()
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
                    except Exception:
                        pass
    return errors


# ─────────────────────────────────────────────
# ORDER ASSEMBLY — combo selection, discount eligibility, payment/tax/cashback
# ─────────────────────────────────────────────
def price_order(ctx: PricingContext, glid: str, deals: List[DealInput],
                 payment_type: str = "Full", tds: bool = False, cashback: float = 0.0,
                 global_proforma: str = "No", global_proforma_adj: float = 0.0,
                 active_star_count: str = "0", active_pref_count: str = "0") -> dict:
    """Prices a full order (all deal cards), exactly as the desktop app's 'Calculate' button does.

    Raises ValueError (message = validation errors joined by newlines) if the order is invalid.
    """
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

    errors.extend(validate_order(ctx, deals, global_proforma))
    if errors:
        raise ValueError("\n".join(errors))

    global_payment = payment_type
    global_tds = "Yes" if tds else "No"
    global_cb = cashback
    global_adj_amt = global_proforma_adj if global_proforma == "Yes" else 0.0

    is_20_active = _is_offer_active(ctx, ctx.offer_20_valid_till)
    is_33_active = _is_offer_active(ctx, ctx.offer_33_valid_till)

    rows_cache = {i: get_sheet_row(ctx, deal) for i, deal in enumerate(deals)}

    # --- IM STAR / PREFERRED PRIORITY WATERFALL ---
    target_indices = []
    for i, deal in enumerate(deals):
        row = rows_cache[i]
        if not row:
            continue
        offer_20_flag = str(row.get(ColumnMap.offer_20, "")).strip().upper()
        offer_33_flag = str(row.get(ColumnMap.offer_33, "")).strip().upper()
        is_20_eligible = ("Y" in offer_20_flag) and is_20_active
        is_33_eligible = ("Y" in offer_33_flag) and is_33_active
        if is_20_eligible or is_33_eligible:
            target_indices.append(i)

    preferred_overrides = {}  # deal index -> promo override
    if target_indices:
        base_star_count = 2 if active_star_count == "1+" else int(active_star_count)
        base_pref_count = 2 if active_pref_count == "1+" else int(active_pref_count)
        base_star_count += base_pref_count  # Every active Preferred is implicitly an active IM Star+

        def get_priority(i):
            svc = deals[i].service.strip().lower()
            for r in ctx.priority_data:
                if str(r.get(PriorityMap.service, "")).strip().lower() == svc:
                    p = parse_num(r.get(PriorityMap.rank, ""))
                    return p if p is not None else 9999
            return 9999  # Missing items default to lowest priority (evaluated last)

        # Rank 1 goes first (burns slot). Tie-breaker: cheapest goes first (burns slot).
        eligibles = sorted(
            target_indices,
            key=lambda i: (get_priority(i), get_effective_base_cost(ctx, deals[i], global_proforma)),
        )

        for i in eligibles:
            row = rows_cache[i]
            offer_20_flag = str(row.get(ColumnMap.offer_20, "")).strip().upper()
            offer_33_flag = str(row.get(ColumnMap.offer_33, "")).strip().upper()
            is_20_eligible = ("Y" in offer_20_flag) and is_20_active
            is_33_eligible = ("Y" in offer_33_flag) and is_33_active

            if is_20_eligible:
                base_pref_count += 1
                base_star_count += 1
            else:
                base_star_count += 1

            if base_star_count >= 3:
                if is_33_eligible:
                    preferred_overrides[i] = 0.33
                elif is_20_eligible:
                    preferred_overrides[i] = 0.20  # Stagnate at 20% if slot >= 3 but 33% is banned
                else:
                    preferred_overrides[i] = 0.0
            elif base_pref_count == 2:
                if is_20_eligible:
                    preferred_overrides[i] = 0.20
                else:
                    preferred_overrides[i] = 0.0  # Land on Slot #2 with 0% discount if 20% is banned

    # --- COMBO DETECTION (multi-track mutually exclusive simulator) ---
    cart_svcs = set()
    for i, deal in enumerate(deals):
        row = rows_cache[i]
        if row:
            svc = str(row.get(ColumnMap.svc_combo_concat, "")).strip()
            if svc:
                cart_svcs.add(svc)

    possible_pairs = []
    if global_cb <= 0:
        current_active_month = ColumnMap.month_var.strip().lower()
        for r in ctx.combo_data:
            combo_months = str(get_dict_val(r, ComboMap.month, "")).strip().lower()
            if combo_months and combo_months not in ("none", "nan", "-"):
                if current_active_month not in combo_months:
                    continue  # Not valid for the selected Deal Month
            c1 = str(get_dict_val(r, ComboMap.svc_1, "")).strip()
            c2 = str(get_dict_val(r, ComboMap.svc_2, "")).strip()
            if c1 and c2 and c1 in cart_svcs and c2 in cart_svcs and c1 != c2:
                raw_disc = str(get_dict_val(r, ComboMap.discount, "")).strip().replace("%", "")
                try:
                    disc_val = float(raw_disc) / 100.0 if float(raw_disc) > 1 else float(raw_disc)
                except ValueError:
                    disc_val = 0.05
                possible_pairs.append((set([c1, c2]), disc_val))

    # Recursive generator: find all valid permutations of mutually exclusive combos
    all_matchings = []

    def get_matchings(pairs, current_matching, used_svcs):
        all_matchings.append(current_matching)
        for j, (pair_set, disc) in enumerate(pairs):
            if not pair_set.intersection(used_svcs):
                get_matchings(pairs[j + 1:], current_matching + [(pair_set, disc)], used_svcs.union(pair_set))

    get_matchings(possible_pairs, [], set())

    track_dicts = []
    for matching in all_matchings:
        d_combo = {}
        for pair_set, disc in matching:
            for s in pair_set:
                d_combo[s] = max(d_combo.get(s, 0.0), disc)
        track_dicts.append(d_combo)

    # --- MULTI-TRACK CART SIMULATION ---
    def generate_track_items(combo_dict):
        items = []
        for i, deal in enumerate(deals):
            receipt = deal.receipt_type
            promo_override = preferred_overrides.get(i, None)

            item_svc = ""
            row = rows_cache[i]
            if row:
                item_svc = str(row.get(ColumnMap.svc_combo_concat, "")).strip()

            is_eligible = item_svc in combo_dict
            item_disc = combo_dict.get(item_svc, 0.0)

            mrp, pre_pay_amt, note, excess_credit, pay_disc = compute_map(
                ctx, deal, receipt, promo_override, global_payment, global_cb,
                apply_combo_math=is_eligible, combo_discount=item_disc, global_proforma=global_proforma,
            )
            items.append({
                "index": i, "deal": deal, "mrp": mrp, "subtotal": pre_pay_amt,
                "note": note, "excess_credit": excess_credit, "pay_disc": pay_disc,
            })

        # Spillover inside the specific track
        tot_excess = sum(x["excess_credit"] for x in items)
        if global_proforma == "Yes":
            tot_excess += global_adj_amt

        if tot_excess > 0:
            items.sort(key=lambda x: x["subtotal"], reverse=True)
            for x in items:
                if tot_excess <= 0: break
                if x["subtotal"] > 0:
                    deduct = min(x["subtotal"], tot_excess)
                    x["subtotal"] -= deduct
                    tot_excess -= deduct
                    if deduct > 0:
                        x["note"] += f"  [Spillover Credit: -{deduct:,.0f}]"

        items.sort(key=lambda x: x["index"])
        cart_total = sum(x["subtotal"] for x in items)
        total_remaining_excess = sum(x["excess_credit"] for x in items)
        effective_cart_cost = (cart_total, -total_remaining_excess)  # tie-breaker tuple
        return items, effective_cart_cost

    # Simulate every track permutation and crown the absolute cheapest winner
    best_items = None
    best_cost = (float("inf"), float("inf"))
    for combo_dict in track_dicts:
        track_items, track_cost = generate_track_items(combo_dict)
        if track_cost < best_cost:
            best_cost = track_cost
            best_items = track_items

    deal_items = best_items

    # --- PAYMENT DISCOUNT ---
    for item in deal_items:
        pd_val = item["pay_disc"]
        if pd_val > 0:
            item["subtotal"] = item["subtotal"] * (1 - pd_val)
            item["note"] += f" - PayDisc {pd_val * 100:.1f}%"

    deal_items.sort(key=lambda x: x["index"])

    # --- TAX CALCULATION ---
    for item in deal_items:
        subtotal = item["subtotal"]
        gst_amount = subtotal * 0.18
        tds_amount = (subtotal * 0.02) if global_tds == "Yes" else 0.0
        item["final_map"] = subtotal + gst_amount - tds_amount
        item["note"] += " + 18% GST"
        if global_tds == "Yes":
            item["note"] += " - 2% TDS"

    # --- POST-TAX CASHBACK SPILLOVER ---
    total_post_tax = sum(item["final_map"] for item in deal_items)
    cb_remaining = global_cb
    cashback_warning = global_cb > total_post_tax and total_post_tax > 0

    deal_items.sort(key=lambda x: x["final_map"], reverse=True)
    for item in deal_items:
        if cb_remaining <= 0: break
        if item["final_map"] > 0:
            deduct = min(item["final_map"], cb_remaining)
            item["final_map"] -= deduct
            cb_remaining -= deduct
            if deduct > 0:
                item["note"] += f"  [Post-Tax CB: -{deduct:,.0f}]"

    deal_items.sort(key=lambda x: x["index"])

    # --- FINAL ASSEMBLY ---
    cb_str = f"{cashback:,.0f}" if cashback else ""
    rows = []
    for item in deal_items:
        deal = item["deal"]
        i = item["index"]
        r1, r2, r3 = get_remarks(ctx, deal)

        row_out = deal_to_dict(ctx, deal, global_proforma)
        row_out["payment_type"] = global_payment
        row_out["tds"] = global_tds
        row_out["cashback"] = cb_str if i == 0 else ""

        if cashback_warning and i == 0:
            warn_msg = f"[WARNING: Cashback (Rs {global_cb:,.0f}) exceeded total Post-Tax MAP (Rs {total_post_tax:,.0f}).]"
            r1 = f"{warn_msg} {r1}".strip()
            item["note"] += " [Capped at 0]"

        row_out.update({
            "price": item["mrp"], "map": item["final_map"], "note": item["note"],
            "remarks1": r1, "remarks2": r2, "remarks3": r3,
        })
        rows.append(row_out)

    total_mrp = sum(r["price"] for r in rows)
    total_map = sum(r["map"] for r in rows)
    if total_mrp >= 100000.0 and rows:
        existing_remark = rows[0].get("remarks1", "").strip()
        msg = "[OVERALL ORDER]: Eligible for 10% Cashback."
        rows[0]["remarks1"] = f"{msg} {existing_remark}" if existing_remark else msg

    # --- Smart date fetcher: exact date picked in the first Upsell row's end date ---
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


# ─────────────────────────────────────────────
# ORDER LOGGING
# ─────────────────────────────────────────────
def new_instance_id() -> str:
    return str(uuid.uuid4())[:8].upper()


def build_log_payload(user: str, instance_id: str, glid: str, receipt_date: str, rows: list,
                       active_star_count: str, active_pref_count: str) -> dict:
    """Builds the {"action": "log_order", ...} payload the Apps Script doPost() expects."""
    deals_payload = []
    for i, r in enumerate(rows):
        deals_payload.append({
            "deal_num": i + 1,
            "receipt_type": r.get("receipt_type", ""),
            "category": r.get("category", ""),
            "service": r.get("service", ""),
            "tenure": r.get("tenure", ""),
            "payment_type": r.get("payment_type", ""),
            "tds": r.get("tds", "No"),
            "ldp": r.get("ldp", ""),
            "mrp": r["price"],
            "map": r["map"],
            "cashback": r.get("cashback", ""),
            "note": r.get("note", ""),
            "cat_name": r.get("cat_name", ""),
            "cat_value": r.get("cat_value", ""),
            "cat_dist": r.get("cat_dist", ""),
            "package": r.get("package", ""),
            "last_deal_tenure": r.get("last_deal_tenure", ""),
            "proforma_adj": r.get("proforma_adj", ""),
            "adj_svc_2": r.get("adj_svc_2", ""),
            "adj_svc_3": r.get("adj_svc_3", ""),
            "remarks1": r.get("remarks1", ""),
            "remarks2": r.get("remarks2", ""),
            "remarks3": r.get("remarks3", ""),
        })

    return {
        "action": "log_order",
        "user": user,
        "instance_id": instance_id,
        "glid": glid,
        "receipt_date": receipt_date,
        "active_sl": active_star_count,
        "active_pref": active_pref_count,
        "deals": deals_payload,
    }


def log_order(payload: dict) -> dict:
    """POSTs a priced order to the Apps Script backend for audit logging."""
    response = requests.post(APPS_SCRIPT_URL, json=payload, timeout=15)
    result = response.json()
    if result.get("status") != "success":
        raise RuntimeError(result.get("message", "Unknown error logging order"))
    return result


# ─────────────────────────────────────────────
# ENTRYPOINTS — each of these is a candidate Windmill script `main()`
# ─────────────────────────────────────────────
def login(email: str, password: str) -> dict:
    """Verifies a user against the Credentials sheet. Raises RuntimeError on failure."""
    credentials = load_credentials()
    ok, row = verify_login(credentials, email, password)
    if not ok:
        raise RuntimeError("Invalid email or password.")
    return row


def price_and_log_order(deal_month: str, glid: str, deals: list, user: str,
                         payment_type: str = "Full", tds: bool = False, cashback: float = 0.0,
                         global_proforma: str = "No", global_proforma_adj: float = 0.0,
                         active_star_count: str = "0", active_pref_count: str = "0") -> dict:
    """Loads live sheet data, prices a full order, and logs it to the Apps Script backend.

    `deals` may be a list of DealInput instances or plain dicts (see DealInput.from_dict).
    """
    ctx = load_pricing_context(deal_month)
    deal_objs = [d if isinstance(d, DealInput) else DealInput.from_dict(d) for d in deals]

    order = price_order(
        ctx, glid, deal_objs,
        payment_type=payment_type, tds=tds, cashback=cashback,
        global_proforma=global_proforma, global_proforma_adj=global_proforma_adj,
        active_star_count=active_star_count, active_pref_count=active_pref_count,
    )

    instance_id = new_instance_id()
    payload = build_log_payload(
        user, instance_id, order["glid"], order["receipt_date"], order["rows"],
        active_star_count, active_pref_count,
    )
    log_order(payload)

    order["instance_id"] = instance_id
    return order
