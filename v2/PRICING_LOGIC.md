# OVP Pricing Engine — Step-by-Step Calculation Logic

Describes exactly how `ovp_engine/pricing/*.py` turns a cart of `DealInput` rows into a
priced order. Two layers:

- **Cart-level steps (A–H)** — run once per order, identical for every deal type.
- **Base-Cost paths (per `receipt_type`)** — the one step (D1) that actually branches by deal
  type: New Sale, Renewal, Convert to MYR, Upsell, Extension, Non Pro to Pro.

Read the cart-level steps first — they explain *when* each deal-type path even gets a chance
to run (combo pricing and Strict-Base-Month both bypass it entirely).

---

## Cart-level pipeline (A → H)

### A. Rate Card resolution
For every deal card: resolve `(service, tenure, deal_month, package_label-if-required)` → a
`RateCardEntry` (MRP + renewal/promo/payment-discount attributes). A card with no matching row
fails validation before any pricing math runs.

### B. IM Star / Preferred priority waterfall (`priority_waterfall.py`)
Runs **before** combo detection and base cost, using each deal's *tie-breaker* base cost
(`effective_base_cost` — always the Rate Card's own natural max discount, never a promo
override, since this is what decides who gets an override).

1. Filter to deals eligible for the 20% or 33% named offer **and** that offer is calendar-active
   for `deal_month`.
2. No eligible deals → no overrides, skip the rest.
3. Seed slot counters from the order's `active_star_count`/`active_pref_count` inputs
   (`"1+"` → 2). Every active Preferred also counts as an active Star:
   `star_count += pref_count`.
4. Sort eligible deals by `(priority rank ascending, tie-break: cheapest tie-breaker cost)`.
5. Walk the sorted list, burning one slot per deal:
   - Each deal increments `star_count` (and `pref_count` too if 20%-eligible).
   - Once `star_count >= 3`: this and every later deal gets **33%** if 33%-eligible & active,
     else **20%** if 20%-eligible & active, else **0%**.
   - Else, the deal that makes `pref_count` hit exactly **2** gets **20%** if eligible, else **0%**.
   - Otherwise: no override — the deal falls through to its own Rate Card / combo pricing.
6. Result: `{deal_index: override_%}`. Fed into step D as `promo_override`, where it outranks
   the Rate Card's own max discount — *unless* the deal-type Base-Cost path already set
   `allow_promo = False` (Renewal hike/special-price win, Convert to MYR, a matrix
   flat-rate/discount hit, or Ad-Pro), in which case **all** promo — override included — is
   zeroed.

### C. Combo detection & multi-track simulation (`combo_engine.py`)
Skipped entirely if the order has any cashback (`global_cb > 0`).

1. Collect the `(service, tenure)` pairs actually in the cart.
2. Match against active Combo rules for `deal_month`.
3. Enumerate every mutually-exclusive way to group matched pairs into non-overlapping combo
   sets ("tracks") — a service can appear in only one grouping per track.
4. Fully price **every** track (brute-force simulate-all): each deal in a track's combo grouping
   is priced with `apply_combo_math=True` + that track's discount%.
   - **A combo'd deal skips its entire deal-type Base-Cost path.** Base cost is forced to plain
     MRP (`"Combo Base"`), and the combo discount is the *only* discount applied — no matrix
     check, no renewal showdown, no MYR scaling, no NP2P lookup.
5. Within each track: Upsell excess trade-in credit (plus any global proforma adjustment)
   spills onto other positive-subtotal items in the *same* track, largest-subtotal item first.
6. Pick the cheapest track by `(cart_total ascending, then most unspilled excess credit)` — that
   track becomes the priced order.

### D. Per-deal MAP calculation (`map_calculator.compute_map`)
For each deal **not** priced by a winning combo grouping:

**D0 — Ad-Pro / Strict-Base gates (checked before the deal-type path, override everything):**
- **Ad-Pro** (service or category text contains `"im ad pro"`, case-insensitive substring):
  promo forced to 0%, combo math disabled, full stop.
- **Strict Base Price Enforcement** (`deal_month >= Sep'26`): base cost forced back to plain MRP
  (Convert to MYR is the one exception — it keeps its computed value) and **all** promo/combo
  discount is disabled for that deal, regardless of what the deal-type path below would have
  produced.

**D1 — Base Cost: the deal-type-specific path.** See the six sections below — this is the
actual "different logic per deal type" the base cost, and whether promo is even allowed
afterward, are decided here.

**D2 — Promo discount applied:**
```
if not allow_promo: max_promo_disc = 0
promo_price = base_cost × (1 − max_promo_disc)
```
`max_promo_disc` is, in priority order: the Priority-Waterfall override (step B) → else a
per-deal `promo_override` if one was passed in → else the Rate Card's own
`discount_on_map + max_promo_discount` (its "sheet max"). **Non Pro to Pro** additionally gets a
chance here to replace `max_promo_disc` with a bigger NP2P discount (see its section).

**D3 — Platinum flat extra discount:** if Category Name maps to package `"Platinum"` (and not
Strict-Base month): `promo_price -= base_cost × platinum_extra_pct`. Applies regardless of
`allow_promo`.

**D4 — Trade-in credit (Upsell only):** see the Upsell section — subtracted from `promo_price`
to get `payable_amount`; any excess becomes credit that spills to other cart items (step C.5) or
the order-level cashback pool.

### E. Payment discount (order-level, after the cheapest track is picked)
```
subtotal ×= (1 − pay_disc)
```
`pay_disc` = the Rate Card's `full_payment_disc` or `part_payment_disc`, chosen by the order's
global payment type. If any order-level cashback is applied, `pay_disc` is forced down to a flat
**2%** (only for items that had a nonzero payment discount to begin with).

### F. GST + TDS
```
final_map = subtotal × 1.18            # +18% GST
final_map -= subtotal × 0.02           # optional −2% TDS
```

### G. Post-tax cashback spillover
Order-level cashback is deducted from post-tax `final_map` across all items, largest-`final_map`
first. If cashback exceeds total post-tax MAP, it's capped at 0 with a warning remark.

### H. Final assembly
Order totals summed; if `total_mrp >= ₹1,00,000`, a "10% Cashback eligible" remark is
auto-attached to the first row.

---

## Base-Cost paths by deal type (Step D1)

All six paths start from the same inputs: `mrp = entry.price` (Rate Card price for the
resolved service/tenure/month/package) and `ldp = parse_num(deal.ldp)`.

### 1. New Sale
No matrix check, no showdown — the simplest path.
```
base_cost   = mrp
allow_promo = True
note        = "Base {mrp}"
```
Falls straight through to D2 (standard promo discount) and D3 (Platinum).

### 2. Renewal
**Step 2a — Migration Matrix check** (current service/tenure = *same* service/tenure, since a
Renewal doesn't change service; `ldp` = the entered Last Deal Price):
- Rule found, path `SPECIAL_PRICE`: `base_cost = matrix flat price`, `allow_promo = False`.
- Rule found, path `DISCOUNT_ON_BASE`: `base_cost = mrp × (1 − matrix_discount%)`, `allow_promo = False`.
- No rule → fall to 2b.

**Step 2b — Renewal Showdown** (only runs if the matrix didn't trigger):
Candidate prices, only the ones that qualify:
| Candidate | Included when |
|---|---|
| Discounted MRP = `mrp × (1 − renewal_discount_rate)` | `RenewalEligibility.discounted_mrp_eligible` |
| Special Price = `entry.renewal_special_price` | value present on the Rate Card row |
| Hiked LDP = `ldp × (1 + entry.renewal_pct)` | `RenewalEligibility.hike_eligible` **and** `ldp > 0` **and** `renewal_pct` present |

If no candidate qualifies, fall back to `[mrp]`.
```
winner = MAX(candidates) if Rate Card's "higher_or_lower" == "Higher" else MIN(candidates)
```
- Discounted-MRP wins → `base_cost = mrp`, `allow_promo = True` (the discount gets re-applied
  generically in D2, not baked in here).
- Special Price wins → `base_cost = special price`, `allow_promo = False`.
- Hiked LDP wins → `base_cost = hiked LDP`, `allow_promo = False`.

No trade-in credit step for Renewal.

### 3. Convert to MYR (multi-year renewal)
Structurally a simplified Renewal Showdown (**no** discounted-MRP candidate, **no** matrix
check at all) followed by pro-rata tenure scaling.

**Step 3a — Showdown:**
| Candidate | Included when |
|---|---|
| MRP | always |
| Special Price = `entry.renewal_special_price` | value present |
| Hiked LDP = `ldp × (1 + entry.renewal_pct)` | `ldp > 0` and `renewal_pct` present |

```
base_ren_cost = MAX(candidates) if "higher_or_lower"=="Higher" else MIN(candidates)
allow_promo   = False   # always, for the MYR base
```

**Step 3b — Pro-rata scale for the new tenure length:**
```
old_yrs = years parsed from deal.last_deal_tenure (old tenure)
new_yrs = years parsed from deal.tenure (new MYR tenure)
base_cost = (base_ren_cost / old_yrs) × new_yrs
```

**Step 3c — MYR promo (`compute_map` only, applied on top, even though `allow_promo=False`):**
```
if entry.myr_discount > 0:
    base_cost ×= (1 − entry.myr_discount)
```
This is a dedicated MYR-only adjustment, not the generic promo block — it survives even though
generic promo (D2) will be zeroed for this deal. Convert to MYR is also the one deal type
**exempt** from the Strict-Base-Month base-cost override (D0) — it keeps its computed value even
from Sep'26 onward.

No trade-in credit step for Convert to MYR.

### 4. Upsell
**Step 4a — Migration Matrix check**, only when `global_proforma == "No"` and the deal has at
least one running service: uses the **first** entry in `deal.upsell_services` as "current"
(service/tenure/LDP), the new service/tenure as "new". `days_consumed` = end − start date of
that first running service (no grace-day deduction here — that's separate from the credit calc
below). Same `SPECIAL_PRICE` / `DISCOUNT_ON_BASE` outcomes as Renewal's 2a. No rule (or
`global_proforma == "Yes"`) → `base_cost = mrp`, `allow_promo = True`.

**Step 4b — Global Proforma branch:**
- `global_proforma == "Yes"`: skip trade-in credit entirely, `credit_amount = 0`, note
  `"[Global Proforma Adj Applied]"`. The order's `global_proforma_adj` amount instead flows into
  the order-level excess-credit spillover pool (step C.5), not into this deal's own credit.
- `global_proforma == "No"`: run the full trade-in credit calc (4c) against every running
  service in `deal.upsell_services` (up to 3 — `adj_svc_2`/`adj_svc_3`).

**Step 4c — Trade-in credit** (`upsell_credit.compute_upsell_credit`, per running service `u`):
```
run_tenure_days   = Tenures table lookup for u.tenure_label (fallback 365)
days_consumed     = max(0, (u.end_date − u.start_date).days − 8)   # 8-day grace period
                    # if dates are missing/unparseable: days_consumed = 0 (→ full LDP credited)
```
First matching rule wins, in this order:
1. **Matrix flat trade-in** (4a hit path `SPECIAL_PRICE`): credit = 0 — the matrix's flat price
   already prices in the trade-in. Note only: `"[SVC → Flat Matrix Swap Applied]"`.
2. **Same-service Pro upgrade** (old service has no "pro" in its name; new service = old + "pro"):
   credit = 0, note-only `"[SVC → Pro: +N Days Retained 1:1]"` (day continuity, not a ₹ credit).
3. **Star/Leader 1yr → Star/Leader 3yr, within 120 days of consumption, `ldp > 0`**:
   `credit += 100% of u.ldp` — full trade-in value.
4. **General pro-rata case** (`ldp > 0`):
   ```
   old_daily_rate   = u.ldp / run_tenure_days
   amount_consumed  = days_consumed × old_daily_rate
   c_amt            = max(0, u.ldp − amount_consumed)
   ```
   - If `u.adj_type == "Tenure Adj"`: convert `c_amt` into **extra days** added to the new
     service instead of a ₹ credit (`extra_days = c_amt / new_daily_rate`, where
     `new_daily_rate = new base_cost / new tenure days`) — note only, no monetary credit.
   - Else: `credit_amount += c_amt` (real ₹ credit).

Credits across all running services sum into one `credit_amount`, then (D4):
```
if credit_amount > promo_price:
    excess_credit = credit_amount − promo_price
    payable_amount = 0
else:
    payable_amount = promo_price − credit_amount
```

### 5. Extension
**Step 5a — Migration Matrix check**, current = `deal.ext_run_service_name` /
`deal.ext_run_tenure_label`, LDP = `deal.ext_ldp`. Same `SPECIAL_PRICE` / `DISCOUNT_ON_BASE`
outcomes as above. No rule → `base_cost = mrp`, note `"New Svc Base ... [Extension]"`.

No Renewal showdown, no MYR scaling, **no trade-in credit step** — Extension has no
`upsell_services`, so `compute_upsell_credit` never runs for it (that function only fires for
`receipt_type == "Upsell"`). Falls straight to D2/D3.

### 6. Non Pro to Pro (Migration)
**No Migration Matrix check at all** — Non Pro to Pro isn't in the matrix-eligible set
(`Upsell`/`Extension`/`Renewal` only).
```
base_cost = mrp
note = "New Svc Base ... [Non Pro to Pro]"
```
No showdown, no MYR scaling, no trade-in credit.

**Special promo step, inside D2** (only when not a Strict-Base month):
```
rule = NonPro Migration table lookup: (ext_run_service_name → deal.service), active for deal_month
np2p_disc = rule.discount_on_map if found else 0
if np2p_disc > current max_promo_disc:
    max_promo_disc = np2p_disc          # replaces, never stacks on top
    note = "NP2P Base ... - Promo {np2p_disc}%  [Remaining Days Retained 1:1]"
```
So NP2P only changes anything if its discount beats whatever the deal would otherwise have
gotten (Star/Preferred override or the Rate Card's own sheet max) — it's a floor swap-in, not an
additive bonus.

---

## Quick-reference: what differs per deal type

| Deal type | Matrix check? | Showdown? | MYR scaling? | Trade-in credit? | Special promo step? |
|---|---|---|---|---|---|
| New Sale | No | No | No | No | No |
| Renewal | Yes (self→self) | Yes (discount/special/hike) | No | No | No |
| Convert to MYR | No | Yes (simplified, no discount-MRP option) | Yes | No | Yes — MYR-only promo on top |
| Upsell | Yes (1st running svc) | No | No | **Yes** (per running svc) | No |
| Extension | Yes (`ext_run_*`) | No | No | No | No |
| Non Pro to Pro | No | No | No | No | Yes — NP2P discount floor-swap |

Cross-cutting overrides that apply to *every* row above, always checked first: **Ad-Pro** (promo
= 0%, no combo) and **Strict Base Price Enforcement** from Sep'26 onward (base = MRP for
everything except Convert to MYR, all promo/combo disabled) — and **combo pricing**, which when
it wins for a deal bypasses this entire table (forces `base_cost = MRP`, applies only the combo
%).
