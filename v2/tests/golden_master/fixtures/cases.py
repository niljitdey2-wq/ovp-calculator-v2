"""Hand-picked real service/tenure combos present in both the live Google Sheet (old engine) and
OVP_v2_Sheet.xlsx (new engine), confirmed to exist in both by direct inspection. Each case is
deal_month="Jun'26" (present in both sources).

Each case has an `old_deals` list (dicts matching OVP Backend Engine.py's DealInput.from_dict
shape -- ext_run_svc/upsell svc are single concatenated "Service-...-Tenure-" strings, matching
the live wide sheet's own format) and a `new_deals` list (dicts matching ovp_engine's DealInput
shape -- split service_name/tenure_label fields, matching the v2 normalized schema).

Categories are real, confirmed values (MDC/TrustSEAL -> "Catalog", IM STAR Pro -> "STAR", which
requires a Category Name -- "Hydraulic Home Elevators" is a confirmed-Platinum category, used
here for every IM STAR Pro deal for simplicity; that means those cases also incidentally exercise
the Platinum stacking path, which is fine -- it's still a valid old-vs-new comparison).

Migration Matrix cases are deliberately NOT included here: SHEET_SCHEMA_V2.md notes essentially
all live Migration Matrix rows reference discontinued services, so a real-data pairing wouldn't
exist for most rules -- that logic is pinned by tests/unit/test_migration_matrix.py and
tests/unit/test_base_cost.py's matrix-triggered cases instead. TrustSEAL is the one exception
confirmed live in both sources, so its 2 LDP-gated Renewal cases are included below.
"""

ORDER_DEFAULTS = dict(payment_type="Full", tds=False, cashback=0.0,
                      global_proforma="No", global_proforma_adj=0.0,
                      active_star_count="0", active_pref_count="0")

_STAR_CAT_NAME = "Hydraulic Home Elevators"  # confirmed Platinum category, present in both sources

CASES = [
    {
        "name": "mdc_new_sale",
        "glid": "1111111111",
        "old_deals": [{"category": "Catalog", "service": "MDC", "tenure": "1 Year", "receipt_type": "New Sale"}],
        "new_deals": [{"category": "Catalog", "service": "MDC", "tenure": "1 Year", "receipt_type": "New Sale"}],
        "order": dict(ORDER_DEFAULTS),
    },
    {
        "name": "mdc_renewal_special_price_wins",
        "glid": "1111111112",
        "old_deals": [{"category": "Catalog", "service": "MDC", "tenure": "1 Year", "receipt_type": "Renewal", "ldp": "30000"}],
        "new_deals": [{"category": "Catalog", "service": "MDC", "tenure": "1 Year", "receipt_type": "Renewal", "ldp": "30000"}],
        "order": dict(ORDER_DEFAULTS),
    },
    {
        "name": "trustseal_renewal_matrix_low_ldp",
        "glid": "1111111113",
        "old_deals": [{"category": "Catalog", "service": "TrustSEAL", "tenure": "1 Year", "receipt_type": "Renewal", "ldp": "35000"}],
        "new_deals": [{"category": "Catalog", "service": "TrustSEAL", "tenure": "1 Year", "receipt_type": "Renewal", "ldp": "35000"}],
        "order": dict(ORDER_DEFAULTS),
    },
    {
        "name": "trustseal_renewal_matrix_high_ldp",
        "glid": "1111111114",
        "old_deals": [{"category": "Catalog", "service": "TrustSEAL", "tenure": "1 Year", "receipt_type": "Renewal", "ldp": "45000"}],
        "new_deals": [{"category": "Catalog", "service": "TrustSEAL", "tenure": "1 Year", "receipt_type": "Renewal", "ldp": "45000"}],
        "order": dict(ORDER_DEFAULTS),
    },
    # Convert to MYR is deliberately NOT included here: confirmed by direct inspection that zero
    # Rate Card rows have myr_applicable=Y for Jun'26 in the live data today, so any real-data
    # case would always fail validate_order's MYR-authorization check. That receipt type's
    # pro-rata scaling math is pinned instead by
    # tests/unit/test_base_cost.py::test_convert_to_myr_pro_rata_scaling_no_promo.
    {
        "name": "mdc_extension_from_mdc_1yr",
        "glid": "1111111116",
        "old_deals": [{"category": "Catalog", "service": "MDC", "tenure": "1 Year", "receipt_type": "Extension",
                       "ext_run_svc": "MDC-1-1 Year-", "ext_ldp": "30000"}],
        "new_deals": [{"category": "Catalog", "service": "MDC", "tenure": "1 Year", "receipt_type": "Extension",
                       "ext_run_service_name": "MDC", "ext_run_tenure_label": "1 Year", "ext_ldp": "30000"}],
        "order": dict(ORDER_DEFAULTS),
    },
    {
        "name": "ss_to_im_star_pro_non_pro_to_pro",
        "glid": "1111111117",
        "old_deals": [{"category": "STAR", "service": "IM STAR Pro", "tenure": "1 Year", "receipt_type": "Non Pro to Pro",
                       "cat_name": _STAR_CAT_NAME, "ext_run_svc": "SS", "ext_ldp": "20000"}],
        "new_deals": [{"category": "STAR", "service": "IM STAR Pro", "tenure": "1 Year", "receipt_type": "Non Pro to Pro",
                       "cat_name": _STAR_CAT_NAME, "ext_run_service_name": "SS", "ext_ldp": "20000"}],
        "order": dict(ORDER_DEFAULTS),
    },
    {
        "name": "upsell_ss_to_mdc",
        "glid": "1111111118",
        "old_deals": [{
            "category": "Catalog", "service": "MDC", "tenure": "1 Year", "receipt_type": "Upsell",
            "upsell_services": [{"svc": "SS", "ldp": "15000", "start_date": "01/01/2025", "end_date": "01/06/2026", "adj_type": ""}],
        }],
        "new_deals": [{
            "category": "Catalog", "service": "MDC", "tenure": "1 Year", "receipt_type": "Upsell",
            "upsell_services": [{"service_name": "SS", "tenure_label": "1 Year", "ldp": "15000",
                                 "start_date": "01/01/2025", "end_date": "01/06/2026", "adj_type": ""}],
        }],
        "order": dict(ORDER_DEFAULTS),
    },
    {
        "name": "combo_mdc_3yr_plus_im_star_pro_1yr",
        "glid": "1111111119",
        "old_deals": [
            {"category": "Catalog", "service": "MDC", "tenure": "3 Year", "receipt_type": "New Sale"},
            {"category": "STAR", "service": "IM STAR Pro", "tenure": "1 Year", "receipt_type": "New Sale",
             "cat_name": _STAR_CAT_NAME},
        ],
        "new_deals": [
            {"category": "Catalog", "service": "MDC", "tenure": "3 Year", "receipt_type": "New Sale"},
            {"category": "STAR", "service": "IM STAR Pro", "tenure": "1 Year", "receipt_type": "New Sale",
             "cat_name": _STAR_CAT_NAME},
        ],
        "order": dict(ORDER_DEFAULTS),
    },
    {
        "name": "platinum_category_bonus",
        "glid": "1111111120",
        "old_deals": [{"category": "STAR", "service": "IM STAR Pro", "tenure": "1 Year", "receipt_type": "New Sale",
                       "cat_name": _STAR_CAT_NAME}],
        "new_deals": [{"category": "STAR", "service": "IM STAR Pro", "tenure": "1 Year", "receipt_type": "New Sale",
                       "cat_name": _STAR_CAT_NAME}],
        "order": dict(ORDER_DEFAULTS),
    },
    {
        "name": "renewal_with_tds_and_part_payment",
        "glid": "1111111121",
        "old_deals": [{"category": "Catalog", "service": "MDC", "tenure": "1 Year", "receipt_type": "Renewal", "ldp": "30000"}],
        "new_deals": [{"category": "Catalog", "service": "MDC", "tenure": "1 Year", "receipt_type": "Renewal", "ldp": "30000"}],
        "order": dict(ORDER_DEFAULTS, payment_type="Part", tds=True),
    },
    {
        "name": "new_sale_with_cashback",
        "glid": "1111111122",
        "old_deals": [{"category": "Catalog", "service": "MDC", "tenure": "1 Year", "receipt_type": "New Sale"}],
        "new_deals": [{"category": "Catalog", "service": "MDC", "tenure": "1 Year", "receipt_type": "New Sale"}],
        "order": dict(ORDER_DEFAULTS, cashback=5000.0),
    },
]

DEAL_MONTH = "Jun'26"
