from ovp_engine.eligibility.combos import ComboRule, enumerate_matchings, find_combo_candidates


def _rule(cid, s1, t1, s2, t2, disc):
    return ComboRule(
        combo_id=cid, service_name_1=s1, tenure_label_1=t1, service_name_2=s2, tenure_label_2=t2,
        discount_pct=disc, valid_from_month_id=None, valid_to_month_id=None, active=True,
    )


def test_find_combo_candidates_matches_both_sides_present():
    cart = {("MDC", "3 Year"), ("IM STAR Pro", "1 Year"), ("TrustSEAL", "1 Year")}
    rules = [
        _rule("C1", "MDC", "3 Year", "IM STAR Pro", "1 Year", 0.05),
        _rule("C2", "MDC", "3 Year", "Not In Cart", "1 Year", 0.10),
    ]
    candidates = find_combo_candidates(cart, rules)
    assert len(candidates) == 1
    pair_set, disc = candidates[0]
    assert pair_set == frozenset({("MDC", "3 Year"), ("IM STAR Pro", "1 Year")})
    assert disc == 0.05


def test_enumerate_matchings_mutually_exclusive():
    # Two combos both involve MDC-3Year -- can't both apply to the same cart item at once.
    pairs = [
        (frozenset({("MDC", "3 Year"), ("A", "1 Year")}), 0.05),
        (frozenset({("MDC", "3 Year"), ("B", "1 Year")}), 0.10),
        (frozenset({("C", "1 Year"), ("D", "1 Year")}), 0.20),
    ]
    matchings = enumerate_matchings(pairs)
    # Empty matching + each single pair + the two multi-pair combos that don't share an item
    assert [] in matchings
    assert [pairs[0]] in matchings
    assert [pairs[1]] in matchings
    assert [pairs[2]] in matchings
    assert [pairs[0], pairs[2]] in matchings
    assert [pairs[1], pairs[2]] in matchings
    # pairs[0] and pairs[1] share ("MDC","3 Year") -- must never co-occur
    assert not any(pairs[0] in m and pairs[1] in m for m in matchings)


def test_enumerate_matchings_empty_input():
    assert enumerate_matchings([]) == [[]]
