"""Diffs an old-engine order result against a new-engine order result for the same case.

Numeric fields (price, map, total_mrp, total_map) are compared exactly (within float tolerance).
`note` text is compared via semantic markers, not exact-string equality -- note formatting is
expected to diverge cosmetically (e.g. "Category Value" is always "" now, note wording for a few
edge cases differs slightly -- see the deviations documented in map_calculator.py/base_cost.py).
`cat_value` is excluded entirely: confirmed dropped from the v2 schema (dead in the old engine too).
"""

NOTE_MARKERS = ["Combo", "Platinum", "NP2P", "Matrix", "MYR", "PayDisc", "GST", "TDS", "Promo", "Credit"]
NUMERIC_FIELDS = ["price", "map"]
TOLERANCE = 0.01


def diff_order(name: str, old_order: dict, new_order: dict) -> list[str]:
    diffs = []
    old_rows, new_rows = old_order["rows"], new_order["rows"]
    if len(old_rows) != len(new_rows):
        diffs.append(f"row count mismatch: old={len(old_rows)} new={len(new_rows)}")
        return diffs

    for i, (o, n) in enumerate(zip(old_rows, new_rows)):
        for field in NUMERIC_FIELDS:
            ov, nv = float(o.get(field) or 0), float(n.get(field) or 0)
            if abs(ov - nv) > TOLERANCE:
                diffs.append(f"row {i}: {field} mismatch old={ov} new={nv}")

        old_note, new_note = o.get("note") or "", n.get("note") or ""
        for marker in NOTE_MARKERS:
            in_old, in_new = marker in old_note, marker in new_note
            if in_old != in_new:
                diffs.append(
                    f"row {i}: note marker {marker!r} presence differs "
                    f"(old={in_old} new={in_new}) -- old note={old_note!r} new note={new_note!r}"
                )

    if abs(float(old_order["total_mrp"]) - float(new_order["total_mrp"])) > TOLERANCE:
        diffs.append(f"total_mrp mismatch: old={old_order['total_mrp']} new={new_order['total_mrp']}")
    if abs(float(old_order["total_map"]) - float(new_order["total_map"])) > TOLERANCE:
        diffs.append(f"total_map mismatch: old={old_order['total_map']} new={new_order['total_map']}")
    if bool(old_order["cashback_warning"]) != bool(new_order["cashback_warning"]):
        diffs.append(
            f"cashback_warning mismatch: old={old_order['cashback_warning']} new={new_order['cashback_warning']}"
        )
    return diffs


def diff_all(old_results: dict, new_results: dict) -> dict[str, list[str]]:
    out = {}
    for name in old_results:
        out[name] = diff_order(name, old_results[name], new_results.get(name, {"rows": [], "total_mrp": -1,
                                                                                 "total_map": -1, "cashback_warning": None}))
    return out
