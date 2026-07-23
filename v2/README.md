# OVP Calculator v2

This folder is the normalized-schema rewrite of the OVP pricing engine. It exists alongside the
original app (`OVP Calculator.py`, `OVP Backend Engine.py`, `OVP GUI.py` at the project root) —
those files are untouched originals/fallbacks, not superseded by this folder.

## Why this exists

The original `Deal Price` Google Sheet is wide, alias-riddled, and encodes business rules as free
text: month-suffixed columns (`"Price - Jun'26"`) that need runtime "closest prior month"
resolution, `Renewal Path` values like `"Hike or MAP(Check Higher/Lower column)"` parsed by
substring match, `Required LDP` glued into one cell as `"<=40000"`, and `Discount 1`..`Discount 10`
columns scanned for the best one. `SHEET_SCHEMA_V2.md` documents a normalized replacement — 17
tabs, one row per `(service, tenure, package, month)` instead of one column per month, explicit
boolean/operator columns instead of parsed strings. `OVP_v2_Sheet.xlsx` is that schema actually
built out from the live legacy data.

This folder is the engine (and, in progress, the GUI) rewritten to read that schema natively,
instead of bolting an adapter onto the old code shape.

## `ovp_engine/` — module structure

A from-scratch package, not a refactor of `OVP Backend Engine.py`. Two real architectural defects
found in the old engine were designed out here, not just relocated:

- **No global mutable state.** The old engine's `ColumnMap` (and 7 sibling `*Map` classes) mutate
  their own class attributes on every load — a real concurrency hazard if two pricing requests for
  different deal months ever ran concurrently in one process. Here, `context.load_pricing_context(deal_month, source)`
  builds a fresh, immutable `PricingContext` per call; nothing is written to shared state anywhere.
- **One base-cost implementation.** The old engine had two independently-maintained copies of the
  Matrix-check → Renewal-showdown → MYR-scaling algorithm (`get_effective_base_cost` and
  `compute_map`'s own first step) that had already drifted apart. Here, `pricing/base_cost.py:compute_base_cost`
  is the only implementation; both the real pricing path and the priority-waterfall tie-breaker
  call it.

Layout:

```
ovp_engine/
  context.py              PricingContext + load_pricing_context — the request-scoped session bootstrap
  entrypoints.py           login(), price_and_log_order() — the two standalone-Windmill-script candidates
  core/
    parsing.py              parse_num, parse_bool_flag, clean_str
    errors.py                DataLoadError, ValidationError
    months.py                 MonthIndex — month_id-based lookup/range logic (also populates the
                               Deal Month dropdown from the Months tab at runtime, per the fix
                               SHEET_SCHEMA_V2.md calls out — no more hardcoded month list)
  data/
    tables.py                 tab-name constants
    source.py                  DataSource protocol
    xlsx_source.py               XlsxDataSource — reads OVP_v2_Sheet.xlsx directly (openpyxl)
    apps_script_source.py         AppsScriptDataSource — same wire contract as the project's Apps Script doGet
  catalog/
    models.py                     Service, Tenure, Package, RateCardEntry, RenewalEligibility, PromoDiscount, CategoryDumpEntry
    repository.py                  CatalogRepository — one class, collapses 10 old loaders plus
                                    get_sheet_row/get_max_sheet_discount/get_package_from_dump/get_remarks
  eligibility/
    combos.py, migration_matrix.py, nonpro.py, priority.py, offers.py
                                     — each a small repository + pure lookup/gate functions
  pricing/
    deal.py                          DealInput, UpsellRunningService (frozen dataclasses)
    policy.py                         Sep'26 strict-base-price cutover rule
    base_cost.py                       the one base-cost implementation (see above)
    upsell_credit.py                    Upsell trade-in credit math
    map_calculator.py                    get_price, compute_map — per-deal pricing orchestration
    combo_engine.py                       TrackItem, price_track, pick_cheapest_track — named,
                                           independently-testable (were nested closures in the old engine)
    priority_waterfall.py                  IM Star/Preferred slot-burning waterfall — also now named/testable
    tax.py                                   payment discount / GST+TDS / cashback spillover
    validation.py, order.py                  validate_order, price_order (orchestration only)
  auth/service.py                             verify_login — bcrypt-based, against the v2 Credentials schema
  order_logging/{payload,client}.py            build_log_payload, log_order (base_url is an explicit
                                                parameter now, not a hardcoded constant)
```

## Verification

Two tiers, both passing as of the last full run:

```
python -m pytest tests/unit tests/golden_master
# 38 passed
```

- **`tests/unit/`** (37 tests) — synthetic old-shape-vs-new-shape fixtures for the algorithmically
  dense pieces (`base_cost`, `migration_matrix`, `combo_engine`, `priority_waterfall`, `tax`,
  `deal`, `months`), covering every receipt type, matrix-triggered/not, Platinum/non-Platinum,
  combo/no-combo, MYR-promo present/absent — including the "Hike or MAP" Renewal Eligibility case.
- **`tests/golden_master/`** (1 test, 11 real cases) — runs the same hand-picked real deals (New
  Sale, Renewal showdown, a Migration-Matrix-triggered Renewal on both sides of an LDP gate,
  Extension, Non-Pro-to-Pro, Upsell trade-in, a combo cart, Platinum stacking, part-payment+TDS,
  cashback spillover) through the **unmodified** `OVP Backend Engine.py` against the live legacy
  sheet, and through `ovp_engine` against `OVP_v2_Sheet.xlsx`, then diffs the computed price/MAP
  numerically. Zero mismatches.

Convert-to-MYR is covered only by the Tier-1 synthetic test, not a Tier-2 real-data case — no live
`Rate Card` row currently has `myr_applicable = Y` for the test month, so there's nothing real to
compare against yet.

## `OVP GUI.py` (this folder)

A copy of the root `OVP GUI.py`, rewired to call `ovp_engine` instead of `OVP Backend Engine.py`.
This file is under active edit (including by a separate concurrent session) — the description
below reflects what's actually in the file as of this writing, not a claim of finished/verified
state:

- Imports `ovp_engine` as a normal package (`v2\ovp_engine\`) instead of the
  `importlib.util.spec_from_file_location` shim the root `OVP GUI.py` needs only because
  `OVP Backend Engine.py`'s filename has a space in it.
- Every `engine.*` call site is rewired to the corresponding `ovp_engine` function
  (`compute_map`, `price_order`, `validate_order`, `build_log_payload`/`log_order`, etc.), and the
  old `ColumnMap`-based dropdown-scanning call sites (category/service/tenure pills, the Cat/Dist
  dropdown, the Category Name autocomplete) are rewired to `CatalogRepository` query methods
  (`list_categories`, `list_services_for_category`, `list_tenures_for_service`,
  `list_category_dump_names`) added to `ovp_engine/catalog/repository.py` specifically for this.
- `DealInput`'s Extension/Upsell "running service" fields changed from one hand-typed
  `"Service Concat w Tenure"` string (a column that doesn't exist in v2) to explicit
  `service_name`/`tenure_label` pairs. The GUI's autocomplete field for these still shows one
  combined pick (now sourced from `CatalogRepository.list_service_tenure_labels()`, generated at
  runtime rather than read from a baked column) and splits it back into two fields when building
  the `DealInput`.
- **Known, deliberate gap**: v2's `Rate Card` has no `cat_dist` column at all (traced back to the
  old engine: `deal.cat_dist` was never read by any pricing decision, only echoed to the log
  payload) — the Cat/Dist dropdown always shows its empty/disabled state now, by design, not by
  omission.
- The Deal Month dropdown is populated from the `Months` tab at runtime instead of a hardcoded
  `Jun'26..Dec'26` list — the fix `SHEET_SCHEMA_V2.md` calls out explicitly (the old dropdown had
  drifted out of sync with what the sheet actually contains).
- As of this writing, the file's data-source wiring points at a live Apps Script deployment for
  the v2 sheet (`AppsScriptDataSource`) rather than the local `OVP_v2_Sheet.xlsx` — that change was
  made in a separate concurrent editing session, not verified as part of this README's writing.
- The v2 `Credentials` tab is currently an empty placeholder (no real bcrypt-hashed rows migrated
  yet), so login will not succeed against it until real credentials are populated — this is
  expected, not a bug.

## Running it

```
cd v2
python -m pytest tests/unit tests/golden_master   # verify the engine
python "OVP GUI.py"                                # launch the GUI (see note above re: data source)
```

## Known gaps / deviations from the original design doc

- **Migration Matrix has no `required_days_min`/`required_days_max` columns** in the actual built
  workbook (present in `SHEET_SCHEMA_V2.md`'s draft, didn't make it into the `.xlsx`). The old
  engine's Upsell "days-consumed-window" gate has no v2 data source today —
  `eligibility/migration_matrix.py`'s day-window check is a clearly-marked no-op slot, not a
  removed feature. Adding the columns back is a data change plus one function body, not a redesign.
- **`Offers.consumed_by_pricing`** keeps `MDC_RENEWAL`/`COMBOS` non-gating, matching the settled
  decision that this gating was intended but never finished — flip the flag and add real gate logic
  when that work is picked up.
- **Combos/Migration Matrix/Non-Pro-to-Pro Migration key by name/label**, not by the FK IDs the
  original design doc sketched — the actual built workbook uses `service_name`/`tenure_label`
  columns directly (no concatenated-string join key to synthesize), which turned out simpler than
  planned.
- Real bcrypt population of the `Credentials` sheet is separate, future work.
