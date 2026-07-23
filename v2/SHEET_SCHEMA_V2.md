# OVP v2 — Normalized Sheet Schema (Draft)

Target: Google Sheets stays the source of truth (per decision), reorganized into 14 tabs with
stable IDs and long/tidy format instead of the current wide, alias-riddled, partially-dead
`Deal Price` mega-sheet. Every table below is derived from actually profiling the live sheets
and tracing every column back to the code that reads it — not guessed.

Conventions used throughout:
- **Blank convention:** an empty cell means "not applicable." Never use `"-"`, `"None"`, or `"N/A"` —
  the old sheet uses `''` and `'-'` interchangeably for the same thing, which is why the code is
  full of `.lower() not in ("none","nan","-")` cleanup shims. One convention, enforced.
- **Booleans:** `Y`/`N` only (matches the app's existing convention), via a Sheets checkbox or
  dropdown data-validation rule — never free text.
- **IDs:** human-readable stable slugs (not opaque integers), since business users edit this
  directly. Renaming a *display* name must never change the *ID*.
- **No sentinel-in-string:** never glue an operator/qualifier into a value cell (e.g. old
  `Required LDP = "<=40000"`). Operator and value are always separate columns.

---

## 1. `Services` *(new)*

One row per product line. Currently this identity is implicit and reconstructed via string
concatenation everywhere (`Service Concat w Tenure`, `Current Service`, `Combo Service 1..10`).

| Column | Type | Notes |
|---|---|---|
| `service_id` (PK) | Text | e.g. `IM_STAR`, `MDC`, `TRUSTSEAL`, `IM_LEADER` |
| `service_name` | Text | Display name shown in the app |
| `service_category` | Dropdown → `Categories` tab | `STAR`, `LEADER`, `Catalog`, `VERIFIED EXPORTER`, `IM INSTA`, `IM AD PRO` (real live distribution) |
| `requires_category_name` | Y/N | Replaces hardcoded `CATS_NEEDING_CATNAME = {"STAR","LEADER","IM AD PRO"}` — currently only these 3 categories force a Category Name pick; the other 3 (`Catalog`, `VERIFIED EXPORTER`, `IM INSTA`) don't. Moving this to data means adding a 4th category-needing-catname service later doesn't require a code change. |
| `active` | Y/N | `N` retires a service (e.g. legacy `SS`/`LS` short-codes superseded by `IM STAR`/`IM LEADER`) without deleting history |

⚠ **Migration note:** the live sheet has duplicate `(Service, Tenure, Package)` rows for `SS`/`STAR`/`IM STAR` and `LS`/`LEADER`/`IM LEADER` — decide which `service_id` is canonical and mark the rest `active = N`, don't carry all as live.

---

## 2. `Tenures` *(new)*

Currently `Tenure` and `Tenure(Days)` are both hand-typed on every one of 184 Deal Price rows — a fact about the tenure unit repeated per row instead of defined once.

| Column | Type | Notes |
|---|---|---|
| `tenure_id` (PK) | Text | `1Y`, `2Y`, `3Y`, `6M`, `3M` |
| `tenure_label` | Text | `1 Year`, `2 Year`, `3 Year`, `6 Months`, `3 Months` (real live values) |
| `tenure_days` | Number | `365`, `730`, `1095`, `180`, `90` — defined once, can't drift per row |

---

## 3. `Packages` *(new)*

| Column | Type | Notes |
|---|---|---|
| `package_id` (PK) | Text | `STD`, `PREM`, `PLAT`, `GOLD`, `DIAMOND`, `SILVER`, `STARTER` |
| `package_label` | Text | `Standard`, `Premium`, `Platinum`, `Gold`, `Diamond`, `Silver`, `Starter` (all 7 real live values — 70 of 184 Deal Price rows have *no* package, which is valid: non-tiered services like `MDC`/`TrustSEAL`/`Maxi` leave this blank in `Rate Card`) |
| `extra_discount_pct` | Percent | `10%` for Platinum, `0%` for everything else. Replaces the current `get_cat_value()/get_package_from_dump().lower()=="platinum"` string check with a plain lookup. |

✅ **Correction to an earlier claim in this conversation:** I previously said the Platinum 10% discount was "silently dead" because `Category Dump` lacks a `Category Value` column. On closer trace, `is_platinum` is actually `get_package_from_dump(...) == "platinum" OR get_cat_value(...) == "platinum"` — it's an **OR**, and the first branch (reading the `Package` column, which *does* exist and *does* contain `"Platinum"`) still works. So the Platinum discount is live today; only the redundant `Category Value` branch is dead weight. Still worth dropping `Category Value` from the new schema (see `Category Dump` below) since nothing needs it, but it's not an active bug — I want to flag the correction rather than let the earlier overclaim stand uncorrected.

---

## 4. `Months`

| Column | Type | Notes |
|---|---|---|
| `month_id` (PK) | Text | e.g. `Jun'26` — the label itself is already a clean atomic token, no separate surrogate needed |
| `month_start_date` | Date | First of month — lets "closest prior month" fallback be a date comparison instead of parsing `%b'%y` strings at runtime |
| `sort_order` | Number | Explicit ordering, independent of string/date parsing |

⚠ **Migration note — fix the drift we found:** the live `Months` sheet has `Jun'26`/`Jul'26`/`Aug'26` (+ a typo row `Aug'39`, drop it). The *app's* Deal Month dropdown is currently hardcoded to `Jun'26`...`Dec'26` in `App._build_left_pane` and never reads this sheet at all (`load_months_data()`'s result is fetched and never used — confirmed by grep, zero other references). **In v2, the dropdown must be populated from this tab at runtime**, not hardcoded — that's the actual fix, not just a data cleanup.

---

## 5. `Categories` *(new — small lookup, referenced by `Services.service_category`)*

| Column | Type | Notes |
|---|---|---|
| `category_id` (PK) | Text | `STAR`, `LEADER`, `Catalog`, `VERIFIED EXPORTER`, `IM INSTA`, `IM AD PRO` |

Trivial table, but gives `Services.service_category` a real dropdown source instead of free text.

---

## 6. `Rate Card` *(replaces the wide `Deal Price` sheet — long format)*

One row per `(service, tenure, package, month)` combination that's actually on offer. Adding a
new month is a new **row**, never a new **column** — this is the single biggest structural fix.

| Column | Type | Notes |
|---|---|---|
| `service_id` (FK) | Text | part of composite key |
| `tenure_id` (FK) | Text | part of composite key |
| `package_id` (FK, nullable) | Text | part of composite key; blank for non-tiered services |
| `month_id` (FK) | Text | part of composite key |
| `price` | Number | MRP |
| `renewal_pct` | Percent | "Renewal (from last deal)" |
| `renewal_special_price` | Number, nullable | blank = not offered this month (implicitly excludes it from the showdown, same as today — see `Renewal Eligibility` below) |
| `discount_on_map` | Percent, nullable | today this column *only* exists for `Aug'26` in the live sheet — every earlier month silently resolves to nothing. Long format removes that gap: every month gets its own row, blank if genuinely not offered. |
| `full_payment_disc` | Percent | today NOT month-versioned at all in the live sheet (one flat value for all months) — long format makes it *possible* to vary by month without a schema change, while a migration script can just copy the same value into every month row to start |
| `part_payment_disc` | Percent | same as above |
| `myr_applicable` | Y/N | was `MYR Applicable?-Jun'26/Jul'26` (two months jammed into one header) — now one boolean per month row |
| `myr_discount` | Percent, nullable | was `MYR Discount-Jun'26/Jul'26` — same fix |
| `offer_20_eligible` | Y/N | was `20% Offer?` |
| `offer_33_eligible` | Y/N | was `33% Offer?` |
| `higher_or_lower` | Dropdown: `Higher` / `Lower` | **no blank allowed** — the live sheet has 83/184 rows blank, implicitly defaulting to "Lower" in code (`"higher" in str` is `False` for blank). Forcing an explicit choice removes a silent default. |
| `remarks_1` / `remarks_2` / `remarks_3` | Text | unchanged |

**Not carried over** (confirmed via grep — zero references in either Python file, dead weight):
`Sub Service`, `Sub Service 2`, `Updation Done`, `Combo Service 1`–`10`, `Second Category DIscount`, `Notes for Ishan`, `COvered`.

---

## 7. `Renewal Eligibility` *(new child table — replaces the `Renewal Path` free-text column)*

Traced the exact parsing logic in `get_effective_base_cost` (Backend Engine :870-898) rather than
guessing: `Renewal Path` text is substring-matched to derive two independent gates. Modeling those
gates directly as booleans is both simpler and closes the "Hike or MAP" bug described above (a
label containing both trigger words can't silently cancel itself out if it's two real columns).

| Column | Type | Notes |
|---|---|---|
| `service_id` / `tenure_id` / `package_id` / `month_id` (FK, composite) | — | same key as `Rate Card` |
| `hike_eligible` | Y/N | was: allowed unless Renewal Path contained "map"/"discount"/"base" |
| `discounted_mrp_eligible` | Y/N | was: allowed unless Renewal Path contained "hike"/"ldp" |

(`Renewal Special Price` needs no flag here — per the actual code, it's *always* a candidate whenever `Rate Card.renewal_special_price` is non-blank, regardless of Renewal Path. Keeping that behavior implicit, matching today.)

⚠ **Migration decision needed, not something I can resolve for you:** the 2 live rows with `Renewal Path = "Hike or MAP(Check Higher/Lower column)"` currently evaluate (due to the bug above) to `hike_eligible=N, discounted_mrp_eligible=N` — i.e. only Renewal Special Price competes. The label implies intent was `hike_eligible=Y, discounted_mrp_eligible=Y` (a real Higher/Lower showdown between them). You'll need to pick which behavior is correct for those 2 rows when populating this table — I can point you to exactly which services they are if useful.

---

## 8. `Promo Discounts` *(new child table — replaces `Discount 1`...`Discount 10`)*

| Column | Type | Notes |
|---|---|---|
| `service_id` / `tenure_id` / `package_id` / `month_id` (FK, composite) | — | |
| `discount_rank` | Number | was the `N` in `Discount N` |
| `discount_pct` | Percent | |

"Best of N" becomes `MAX(discount_pct) WHERE service_id=... AND month_id=...` instead of iterating 10 mostly-empty named columns. No hardcoded cap of 10 either.

---

## 9. `Combos`

Kept closest to its current shape — this was the **one sheet with clean join integrity** in the live data (0 orphaned references out of 483 rows), so the fix here is tightening, not rebuilding.

| Column | Type | Notes |
|---|---|---|
| `combo_id` (PK) | Text | e.g. `C001` |
| `service_id_1` / `tenure_id_1` / `package_id_1` (FK) | — | replaces the `Service Concat w Tenure 1` text join key |
| `service_id_2` / `tenure_id_2` / `package_id_2` (FK) | — | replaces `Service Concat w Tenure 2` |
| `discount_pct` | Percent | |
| `valid_from_month_id` / `valid_to_month_id` (FK → `Months`) | — | replaces the single string `"May'26/Jun'26/Jul'26"` — every one of the 483 live rows is already one contiguous 3-month block, so a from/to range is a strict simplification, not a feature loss |
| `active` | Y/N | |

---

## 10. `Migration Matrix`

The sheet with the worst live join integrity found (all 11 sampled `Current Service`/`New Service` values referenced discontinued products like `TrustSEAL`/`Maxi`/`MDC` with no match in the current `Deal Price`).

| Column | Type | Notes |
|---|---|---|
| `matrix_id` (PK) | Text | |
| `current_service_id` / `current_tenure_id` (FK) | — | replaces `Current Service` compound string |
| `new_service_id` / `new_tenure_id` (FK) | — | replaces `New Service` |
| `path` | Dropdown: `SPECIAL_PRICE` / `DISCOUNT_ON_BASE` | was free text (`"Special Price"`, `"Discount on Base Price"`, `"Base Price"`, `"LDP Special Price"` — 4 raw values collapse to really 2 behaviors in code: flat price, or % off base) |
| `pricing_value` | Number or Percent | meaning depends on `path`; was two columns (`Special Price`, `Discount%`) that used **both** `''` and `'-'` interchangeably for "n/a" — one blank convention now |
| `required_ldp_operator` | Dropdown: `<=` `>=` `==` `<` `>` (blank = no constraint) | was glued into `Required LDP` as `"<=40000"` |
| `required_ldp_value` | Number, nullable | same split |
| `required_days_min` / `required_days_max` | Number, nullable | was single `Tenure(Days)` column, comparison direction unclear from a single cell |
| `valid_from_month_id` / `valid_to_month_id` (FK) | — | was `"Jun'26+Jul'26"` (note: `+`-delimited here vs `/`-delimited in `Combos` — yet another inconsistency this removes) |
| `active` | Y/N | **retires** the orphaned `TrustSEAL`/`Maxi`/`MDC`/`TrustSEAL Pro` rows instead of leaving them silently unreachable |

⚠ Also fix in migration: two live rows differ only by a stray space (`'TrustSEAL-1-3 Year-'` vs `'TrustSEAL -1-3 Year-'`) — with real FKs this class of bug becomes structurally impossible (you pick from a dropdown, you can't fat-finger a space into a foreign key).

---

## 11. `Non Pro to Pro Migration`

| Column | Type | Notes |
|---|---|---|
| `current_service_id` / `current_tenure_id` (FK) | — | |
| `eligible_service_id` / `eligible_tenure_id` (FK) | — | |
| `discount_on_map` | Percent | |
| `valid_from_month_id` / `valid_to_month_id` (FK) | — | was `"Jun'26/Jul'26/Aug'26"` string, same fix as Combos |
| `active` | Y/N | |

---

## 12. `Star Preferred Priority`

| Column | Type | Notes |
|---|---|---|
| `service_id` (FK) | — | was free-text `Service` |
| `priority_rank` | Number | unchanged |

Smallest table (11 rows today), least in need of rework — just FK instead of text.

---

## 13. `Category Dump`

| Column | Type | Notes |
|---|---|---|
| `category_name` (PK) | Text | 5,329 live rows |
| `package_id` (FK → `Packages`) | — | was free-text `Package` |

**`Category Value` deliberately dropped.** It doesn't exist in the live sheet, the code path that reads it (`get_cat_value`) always returns `""`, and — per the correction above — nothing actually depends on it since the Platinum check also has a working `Package`-based branch. Carrying it forward would just resurrect dead weight.

---

## 14. `Offers` *(replaces `Valid Till Date`)*

I traced every branch of `_parse_global_dates` rather than assuming all 6 live rows matter equally — they don't.

| Column | Type | Notes |
|---|---|---|
| `offer_type` (PK) | Dropdown: `20_PERCENT`, `33_PERCENT`, `MDC_RENEWAL`, `COMBOS` | |
| `valid_till_date` | Date | |

⚠ **Live-data reality check, not a design choice:** of the 6 rows in the current `Valid Till Date` sheet, only `20% Offer?` and `33% Offer?` actually gate a real pricing decision (`is_20_active`/`is_33_active`, which feed the Star/Preferred/offer eligibility waterfall). `MDC 1 Year Renewal` and `MDC Renewal 28k` *are* parsed into `ctx.mdc_valid_till`, but that value is then **never read anywhere else** in either file — dead state, same pattern as `months_data`. `TS Pro 2 Year - 120 Day MDC` doesn't even match any parsing branch — it's fully inert. Decide whether `MDC_RENEWAL`/`COMBOS` types are meant to gate something that got disconnected and should be wired back up, or whether they're genuinely obsolete and safe to drop entirely — I can't tell intent from the sheet alone, only that they're currently inert.

---

## 15. `Credentials` *(structure unchanged, one non-negotiable content fix)*

| Column | Type | Notes |
|---|---|---|
| `email` | Text | |
| `password_hash` | Text | **bcrypt hash, never plaintext.** Same sheet, same business-editable property, but the live plaintext-password-over-a-public-URL problem goes away. Verification hashes the input and compares — `auth/` module does this, not a sheet formula. |

---

## 16. `Logs` *(unchanged for now)*

Left out of scope — this is the audit/output sheet, not input data. Only note carried over from earlier: consider giving it a fixed documented column contract instead of the current "resolve headers dynamically, case/space-insensitively" logic, since that flexibility is more a footgun (silent column-detection drift) than a feature. Worth a follow-up pass, not blocking.

---

## Summary of what changes vs. today

| Problem found (live-data-verified) | Fix in this schema |
|---|---|
| Platinum discount depends on a column (`Category Value`) that doesn't exist — turned out to be *redundant*, not broken, but still dead weight | Dropped; `Packages.extra_discount_pct` is the single source |
| 16 of 58 Deal Price columns never read by any code | Not carried over |
| 20 duplicate `(Service,Tenure,Package)` rows, first-match-wins silently | `Services.active` flag + real composite key on `Rate Card` |
| 3 incompatible month-list delimiters (`/`, `+`, wide columns) across 4 sheets | Every month-scoped table uses `month_id` FK / `valid_from`/`valid_to` range |
| `Months` sheet fetched, never used — dropdown hardcoded and already out of sync (`Sep'26`-`Dec'26` don't exist in the sheet) | v2 dropdown reads `Months` tab at runtime |
| `Required LDP` glues operator + number into one cell | Split into `required_ldp_operator` / `required_ldp_value` |
| `''` and `'-'` both mean "blank," inconsistently | One blank convention, enforced |
| `Renewal Path` free text, substring-parsed, causes a real 2-row bug | `Renewal Eligibility` as two explicit booleans |
| 11/11 sampled Migration Matrix rows reference discontinued services | `active` flag instead of silent orphaning |
| Personal/scratch columns in prod (`Notes for Ishan`), typos (`COvered`, `Second Category DIscount`) | Not carried over |
| Plaintext passwords fetchable via a public URL | `password_hash` (bcrypt) |

Want me to turn tables 6-10 (the ones with real transformation logic, not just FK swaps) into the actual Apps Script `doGet` response contracts next, or start on the migration script that reads the *current* live sheets and populates this new structure?
