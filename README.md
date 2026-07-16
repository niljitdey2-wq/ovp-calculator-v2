# OVP Calculator

A desktop pricing/quoting tool (Python + CustomTkinter) used to compute the final payable price ("MAP") for one or more IndiaMART service deals in a single order. It reads live pricing, discount, and eligibility data from a Google Sheet (via an Apps Script web app), applies IndiaMART's deal-pricing business rules, and produces an on-screen order summary plus a logged record of the order.

## What it does

A user logs in, adds one or more **Deal** cards to a cart, and for each deal selects a service, tenure, and **Receipt Type** (the kind of transaction). The app then computes the correct payable price per deal — applying promos, combo discounts, migration-matrix rules, and payment/tax adjustments — and shows a consolidated order summary that can be copied out and is also logged back to the Google Sheet as an audit record.

## Business logic

### Data source
All pricing/eligibility data is fetched at runtime from a Google Apps Script backend (`APPS_SCRIPT_URL`) backing a Google Sheet with these tabs: `Deal Price`, `Category Dump`, `Combos`, `Valid Till Date`, `Renewal/Upsell Service Migration Matrix`, `Non Pro to Pro Migration`, `IM Star and Preferred Priority`, `Months`, `Credentials`. Column names are resolved case/space-insensitively, and several columns (Price, Renewal %, MYR Discount, etc.) are **month-versioned** — e.g. `Price - Jun'26` — with automatic fallback to the most recent prior month if the current month's column doesn't exist.

### Receipt Types and pricing
Each deal ("Product Card") is priced according to its Receipt Type:

- **New Sale** – base price = sheet MRP, with the largest applicable promo discount (`Discount on MAP` or best of `Discount 1–10`). Promos are disabled for the "IM AD PRO" category.
- **Renewal** – a "showdown" between up to three candidate prices: discounted MRP, the `Renewal Special Price`, and the hiked last-deal price (`LDP × (1 + Renewal %)`). Which candidates are eligible is controlled by the `Renewal Path` column; whether the highest or lowest eligible candidate wins is controlled by `Higher or Lower`.
- **Upsell / Extension w Upsell** – first checked against the **Migration Matrix** (see below); if no rule matches, priced like a New Sale (Upsell) or falls back to the Renewal showdown (Extension).
- **Non Pro to Pro** – priced like New Sale, but the **Non Pro to Pro Migration** sheet can override the promo with a larger migration-specific discount, and remaining subscription days can be retained 1:1 instead of a cash credit.
- **Convert to MYR** – base price is the Renewal showdown price, pro-rated by tenure (`old years → new years`, from `Last Deal Tenure` and the newly selected tenure), then optionally further reduced by a month-specific `MYR Discount` column. Conversion is only allowed if the sheet marks `MYR Applicable = Y` for the active month.
- From **Sep'26 onward**, a "strict base price" policy forces all deals (except MYR) back to raw MRP with promos and combo pricing disabled — a hardcoded pricing-policy cutover.
- **Platinum** package/category deals get an additional flat 10% off (only outside the strict-base period).

### Combo deals
When multiple deals in the same cart match a row in the `Combos` sheet (service pair + active month), the app tries every valid non-overlapping pairing of cart items, recomputes each pairing's total cart price using the combo discount instead of normal promos, and automatically selects the cheapest valid combination. Combo pricing is skipped whenever a cashback amount is entered.

### Migration Matrix
The `Renewal/Upsell Service Migration Matrix` sheet defines allowed "current service → new service" paths for Renewal/Upsell/Extension, each with its own price path (flat Special Price or % discount on base), a required minimum LDP (with a comparison operator), a required tenure/day window, and an optional active-month restriction.

### Discount eligibility rules
- **20% / 33% Offers** require the row's `Offer` flag = Y **and** the deal to be within the flag's `Valid Till Date`.
- **IM Star / Preferred priority waterfall**: eligible cards are ranked using the `IM Star and Preferred Priority` sheet (lower rank = evaluated first); available Star/Preferred "slots" (from user-entered counts) are consumed in rank order to decide which cards get the 33%/20% Star discount or 20% Preferred discount.

### Payments, tax, and cashback
After base pricing: a Full/Part Payment discount is applied (forced to 2% if a global cashback is entered), then 18% GST is added and 2% TDS optionally deducted, then any entered cashback amount is spread across the order's line items (largest item first), capped and flagged if it exceeds the order total. Orders totaling ≥ ₹100,000 automatically get an "Eligible for 10% Cashback" remark.

### Output
The app renders a per-deal + total order summary table on screen, a calculation-notes panel (with a "Copy All Notes" clipboard export for sharing), and a remarks panel pulled from the sheet's `Remarks-1/2/3` columns. Every finalized order is also POSTed back to the Apps Script backend as a logged order record (GLID, user, deal details, pricing, notes) for audit purposes.

### Authorization
Access is gated by a login screen checked against the `Credentials` sheet (email + password). There is no in-app discount-approval workflow; all discount/eligibility limits are enforced automatically by the sheet-driven rules above (MYR eligibility flags, offer valid-till dates, the Sep'26 pricing cutover, etc.).

### Workflow

```mermaid
flowchart TD
    A["Login"] --> B{"Matches Credentials sheet?"}
    B -- No --> A
    B -- Yes --> C["Select Deal Month"]
    C --> D["Add Deal Card:<br/>Category → Service → Tenure → Receipt Type"]
    D --> E{"Receipt Type"}

    E -- "New Sale" --> F1["MRP + best promo<br/>(promos disabled for IM AD PRO)"]
    E -- "Renewal" --> F2["Showdown: discounted MRP vs<br/>Renewal Special Price vs LDP x (1+Renewal%)<br/>eligible set = Renewal Path, winner = Higher/Lower"]
    E -- "Upsell / Extension w Upsell" --> G{"Migration Matrix<br/>path matches?"}
    G -- Yes --> G1["Price per matrix path: flat Special Price<br/>or % off base, subject to min LDP,<br/>tenure/day window, active-month restriction"]
    G -- No --> G2["Upsell → New Sale rules<br/>Extension → Renewal showdown"]
    E -- "Non Pro to Pro" --> F3["New Sale rules + Migration-specific<br/>promo override; remaining days retained 1:1"]
    E -- "Convert to MYR" --> F4{"MYR Applicable = Y<br/>this month?"}
    F4 -- No --> F4X["Conversion blocked"]
    F4 -- Yes --> F4Y["Renewal showdown price, pro-rated<br/>old→new tenure, minus month's MYR Discount"]

    F1 --> H
    F2 --> H
    G1 --> H
    G2 --> H
    F3 --> H
    F4Y --> H

    H{"Sep'26 strict-base<br/>period, and not MYR?"}
    H -- Yes --> H1["Force raw MRP; disable promos & combos"]
    H -- No --> H2["Keep computed price"]
    H1 --> I
    H2 --> I

    I{"Platinum package/category<br/>AND outside strict-base period?"}
    I -- Yes --> I1["Extra flat 10% off"]
    I -- No --> J
    I1 --> J

    J["Deal card priced"] --> K{"2+ cart deals match a<br/>Combos row, no cashback entered?"}
    K -- Yes --> K1["Try every valid non-overlapping pairing;<br/>recompute totals with combo discount;<br/>keep cheapest valid combination"]
    K -- No --> L
    K1 --> L

    L{"20%/33% Offer flag = Y<br/>and within Valid Till Date?"}
    L -- Yes --> L1["Offer applicable"]
    L -- No --> L2["Offer not applicable"]
    L1 --> M
    L2 --> M

    M["IM Star / Preferred priority waterfall:<br/>rank eligible cards, consume Star/Preferred<br/>slot counts in rank order"] --> N

    N["Full/Part Payment discount<br/>(forced to 2% if global cashback entered)"] --> O["+18% GST"]
    O --> P{"TDS deducted?"}
    P -- Yes --> P1["-2% TDS"]
    P -- No --> P2["No deduction"]
    P1 --> Q
    P2 --> Q

    Q{"Cashback entered?"}
    Q -- Yes --> Q1["Spread across line items, largest first;<br/>cap & flag if it exceeds order total"]
    Q -- No --> Q2["No cashback applied"]
    Q1 --> R
    Q2 --> R

    R{"Order total ≥ ₹100,000?"}
    R -- Yes --> R1["Add 'Eligible for 10% Cashback' remark"]
    R -- No --> S
    R1 --> S

    S["Render order summary,<br/>calc notes, and remarks panel"] --> T["POST order to Apps Script:<br/>doPost appends one row per deal to Logs sheet"]
```

## Setup

**Requirements:** Python 3.9+ on Windows (uses `tkinter`).

```bash
pip install customtkinter requests tkcalendar
```

`tkinter` ships with standard Python on Windows; if missing, reinstall Python with the "tcl/tk" option enabled.

## Usage

```bash
python "OVP Calculator.py"
```

1. Log in with credentials stored in the `Credentials` sheet.
2. Select the Deal Month (drives which month-versioned price/discount columns are used).
3. Add one or more Deal cards: choose Service Category → Product/Service → Tenure → Receipt Type, and fill in the fields that appear for that receipt type (e.g. Last Deal price for Renewal, running services for Upsell).
4. Optionally set global order options: Payment type, TDS, Cashback, Global Proforma Adjustment, active IM Star/Preferred counts.
5. Click Calculate to view the priced order summary, calculation notes, and remarks. The order is logged automatically to the backend sheet.

## Configuration

The Google Apps Script backend URL is hardcoded at the top of the file as `APPS_SCRIPT_URL`. Update this constant if the backend deployment changes.

## Backend (Google Apps Script)

The Google Sheet is exposed to the Python app as a web app via an Apps Script bound to the spreadsheet, with two entry points:

- **`doGet`** – reads the sheet named by the `sheet` query parameter (defaults to `Deal Price`), converts each row into a `{header: value}` object keyed by row 1's headers, and returns the array as JSON. This is how the app pulls `Deal Price`, `Category Dump`, `Combos`, and the other pricing tabs at runtime.
- **`doPost`** – handles `{"action": "log_order", ...}` payloads from the app: for each deal in the order, it maps the payload fields (user, GLID, receipt date, per-deal pricing, notes, etc.) onto the `Logs` sheet's current column headers — resolved dynamically and case/space-insensitively, so reordering columns in the sheet doesn't break logging — and appends one row per deal. Returns a JSON success/error status.
