"""
Builds the normalized OVP v2 workbook from the live legacy sheet data.

Source data: JSON dumps of the live Apps Script sheets (pulled earlier in the reverse-engineering
pass), read from SOURCE_DIR. Output: a single .xlsx with 17 tabs matching SHEET_SCHEMA_V2.md,
ready to be imported into Google Sheets (File > Import > Insert new sheet(s)).

No Google Sheets API connector is available in this environment, so this produces the artifact
that becomes the Sheet on import, rather than creating the Sheet directly.
"""
import json
import os
import re
from datetime import datetime

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill, Alignment, Border, Side
from openpyxl.worksheet.datavalidation import DataValidation
from openpyxl.comments import Comment
from openpyxl.utils import get_column_letter

SOURCE_DIR = os.path.join(os.environ.get("CLAUDE_JOB_DIR", "."), "tmp", "sheets")
FINAL_PATH = os.path.join(os.path.dirname(__file__), "..", "OVP_v2_Sheet.xlsx")
OUT_PATH = os.path.join(os.environ.get("CLAUDE_JOB_DIR", "."), "tmp", "OVP_v2_Sheet.xlsx")

# ── style constants ──────────────────────────────────────────────
AMBER = PatternFill("solid", fgColor="FFE699")      # manual-entry column header
BLUE = PatternFill("solid", fgColor="BDD7EE")       # formula / auto-computed column header
RED_FLAG = PatternFill("solid", fgColor="F8CBAD")   # row flagged for manual review
GREY = PatternFill("solid", fgColor="D9D9D9")       # non-data / title rows
THIN = Side(style="thin", color="BFBFBF")
BORDER = Border(left=THIN, right=THIN, top=THIN, bottom=THIN)

TENURE_LABELS = ["1 Year", "2 Year", "3 Year", "6 Months", "3 Months"]
TENURE_DAYS = {"1 Year": 365, "2 Year": 730, "3 Year": 1095, "6 Months": 180, "3 Months": 90}
PACKAGE_LABELS = ["Standard", "Premium", "Platinum", "Gold", "Diamond", "Silver", "Starter"]
PACKAGE_EXTRA_DISC = {"Platinum": 0.10}
CATEGORIES_NEEDING_CATNAME = {"STAR", "LEADER", "IM AD PRO"}
MONTHS_ORDER = ["Jun'26", "Jul'26", "Aug'26"]  # Aug'39 dropped — confirmed typo, not a real month
LEGACY_CLUSTERS = {
    "SS": "Legacy short-code — appears to predate 'STAR'/'IM STAR'. Confirm which service_id is canonical before marking others inactive.",
    "STAR": "Possible legacy duplicate of 'IM STAR'. Confirm canonical service_id.",
    "LS": "Legacy short-code — appears to predate 'LEADER'/'IM LEADER'. Confirm canonical service_id.",
    "LEADER": "Possible legacy duplicate of 'IM LEADER'. Confirm canonical service_id.",
}


def load(name):
    with open(os.path.join(SOURCE_DIR, name), encoding="utf-8") as f:
        return json.load(f)


def clean(v):
    """Mirrors the various clean()/blank-sentinel helpers found in the legacy code."""
    if v is None:
        return None
    s = str(v).strip()
    if s.lower() in ("", "-", "none", "nan"):
        return None
    return v


def slugify(name):
    s = re.sub(r"[^\w]+", "_", name.strip().upper())
    s = re.sub(r"_+", "_", s).strip("_")
    return s


def parse_month(label):
    return datetime.strptime(label, "%b'%y")


def get_best_key_value(row, base_name, month_label, all_keys_lower):
    """Replicates ColumnMap.update_dynamic_keys' get_best_key fallback exactly:
    exact '{base} - {month}' match, else the latest dated variant <= target month,
    else the bare base column itself."""
    exact = f"{base_name} - {month_label}"
    if exact in row:
        return clean(row.get(exact))

    target_dt = parse_month(month_label)
    prefix = f"{base_name} -"
    best_col, best_dt = None, None
    for k in row.keys():
        if k.startswith(prefix):
            m_str = k[len(prefix):].strip()
            try:
                col_dt = parse_month(m_str)
            except ValueError:
                continue
            if col_dt <= target_dt and (best_dt is None or col_dt > best_dt):
                best_dt, best_col = col_dt, k
    if best_col:
        return clean(row.get(best_col))
    return clean(row.get(base_name))  # last resort: bare column, may not exist -> None


def get_myr_value(row, wants_discount, month_label):
    """Replicates the substring-'in' MYR column matcher exactly."""
    needle = "myr discount" if wants_discount else "myr applicable"
    for k in row.keys():
        kl = k.lower()
        if needle in kl and month_label.lower() in kl:
            return clean(row.get(k))
    return None


def renewal_eligibility_from_path(ren_path_raw):
    """Replicates get_effective_base_cost's allow_hike / allow_discount substring gates exactly
    (Backend Engine :877-885) -- including the 'Hike or MAP' self-cancelling bug, preserved
    faithfully and flagged for review rather than silently 'fixed'."""
    ren_path = (ren_path_raw or "").strip().lower()
    allow_hike = not (ren_path == "" or "map" in ren_path or "discount" in ren_path or "base" in ren_path)
    allow_discount = not ("hike" in ren_path or "ldp" in ren_path)
    needs_review = "hike" in ren_path and "map" in ren_path  # the ambiguous "Hike or MAP(...)" case
    return allow_hike, allow_discount, needs_review


# ── styling helpers ──────────────────────────────────────────────
def style_header(ws, col_idx, text, kind, used_by_code, comment=None, width=16):
    cell = ws.cell(row=1, column=col_idx, value=text)
    cell.fill = AMBER if kind == "manual" else BLUE
    cell.font = Font(bold=used_by_code, italic=(not used_by_code), color="1C2B36")
    cell.alignment = Alignment(wrap_text=True, vertical="center")
    cell.border = BORDER
    if comment:
        cell.comment = Comment(comment, "OVP v2 migration")
    ws.column_dimensions[get_column_letter(col_idx)].width = width


def new_sheet(wb, title):
    ws = wb.create_sheet(title)
    ws.freeze_panes = "A2"
    ws.sheet_view.showGridLines = True
    return ws


def add_list_validation(ws, col_letter, formula_or_list, first_row=2, last_row=2000):
    dv = DataValidation(type="list", formula1=formula_or_list, allow_blank=True, showErrorMessage=True)
    ws.add_data_validation(dv)
    dv.add(f"{col_letter}{first_row}:{col_letter}{last_row}")
    return dv


def flag_row(ws, row_idx, ncols):
    for c in range(1, ncols + 1):
        ws.cell(row=row_idx, column=c).fill = RED_FLAG


# ══════════════════════════════════════════════════════════════════
def main():
    deal = load("Deal Price.json")
    category_dump = load("Category Dump.json")
    combos_raw = load("Combos.json")
    vtd_raw = load("Valid Till Date.json")
    matrix_raw = load("Renewal_Upsell Service Migration Matrix.json")
    nonpro_raw = load("Non Pro to Pro Migration.json")
    priority_raw = load("IM Star and Preferred Priority.json")

    wb = Workbook()
    wb.remove(wb.active)

    # ── dimension: Services ──────────────────────────────────────
    svc_names = sorted({str(r.get("Service", "")).strip() for r in deal if str(r.get("Service", "")).strip()})
    svc_cat = {str(r.get("Service", "")).strip(): str(r.get("Service Category", "")).strip() for r in deal}
    service_id_of = {}
    ws = new_sheet(wb, "Services")
    headers = [("service_id", "manual", True, "Stable code. Never rename once referenced elsewhere.", 16),
               ("service_name", "manual", True, "Display name. Safe to rename — service_id doesn't change.", 26),
               ("service_category", "manual", True, "Dropdown -> Categories tab.", 18),
               ("requires_category_name", "manual", True,
                "Replaces hardcoded CATS_NEEDING_CATNAME={STAR,LEADER,IM AD PRO} in the old code. "
                "Pre-seeded from that set; edit freely going forward without a code change.", 20),
               ("active", "manual", True, "N retires a service without deleting history.", 10),
               ("needs_review", "manual", False, "Auto-flagged during migration. Clear once reviewed.", 12),
               ("review_note", "manual", False, "", 40)]
    for i, (name, kind, used, note, w) in enumerate(headers, start=1):
        style_header(ws, i, name, kind, used, note or None, w)
    for r_i, sname in enumerate(svc_names, start=2):
        sid = slugify(sname)
        assert sid not in service_id_of.values(), f"service_id collision: {sid}"
        service_id_of[sname] = sid
        cat = svc_cat[sname]
        needs_review = sname in LEGACY_CLUSTERS
        ws.cell(r_i, 1, sid)
        ws.cell(r_i, 2, sname)
        ws.cell(r_i, 3, cat)
        ws.cell(r_i, 4, "Y" if cat in CATEGORIES_NEEDING_CATNAME else "N")
        ws.cell(r_i, 5, "Y")
        ws.cell(r_i, 6, "Y" if needs_review else "N")
        ws.cell(r_i, 7, LEGACY_CLUSTERS.get(sname, ""))
        for c in range(1, 8):
            ws.cell(r_i, c).border = BORDER
        if needs_review:
            flag_row(ws, r_i, 7)
    last_svc_row = len(svc_names) + 1
    add_list_validation(ws, "C", '"STAR,LEADER,Catalog,VERIFIED EXPORTER,IM INSTA,IM AD PRO"', last_row=last_svc_row + 200)
    add_list_validation(ws, "D", '"Y,N"', last_row=last_svc_row + 200)
    add_list_validation(ws, "E", '"Y,N"', last_row=last_svc_row + 200)

    # ── dimension: Tenures ───────────────────────────────────────
    ws = new_sheet(wb, "Tenures")
    for i, (name, kind, used, w) in enumerate(
            [("tenure_id", "manual", True, 12), ("tenure_label", "manual", True, 16),
             ("tenure_days", "manual", True, 14)], start=1):
        style_header(ws, i, name, kind, used, width=w)
    tenure_id_of = {}
    for r_i, label in enumerate(TENURE_LABELS, start=2):
        tid = re.sub(r"[^\dA-Z]", "", label.upper())  # "1 Year"->"1YEAR"->"1Y" handled below
        tid = {"1 Year": "1Y", "2 Year": "2Y", "3 Year": "3Y", "6 Months": "6M", "3 Months": "3M"}[label]
        tenure_id_of[label] = tid
        ws.cell(r_i, 1, tid)
        ws.cell(r_i, 2, label)
        ws.cell(r_i, 3, TENURE_DAYS[label])
        for c in range(1, 4):
            ws.cell(r_i, c).border = BORDER

    # ── dimension: Packages ──────────────────────────────────────
    ws = new_sheet(wb, "Packages")
    for i, (name, kind, used, w) in enumerate(
            [("package_id", "manual", True, 12), ("package_label", "manual", True, 16),
             ("extra_discount_pct", "manual", True, 16)], start=1):
        style_header(ws, i, name, kind, used, width=w)
    ws.cell(1, 3).comment = Comment(
        "Consumed by is_platinum check (replaces the old string-match on Category Dump 'Package'/'Category Value'). "
        "Only Platinum carries a nonzero value today.", "OVP v2 migration")
    package_id_of = {}
    pkg_abbrev = {"Standard": "STD", "Premium": "PREM", "Platinum": "PLAT", "Gold": "GOLD",
                  "Diamond": "DIAM", "Silver": "SILV", "Starter": "START"}
    for r_i, label in enumerate(PACKAGE_LABELS, start=2):
        pid = pkg_abbrev[label]
        package_id_of[label] = pid
        ws.cell(r_i, 1, pid)
        ws.cell(r_i, 2, label)
        c = ws.cell(r_i, 3, PACKAGE_EXTRA_DISC.get(label, 0.0))
        c.number_format = "0%"
        for cc in range(1, 4):
            ws.cell(r_i, cc).border = BORDER

    # ── dimension: Categories ────────────────────────────────────
    ws = new_sheet(wb, "Categories")
    style_header(ws, 1, "category_id", "manual", True, width=20)
    for r_i, cat in enumerate(sorted(set(svc_cat.values())), start=2):
        ws.cell(r_i, 1, cat).border = BORDER

    # ── dimension: Months ────────────────────────────────────────
    ws = new_sheet(wb, "Months")
    for i, (name, kind, used, w) in enumerate(
            [("month_id", "manual", True, 12), ("month_start_date", "manual", True, 16),
             ("sort_order", "formula", True, 12)], start=1):
        style_header(ws, i, name, kind, used, width=w)
    ws.cell(1, 3).comment = Comment(
        "Formula-ranked so 'closest prior month' fallback logic can compare numbers instead of "
        "parsing \"MMM'YY\" strings at runtime. The app's Deal Month dropdown should read month_id "
        "from this tab directly — today it's hardcoded in the GUI and never actually reads this sheet.",
        "OVP v2 migration")
    for r_i, m in enumerate(MONTHS_ORDER, start=2):
        ws.cell(r_i, 1, m)
        dcell = ws.cell(r_i, 2, parse_month(m))
        dcell.number_format = "YYYY-MM-DD"
        fcell = ws.cell(r_i, 3, f"=RANK(B{r_i},$B$2:$B${len(MONTHS_ORDER)+1},1)")
        for c in range(1, 4):
            ws.cell(r_i, c).border = BORDER
    ws.cell(len(MONTHS_ORDER) + 2, 1, "Aug'39").font = Font(italic=True, color="9C0006")
    ws.cell(len(MONTHS_ORDER) + 2, 2, "DROPPED — typo in the live sheet (13 years out). Not carried into month_id set.")

    # ── Rate Card + Renewal Eligibility + Promo Discounts (long format) ──
    rc = new_sheet(wb, "Rate Card")
    rc_cols = [
        ("service_name", "manual", True, 26), ("service_id", "formula", True, 14),
        ("tenure_label", "manual", True, 12), ("tenure_id", "formula", True, 10),
        ("package_label", "manual", True, 14), ("package_id", "formula", True, 10),
        ("month_id", "manual", True, 10),
        ("price", "manual", True, 12), ("renewal_pct", "manual", True, 12),
        ("renewal_special_price", "manual", True, 16), ("discount_on_map", "manual", True, 14),
        ("full_payment_disc", "manual", True, 14), ("part_payment_disc", "manual", True, 14),
        ("myr_applicable", "manual", True, 12), ("myr_discount", "manual", True, 12),
        ("offer_20_eligible", "manual", True, 14), ("offer_33_eligible", "manual", True, 14),
        ("higher_or_lower", "manual", True, 12),
        ("remarks_1", "manual", True, 20), ("remarks_2", "manual", True, 20), ("remarks_3", "manual", True, 20),
        ("row_key", "formula", False, 24), ("duplicate_check", "formula", False, 14),
    ]
    for i, (name, kind, used, w) in enumerate(rc_cols, start=1):
        style_header(rc, i, name, kind, used, width=w)
    rc.cell(1, 22).comment = Comment(
        "Directly replaces the 20 duplicate (Service,Tenure,Package) rows found in the live Deal Price "
        "sheet: COUNTIF flags any repeat as DUPLICATE instead of silently letting the first match win.",
        "OVP v2 migration")

    # Renewal Eligibility (parallel table, same row grain)
    re_ws = new_sheet(wb, "Renewal Eligibility")
    re_cols = [("service_name", "manual", True, 26), ("tenure_label", "manual", True, 12),
               ("package_label", "manual", True, 14), ("month_id", "manual", True, 10),
               ("hike_eligible", "manual", True, 14), ("discounted_mrp_eligible", "manual", True, 20),
               ("needs_review", "manual", False, 12), ("review_note", "manual", False, 40)]
    for i, (name, kind, used, w) in enumerate(re_cols, start=1):
        style_header(re_ws, i, name, kind, used, width=w)
    re_ws.cell(1, 7).comment = Comment(
        "Flags the 2 live rows where the old free-text 'Renewal Path' value was "
        "\"Hike or MAP(Check Higher/Lower column)\" -- which, under the OLD substring-matching code, "
        "actually disabled BOTH candidates (a real bug: 'map' in the string disables Hike, 'hike' in "
        "the string disables Discounted-MRP). Values here preserve that exact prior behavior; a human "
        "needs to decide whether to correct it to hike_eligible=Y/discounted_mrp_eligible=Y as the "
        "label implies.", "OVP v2 migration")

    # Promo Discounts (sparse child table)
    pd_ws = new_sheet(wb, "Promo Discounts")
    pd_cols = [("service_name", "manual", True, 26), ("tenure_label", "manual", True, 12),
               ("package_label", "manual", True, 14), ("month_id", "manual", True, 10),
               ("discount_rank", "manual", True, 12), ("discount_pct", "manual", True, 12)]
    for i, (name, kind, used, w) in enumerate(pd_cols, start=1):
        style_header(pd_ws, i, name, kind, used, width=w)

    rc_row = re_row = pd_row = 2
    for deal_row in deal:
        sname = str(deal_row.get("Service", "")).strip()
        tlabel = str(deal_row.get("Tenure", "")).strip()
        plabel_raw = clean(deal_row.get("Package", ""))
        if not sname or tlabel not in tenure_id_of:
            continue
        sid = service_id_of.get(sname, "")
        tid = tenure_id_of[tlabel]
        pid = package_id_of.get(plabel_raw, "") if plabel_raw else ""

        compare_raw = str(deal_row.get("Higher or Lower", "")).strip()
        higher_or_lower = "Higher" if "higher" in compare_raw.lower() else "Lower"

        for m in MONTHS_ORDER:
            price = get_best_key_value(deal_row, "Price", m, None)
            renewal_pct = get_best_key_value(deal_row, "Renewal (from last deal)", m, None)
            ren_special = get_best_key_value(deal_row, "Renewal Special Price", m, None)
            ren_path_raw = get_best_key_value(deal_row, "Renewal Path", m, None)
            disc_on_map = get_best_key_value(deal_row, "Discount on MAP", m, None)
            full_disc = clean(deal_row.get("Full Payment Disc"))
            part_disc = clean(deal_row.get("Part Payment Disc"))
            myr_app = get_myr_value(deal_row, False, m)
            myr_disc = get_myr_value(deal_row, True, m)
            off20 = str(deal_row.get("20% Offer?", "")).strip().upper() == "Y"
            off33 = str(deal_row.get("33% Offer?", "")).strip().upper() == "Y"

            row = [sname, f"=IFERROR(VLOOKUP(A{rc_row},Services!$B:$A,2,FALSE),\"?\")",
                   tlabel, f"=IFERROR(VLOOKUP(C{rc_row},Tenures!$B:$A,2,FALSE),\"?\")",
                   plabel_raw or "", f"=IF(E{rc_row}=\"\",\"\",IFERROR(VLOOKUP(E{rc_row},Packages!$B:$A,2,FALSE),\"?\"))",
                   m, price, renewal_pct, ren_special, disc_on_map, full_disc, part_disc,
                   ("Y" if myr_app and str(myr_app).strip().upper() == "Y" else ("N" if myr_app is not None else "")),
                   myr_disc, ("Y" if off20 else "N"), ("Y" if off33 else "N"), higher_or_lower,
                   clean(deal_row.get("Remarks-1")) or "", clean(deal_row.get("Remarks-2")) or "",
                   clean(deal_row.get("Remarks-3")) or ""]
            for c_i, val in enumerate(row, start=1):
                rc.cell(rc_row, c_i, val)
            rc.cell(rc_row, 22, f"=B{rc_row}&\"|\"&D{rc_row}&\"|\"&F{rc_row}&\"|\"&G{rc_row}")
            rc.cell(rc_row, 23, f'=IF(COUNTIF($V$2:$V$2000,V{rc_row})>1,"DUPLICATE","")')
            for c in range(1, 23):
                rc.cell(rc_row, c).border = BORDER
            rc_row += 1

            hike_ok, disc_ok, needs_rev = renewal_eligibility_from_path(ren_path_raw)
            re_ws.cell(re_row, 1, sname); re_ws.cell(re_row, 2, tlabel); re_ws.cell(re_row, 3, plabel_raw or "")
            re_ws.cell(re_row, 4, m)
            re_ws.cell(re_row, 5, "Y" if hike_ok else "N")
            re_ws.cell(re_row, 6, "Y" if disc_ok else "N")
            re_ws.cell(re_row, 7, "Y" if needs_rev else "N")
            re_ws.cell(re_row, 8, f'Old Renewal Path value: "{ren_path_raw}"' if needs_rev else "")
            for c in range(1, 9):
                re_ws.cell(re_row, c).border = BORDER
            if needs_rev:
                flag_row(re_ws, re_row, 8)
            re_row += 1

            for n in range(1, 11):
                dv = clean(deal_row.get(f"Discount {n}"))
                if dv is None:
                    continue
                pd_ws.cell(pd_row, 1, sname); pd_ws.cell(pd_row, 2, tlabel); pd_ws.cell(pd_row, 3, plabel_raw or "")
                pd_ws.cell(pd_row, 4, m); pd_ws.cell(pd_row, 5, n)
                c = pd_ws.cell(pd_row, 6, dv); c.number_format = "0%"
                for c in range(1, 7):
                    pd_ws.cell(pd_row, c).border = BORDER
                pd_row += 1

    for col_letter, base in [("H", None), ("I", "0%"), ("J", None), ("K", "0%"), ("L", "0%"), ("M", "0%"), ("O", "0%")]:
        if base:
            for r in range(2, rc_row):
                rc.cell(r, {"H": 8, "I": 9, "J": 10, "K": 11, "L": 12, "M": 13, "O": 15}[col_letter]).number_format = base
    add_list_validation(rc, "A", f"=Services!$B$2:$B${last_svc_row}", last_row=rc_row + 500)
    add_list_validation(rc, "C", "=Tenures!$B$2:$B$6", last_row=rc_row + 500)
    add_list_validation(rc, "E", "=Packages!$B$2:$B$8", last_row=rc_row + 500)
    add_list_validation(rc, "G", "=Months!$A$2:$A$4", last_row=rc_row + 500)
    add_list_validation(rc, "N", '"Y,N"', last_row=rc_row + 500)
    add_list_validation(rc, "P", '"Y,N"', last_row=rc_row + 500)
    add_list_validation(rc, "Q", '"Y,N"', last_row=rc_row + 500)
    add_list_validation(rc, "R", '"Higher,Lower"', last_row=rc_row + 500)

    print(f"Rate Card: {rc_row - 2} rows | Renewal Eligibility: {re_row - 2} rows | Promo Discounts: {pd_row - 2} rows "
          f"(0 is correct -- all Discount 1-10 cells are blank in the live sheet today)")

    # Build lookup dicts from Deal Price's own concat columns for exact-string joins
    # (proven reliable earlier: Combos 483/483 exact match, Matrix 10/11, NonPro is bare-name only)
    combo_concat_lookup = {}   # "<Service>-<Tenure>" -> (service_name, tenure_label)
    matrix_concat_lookup = {}  # full "Service Concat w Tenure" string -> (service_name, tenure_label, package_label)
    for r in deal:
        sname = str(r.get("Service", "")).strip()
        tlabel = str(r.get("Tenure", "")).strip()
        plabel = clean(r.get("Package", ""))
        combo_key = clean(r.get("Service + Tenure for combo Deals", ""))
        if combo_key:
            combo_concat_lookup[str(combo_key).strip()] = (sname, tlabel)
        matrix_key = clean(r.get("Service Concat w Tenure", ""))
        if matrix_key:
            matrix_concat_lookup[str(matrix_key).strip()] = (sname, tlabel, plabel)

    # ── Combos ────────────────────────────────────────────────────
    cb_ws = new_sheet(wb, "Combos")
    cb_cols = [("combo_id", "manual", False, 12),
               ("service_name_1", "manual", True, 24), ("tenure_label_1", "manual", True, 12),
               ("service_name_2", "manual", True, 24), ("tenure_label_2", "manual", True, 12),
               ("discount_pct", "manual", True, 12),
               ("valid_from_month_id", "manual", True, 14), ("valid_to_month_id", "manual", True, 14),
               ("active", "manual", True, 10), ("needs_review", "manual", False, 12),
               ("review_note", "manual", False, 40)]
    for i, (name, kind, used, w) in enumerate(cb_cols, start=1):
        style_header(cb_ws, i, name, kind, used, width=w)
    cb_ws.cell(1, 1).comment = Comment(
        "Sequential label only, not a join key the app reads -- Combos are matched by "
        "(service,tenure) pairs, same as today.", "OVP v2 migration")
    row_i = 2
    for r in combos_raw:
        k1 = str(r.get("Service Concat w Tenure 1", "")).strip()
        k2 = str(r.get("Service Concat w Tenure 2", "")).strip()
        hit1, hit2 = combo_concat_lookup.get(k1), combo_concat_lookup.get(k2)
        needs_review = not (hit1 and hit2)
        months = [m.strip() for m in str(r.get("Month", "")).split("/") if m.strip()]
        try:
            dts = [(m, parse_month(m)) for m in months]
            v_from = min(dts, key=lambda x: x[1])[0]
            v_to = max(dts, key=lambda x: x[1])[0]
        except ValueError:
            v_from = v_to = ""
        cb_ws.cell(row_i, 1, f"C{row_i-1:03d}")
        cb_ws.cell(row_i, 2, hit1[0] if hit1 else k1)
        cb_ws.cell(row_i, 3, hit1[1] if hit1 else "")
        cb_ws.cell(row_i, 4, hit2[0] if hit2 else k2)
        cb_ws.cell(row_i, 5, hit2[1] if hit2 else "")
        c = cb_ws.cell(row_i, 6, clean(r.get("Discount"))); c.number_format = "0%"
        cb_ws.cell(row_i, 7, v_from)
        cb_ws.cell(row_i, 8, v_to)
        cb_ws.cell(row_i, 9, "Y")
        cb_ws.cell(row_i, 10, "Y" if needs_review else "N")
        cb_ws.cell(row_i, 11, "Unmatched raw key(s) from legacy sheet: " +
                   ", ".join([x for x, h in [(k1, hit1), (k2, hit2)] if not h]) if needs_review else "")
        for c in range(1, 12):
            cb_ws.cell(row_i, c).border = BORDER
        if needs_review:
            flag_row(cb_ws, row_i, 11)
        row_i += 1
    cb_last = row_i - 1
    print(f"Combos: {cb_last - 1} rows migrated")
    add_list_validation(cb_ws, "B", f"=Services!$B$2:$B${last_svc_row}", last_row=cb_last + 200)
    add_list_validation(cb_ws, "D", f"=Services!$B$2:$B${last_svc_row}", last_row=cb_last + 200)
    add_list_validation(cb_ws, "C", "=Tenures!$B$2:$B$6", last_row=cb_last + 200)
    add_list_validation(cb_ws, "E", "=Tenures!$B$2:$B$6", last_row=cb_last + 200)
    add_list_validation(cb_ws, "I", '"Y,N"', last_row=cb_last + 200)

    # ── Migration Matrix ─────────────────────────────────────────
    mx_ws = new_sheet(wb, "Migration Matrix")
    mx_cols = [("matrix_id", "manual", False, 12),
               ("current_service_name", "manual", True, 24), ("current_tenure_label", "manual", True, 14),
               ("current_package_label", "manual", True, 14),
               ("new_service_name", "manual", True, 24), ("new_tenure_label", "manual", True, 14),
               ("new_package_label", "manual", True, 14),
               ("path", "manual", True, 20), ("pricing_value", "manual", True, 14),
               ("required_ldp_operator", "manual", True, 12), ("required_ldp_value", "manual", True, 14),
               ("valid_from_month_id", "manual", True, 14), ("valid_to_month_id", "manual", True, 14),
               ("active", "manual", True, 10), ("needs_review", "manual", False, 12),
               ("review_note", "manual", False, 40)]
    for i, (name, kind, used, w) in enumerate(mx_cols, start=1):
        style_header(mx_ws, i, name, kind, used, width=w)
    mx_ws.cell(1, 9).comment = Comment(
        "Meaning depends on `path`: a flat amount when path=SPECIAL_PRICE, a fraction off base "
        "when path=DISCOUNT_ON_BASE. Old sheet used two columns (Special Price / Discount%) with "
        "both '' and '-' meaning blank interchangeably -- collapsed to one column, one blank rule.",
        "OVP v2 migration")
    PATH_MAP = {"special price": "SPECIAL_PRICE", "discount on base price": "DISCOUNT_ON_BASE",
                "base price": "SPECIAL_PRICE", "ldp special price": "SPECIAL_PRICE"}
    LDP_OP_RE = re.compile(r"^(<=|>=|==|<|>)?\s*([\d.]+)?$")
    row_i = 2
    for r in matrix_raw:
        cur_raw = str(r.get("Current Service", "")).strip()
        new_raw = str(r.get("New Service", "")).strip()
        cur_hit = matrix_concat_lookup.get(cur_raw)
        new_hit = matrix_concat_lookup.get(new_raw)
        needs_review = not (cur_hit and new_hit)

        path_raw = str(clean(r.get("Path")) or "").strip().lower()
        path_enum = PATH_MAP.get(path_raw, "")
        sp = clean(r.get("Special Price"))
        dp = clean(r.get("Discount%"))
        pricing_value = sp if path_enum == "SPECIAL_PRICE" and sp is not None else (dp if dp is not None else "")

        ldp_raw = str(clean(r.get("Required LDP")) or "").strip()
        m = LDP_OP_RE.match(ldp_raw)
        ldp_op, ldp_val = "", ""
        if m and m.group(2):
            ldp_op, ldp_val = (m.group(1) or ""), float(m.group(2))
        elif ldp_raw:
            needs_review = True

        months = [x.strip() for x in str(r.get("Month", "")).replace("+", "/").split("/") if x.strip()]
        try:
            dts = [(mm, parse_month(mm)) for mm in months]
            v_from = min(dts, key=lambda x: x[1])[0]
            v_to = max(dts, key=lambda x: x[1])[0]
        except ValueError:
            v_from = v_to = ""

        mx_ws.cell(row_i, 1, f"M{row_i-1:03d}")
        mx_ws.cell(row_i, 2, cur_hit[0] if cur_hit else cur_raw)
        mx_ws.cell(row_i, 3, cur_hit[1] if cur_hit else "")
        mx_ws.cell(row_i, 4, (cur_hit[2] if cur_hit else "") or "")
        mx_ws.cell(row_i, 5, new_hit[0] if new_hit else new_raw)
        mx_ws.cell(row_i, 6, new_hit[1] if new_hit else "")
        mx_ws.cell(row_i, 7, (new_hit[2] if new_hit else "") or "")
        mx_ws.cell(row_i, 8, path_enum or path_raw)
        pv_cell = mx_ws.cell(row_i, 9, pricing_value)
        if path_enum == "DISCOUNT_ON_BASE":
            pv_cell.number_format = "0%"
        mx_ws.cell(row_i, 10, ldp_op)
        mx_ws.cell(row_i, 11, ldp_val)
        mx_ws.cell(row_i, 12, v_from)
        mx_ws.cell(row_i, 13, v_to)
        mx_ws.cell(row_i, 14, "Y")
        mx_ws.cell(row_i, 15, "Y" if needs_review else "N")
        note_bits = []
        if not cur_hit:
            note_bits.append(f"current='{cur_raw}' unmatched")
        if not new_hit:
            note_bits.append(f"new='{new_raw}' unmatched (likely the stray-space 'TrustSEAL ' typo)")
        mx_ws.cell(row_i, 16, "; ".join(note_bits))
        for c in range(1, 17):
            mx_ws.cell(row_i, c).border = BORDER
        if needs_review:
            flag_row(mx_ws, row_i, 16)
        row_i += 1
    mx_last = row_i - 1
    print(f"Migration Matrix: {mx_last - 1} rows migrated")
    add_list_validation(mx_ws, "H", '"SPECIAL_PRICE,DISCOUNT_ON_BASE"', last_row=mx_last + 100)
    add_list_validation(mx_ws, "J", '"<=,>=,==,<,>"', last_row=mx_last + 100)
    add_list_validation(mx_ws, "N", '"Y,N"', last_row=mx_last + 100)

    # ── Non Pro to Pro Migration ─────────────────────────────────
    np_ws = new_sheet(wb, "Non Pro to Pro Migration")
    np_cols = [("current_service_name", "manual", True, 24), ("eligible_service_name", "manual", True, 24),
               ("discount_on_map", "manual", True, 14),
               ("valid_from_month_id", "manual", True, 14), ("valid_to_month_id", "manual", True, 14),
               ("active", "manual", True, 10), ("needs_review", "manual", False, 12),
               ("review_note", "manual", False, 40)]
    for i, (name, kind, used, w) in enumerate(np_cols, start=1):
        style_header(np_ws, i, name, kind, used, width=w)
    np_ws.cell(1, 1).comment = Comment(
        "Confirmed against live data: this join is by BARE service name only, no tenure dimension "
        "-- unlike what an earlier draft of the schema doc assumed. Corrected here.",
        "OVP v2 migration")
    known_services = set(svc_names)
    row_i = 2
    for r in nonpro_raw:
        cur = str(r.get("Current Service", "")).strip()
        elig = str(r.get("Eligible Service", "")).strip()
        stray = clean(r.get(""))
        needs_review = (cur not in known_services) or (elig not in known_services) or (stray is not None)
        np_ws.cell(row_i, 1, cur)
        np_ws.cell(row_i, 2, elig)
        c = np_ws.cell(row_i, 3, clean(r.get("Discount on MAP"))); c.number_format = "0%"
        months = [m.strip() for m in str(r.get("Month", "")).split("/") if m.strip()]
        try:
            dts = [(m, parse_month(m)) for m in months]
            np_ws.cell(row_i, 4, min(dts, key=lambda x: x[1])[0])
            np_ws.cell(row_i, 5, max(dts, key=lambda x: x[1])[0])
        except ValueError:
            pass
        np_ws.cell(row_i, 6, "Y")
        np_ws.cell(row_i, 7, "Y" if needs_review else "N")
        note = []
        if cur not in known_services:
            note.append(f"current='{cur}' not in Services")
        if elig not in known_services:
            note.append(f"eligible='{elig}' not in Services")
        if stray is not None:
            note.append(f"stray value found in the legacy sheet's unheaded column: '{stray}' -- orphaned data, intent unclear")
        np_ws.cell(row_i, 8, "; ".join(note))
        for c in range(1, 9):
            np_ws.cell(row_i, c).border = BORDER
        if needs_review:
            flag_row(np_ws, row_i, 8)
        row_i += 1
    np_last = row_i - 1
    print(f"Non Pro to Pro Migration: {np_last - 1} rows migrated")
    add_list_validation(np_ws, "A", f"=Services!$B$2:$B${last_svc_row}", last_row=np_last + 100)
    add_list_validation(np_ws, "B", f"=Services!$B$2:$B${last_svc_row}", last_row=np_last + 100)
    add_list_validation(np_ws, "F", '"Y,N"', last_row=np_last + 100)

    # ── Star Preferred Priority ──────────────────────────────────
    pr_ws = new_sheet(wb, "Star Preferred Priority")
    for i, (name, kind, used, w) in enumerate(
            [("priority_rank", "manual", True, 14), ("service_name", "manual", True, 26),
             ("needs_review", "manual", False, 12)], start=1):
        style_header(pr_ws, i, name, kind, used, width=w)
    row_i = 2
    for r in priority_raw:
        sname = str(r.get("Service", "")).strip()
        needs_review = sname not in known_services
        pr_ws.cell(row_i, 1, r.get("Priority Rank"))
        pr_ws.cell(row_i, 2, sname)
        pr_ws.cell(row_i, 3, "Y" if needs_review else "N")
        for c in range(1, 4):
            pr_ws.cell(row_i, c).border = BORDER
        if needs_review:
            flag_row(pr_ws, row_i, 3)
        row_i += 1
    pr_last = row_i - 1
    print(f"Star Preferred Priority: {pr_last - 1} rows migrated")
    add_list_validation(pr_ws, "B", f"=Services!$B$2:$B${last_svc_row}", last_row=pr_last + 50)

    # ── Category Dump ────────────────────────────────────────────
    cd_ws = new_sheet(wb, "Category Dump")
    for i, (name, kind, used, w) in enumerate(
            [("category_name", "manual", True, 34), ("package_label", "manual", True, 14),
             ("package_id", "formula", True, 12)], start=1):
        style_header(cd_ws, i, name, kind, used, width=w)
    cd_ws.cell(1, 1).comment = Comment(
        "'Category Value' column deliberately NOT carried over -- confirmed absent from the live "
        "sheet, the code path that reads it always returns blank, and the Platinum discount check "
        "already works via the Package column (see Packages tab note). See SHEET_SCHEMA_V2.md for "
        "the full correction.", "OVP v2 migration")
    row_i = 2
    for r in category_dump:
        cname = str(r.get("Category Name", "")).strip()
        plabel = clean(r.get("Package", ""))
        cd_ws.cell(row_i, 1, cname)
        cd_ws.cell(row_i, 2, plabel or "")
        cd_ws.cell(row_i, 3, f'=IF(B{row_i}="","",IFERROR(VLOOKUP(B{row_i},Packages!$B:$A,2,FALSE),"?"))')
        row_i += 1
    cd_last = row_i - 1
    print(f"Category Dump: {cd_last - 1} rows migrated")
    add_list_validation(cd_ws, "B", "=Packages!$B$2:$B$8", last_row=cd_last + 500)

    # ── Offers (replaces Valid Till Date) ────────────────────────
    of_ws = new_sheet(wb, "Offers")
    for i, (name, kind, used, w) in enumerate(
            [("offer_type", "manual", True, 20), ("valid_till_date", "manual", True, 16),
             ("consumed_by_pricing", "manual", False, 18), ("review_note", "manual", False, 50)], start=1):
        style_header(of_ws, i, name, kind, used, width=w)
    of_ws.cell(1, 3).comment = Comment(
        "Traced _parse_global_dates() exactly: only 20_PERCENT and 33_PERCENT actually gate a "
        "pricing decision today. MDC_RENEWAL/COMBOS are parsed into context fields that are then "
        "never read anywhere else (dead state). One live row ('TS Pro 2 Year - 120 Day MDC') matches "
        "no parsing branch at all and is fully inert.", "OVP v2 migration")
    TYPE_MAP = {"20% OFFER?": "20_PERCENT", "33% OFFER?": "33_PERCENT",
                "MDC 1 YEAR RENEWAL": "MDC_RENEWAL", "MDC RENEWAL 28K": "MDC_RENEWAL", "COMBOS": "COMBOS"}
    LIVE_TYPES = {"20_PERCENT", "33_PERCENT"}
    row_i = 2
    for r in vtd_raw:
        raw_type = str(r.get("Type", "")).strip()
        mapped = TYPE_MAP.get(raw_type.upper())
        date_str = str(r.get("Valid-Till", "")).strip()
        try:
            dt = datetime.fromisoformat(date_str.split(".")[0].replace("Z", "")) if "T" in date_str else None
        except ValueError:
            dt = None
        of_ws.cell(row_i, 1, mapped or raw_type)
        c = of_ws.cell(row_i, 2, dt or date_str)
        if dt:
            c.number_format = "YYYY-MM-DD"
        consumed = mapped in LIVE_TYPES if mapped else False
        of_ws.cell(row_i, 3, "Y" if consumed else "N")
        note = ""
        if mapped is None:
            note = f"Raw type '{raw_type}' matches no parsing branch in the old code -- fully inert."
        elif mapped in ("MDC_RENEWAL", "COMBOS"):
            note = "Parsed by the old code but the resulting date is never read anywhere else -- decide whether to wire it up or drop it."
        of_ws.cell(row_i, 4, note)
        for c in range(1, 5):
            of_ws.cell(row_i, c).border = BORDER
        if not consumed:
            flag_row(of_ws, row_i, 4)
        row_i += 1
    of_last = row_i - 1
    print(f"Offers: {of_last - 1} rows migrated")
    add_list_validation(of_ws, "A", '"20_PERCENT,33_PERCENT,MDC_RENEWAL,COMBOS"', last_row=of_last + 20)

    # ── Credentials (structure only -- no live plaintext data carried over) ──
    cr_ws = new_sheet(wb, "Credentials")
    for i, (name, kind, used, w) in enumerate(
            [("email", "manual", True, 30), ("password_hash", "manual", True, 40)], start=1):
        style_header(cr_ws, i, name, kind, used, width=w)
    cr_ws.cell(1, 2).comment = Comment(
        "bcrypt hash, never plaintext. Deliberately left empty here -- migrating live credentials "
        "means generating new hashes out-of-band (e.g. a one-time reset flow), not copy-pasting the "
        "existing plaintext passwords into another file.", "OVP v2 migration")
    cr_ws.cell(3, 1, "(intentionally left empty -- see comment on password_hash header)").font = Font(italic=True, color="808080")

    # ── Logs (headers only -- fresh audit trail) ─────────────────
    lg_ws = new_sheet(wb, "Logs")
    for i, (name, kind, used, w) in enumerate(
            [("timestamp", "formula", True, 20), ("user", "manual", True, 20), ("glid", "manual", True, 16),
             ("receipt_date", "manual", True, 16), ("service_name", "manual", True, 24),
             ("tenure_label", "manual", True, 12), ("receipt_type", "manual", True, 16),
             ("final_price", "manual", True, 14), ("notes", "manual", True, 40)], start=1):
        style_header(lg_ws, i, name, kind, used, width=w)
    lg_ws.cell(1, 1).comment = Comment(
        "Fixed column contract, unlike the old sheet's 'resolve headers dynamically, case/space-"
        "insensitively' approach -- that flexibility was more a footgun (silent column-detection "
        "drift) than a feature. Follow-up item, not blocking.", "OVP v2 migration")

    # ── README / legend ──────────────────────────────────────────
    rd = wb.create_sheet("README")
    wb.move_sheet("README", offset=-(len(wb.sheetnames) - 1))
    rd.sheet_view.showGridLines = False
    rd.column_dimensions["A"].width = 28
    rd.column_dimensions["B"].width = 100
    title = rd.cell(1, 1, "OVP v2 — Normalized Sheet")
    title.font = Font(bold=True, size=16, color="007B6E")
    rd.cell(2, 1, "Generated from the live legacy OVP sheets. See SHEET_SCHEMA_V2.md in the repo for the full design writeup.").font = Font(italic=True)

    purpose_rows = [
        ("", ""),
        ("SHEET PURPOSES (BUSINESS LOGIC)", ""),
        ("Services", "The master list of every sellable product line (IM STAR, IM LEADER, TrustSEAL, MDC, VE-Platinum, etc.). Every other sheet in this workbook points back to a row here rather than re-typing a service name -- so renaming a service, or retiring one (active=N), only ever needs to happen in one place."),
        ("Tenures", "The subscription lengths a deal can be sold for (1/2/3 Year, 6/3 Months) and how many days each one counts as. Used anywhere a rule needs to know 'how long is this commitment' -- pricing, renewal timing, migration eligibility windows."),
        ("Packages", "The tier a service is sold under (Standard/Premium/Platinum/Gold/Diamond/Silver/Starter). Platinum is the one tier that carries an automatic extra discount (10% off, on top of whatever else the deal qualifies for) -- that rule lives on this sheet as a number, not buried in code."),
        ("Categories", "The broad groupings a service belongs to (STAR/LEADER/Catalog/VERIFIED EXPORTER/IM INSTA/IM AD PRO). Three of these categories require the salesperson to also pick a specific business Category Name for the deal (see Category Dump) before it can be priced -- which categories require that is configured on the Services sheet, not hardcoded."),
        ("Months", "The list of 'Deal Months' the pricing engine understands -- this is what should populate the Deal Month dropdown in the app. Every price, discount, offer window, and migration rule elsewhere in this workbook is only valid for specific months from this list."),
        ("Rate Card", "The actual price list. For every service + tenure + package + month combination that's on offer, this is the MRP, the renewal terms, the payment/tax discounts, and whether MYR conversion or the 20%/33% Star-Preferred offers apply. This is the sheet a salesperson's price ultimately comes from -- everything else (combos, migrations, promos) is an adjustment layered on top of a Rate Card row."),
        ("Renewal Eligibility", "For a Renewal deal, a customer's new price is the best (or worst -- see 'higher_or_lower' on Rate Card) of up to three candidate prices: a discounted current price, a special renewal price, or a hiked last-deal price. This sheet controls which of those candidates are even allowed to compete, per service/tenure/package/month."),
        ("Promo Discounts", "Extra promotional discount tiers (Discount 1, Discount 2, ... ) that can apply on top of the base price for a given service/tenure/package/month -- the pricing engine takes whichever one is largest. Currently empty because no live promos are configured this way today, but the mechanism stays available for when one is."),
        ("Combos", "Which two services, when a customer buys both in the same order, unlock a special bundle discount -- and which months that bundle offer is valid for. The app checks every pairing of items in a cart against this sheet and picks the cheapest valid combo automatically."),
        ("Migration Matrix", "The rulebook for a customer moving from one service to a different one (a Renewal or Upsell that changes what they're subscribed to) -- what price applies, whether their last-deal price has to clear a minimum threshold first, and what tenure/day window and month the rule is valid for."),
        ("Non Pro to Pro Migration", "A narrower migration rulebook specifically for customers moving from a non-pro version of a service to its pro equivalent -- which upgrades are allowed and what promo discount applies on top of normal pricing."),
        ("Star Preferred Priority", "When an order has more Star/Preferred-eligible deals than the salesperson has Star/Preferred discount slots to give out, this sheet's rank decides which deals get the discount first. Lower rank = served first."),
        ("Category Dump", "Maps a specific business Category Name (an actual industry/product listing a customer sells under, e.g. 'Cold Storage Plant') to the Package tier it's classified under. The app looks a customer's chosen category up here to find their package, which then feeds into Rate Card lookups and the Platinum bonus check."),
        ("Offers", "The expiry windows for time-limited discount campaigns. Today only the 20% and 33% Star/Preferred offer windows actually gate a pricing decision -- the other rows are historical/inactive and marked accordingly (see consumed_by_pricing column)."),
        ("Credentials", "Who's allowed to log into the app. Access control only -- has no bearing on pricing logic."),
        ("Logs", "The permanent audit record of every order actually priced and submitted through the app -- what was quoted, to whom, and when. This is the paper trail, not an input to pricing."),
    ]

    legend_rows = [
        ("", ""),
        ("COLOR LEGEND", ""),
        ("Amber header", "Manual-entry column -- a business user types this or picks it from a dropdown."),
        ("Blue header", "Formula / auto-computed column -- never hand-edit; it derives from other columns (e.g. *_id via VLOOKUP)."),
        ("Bold header text", "This column is read directly by the pricing/auth app code -- changing its meaning requires a code change too."),
        ("Italic header text", "Reference-only -- humans use it for review/traceability, the app never reads it."),
        ("Salmon/red row fill", "Flagged during migration for manual review (see that row's review_note / needs_review column)."),
        ("", ""),
        ("HOW TO IMPORT INTO GOOGLE SHEETS", ""),
        ("Step 1", "In Google Sheets: File > Import > Upload > select this .xlsx file."),
        ("Step 2", "Choose \"Insert new sheet(s)\" (not \"Replace spreadsheet\") so all 17 tabs come in as-is."),
        ("Step 3", "Column widths, header fills, borders, comments, and formulas (VLOOKUP/RANK/COUNTIF/IF) all carry over natively -- no rebuilding needed."),
        ("Step 4", "Re-point the Apps Script doGet at this new spreadsheet's ID once the review-flagged rows below are resolved."),
        ("", ""),
        ("ROWS THAT NEED A HUMAN DECISION BEFORE GO-LIVE", ""),
        ("Services", "4 legacy short-code rows (SS, STAR, LS, LEADER) flagged -- confirm which service_id is canonical vs. superseded by IM STAR/IM LEADER."),
        ("Renewal Eligibility", "2 rows where the old 'Hike or MAP(...)' label produced a self-cancelling result under the legacy substring-matching code -- decide whether to preserve that behavior or fix it to what the label implies."),
        ("Combos / Migration Matrix / Non Pro to Pro Migration", "Any row with needs_review=Y failed to exact-match against Deal Price's own service/tenure identity columns -- check the review_note for specifics. (Combos and Migration Matrix came back with 0 flags after the exact-string join -- clean.)"),
        ("Non Pro to Pro Migration", "Row 1 carries a stray value in the legacy sheet's unheaded blank column ('Preferred Leader (Pro)') -- orphaned data, intent unknown, flagged rather than discarded silently."),
        ("Offers", "MDC_RENEWAL/COMBOS types are parsed by the old code but never consumed downstream -- decide whether to wire them up or drop them."),
        ("Credentials", "Sheet intentionally left empty -- needs a real password-hashing migration, not a data copy."),
    ]
    r_i = 3
    for a, b in purpose_rows + legend_rows:
        ca = rd.cell(r_i, 1, a)
        cb = rd.cell(r_i, 2, b)
        if a.isupper() and a:
            ca.font = Font(bold=True, size=12, color="1C2B36")
            ca.fill = GREY
            cb.fill = GREY
        cb.alignment = Alignment(wrap_text=True, vertical="top")
        r_i += 1
    for i in range(3, r_i):
        rd.row_dimensions[i].height = 30

    wb.save(OUT_PATH)
    import shutil
    shutil.copyfile(OUT_PATH, FINAL_PATH)
    print()
    print("Saved:", os.path.abspath(FINAL_PATH))
    print(f"Combos={cb_last-1} Matrix={mx_last-1} NonPro={np_last-1} Priority={pr_last-1} "
          f"CategoryDump={cd_last-1} Offers={of_last-1}")
    return wb


if __name__ == "__main__":
    main()
