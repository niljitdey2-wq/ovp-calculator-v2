from ovp_engine.core.months import MonthIndex
from ovp_engine.eligibility.migration_matrix import (
    MigrationMatrixRepository,
    check_days_window_gate,
    check_month_gate,
    validate_matrix_rule,
)

from .fixtures import InMemoryDataSource, months_rows


def _matrix_rows():
    return [
        {
            "matrix_id": "M001", "current_service_name": "TrustSEAL", "current_tenure_label": "1 Year",
            "current_package_label": None, "new_service_name": "TrustSEAL", "new_tenure_label": "1 Year",
            "new_package_label": None, "path": "SPECIAL_PRICE", "pricing_value": 40000,
            "required_ldp_operator": "<=", "required_ldp_value": 40000,
            "valid_from_month_id": "Jun'26", "valid_to_month_id": "Jul'26", "active": "Y",
        },
        {
            "matrix_id": "M002", "current_service_name": "TrustSEAL", "current_tenure_label": "1 Year",
            "current_package_label": None, "new_service_name": "TrustSEAL", "new_tenure_label": "1 Year",
            "new_package_label": None, "path": "SPECIAL_PRICE", "pricing_value": 45000,
            "required_ldp_operator": ">", "required_ldp_value": 40000,
            "valid_from_month_id": "Jun'26", "valid_to_month_id": "Jul'26", "active": "Y",
        },
        {
            "matrix_id": "M003", "current_service_name": "Retired Svc", "current_tenure_label": "1 Year",
            "current_package_label": None, "new_service_name": "New Svc", "new_tenure_label": "1 Year",
            "new_package_label": None, "path": "DISCOUNT_ON_BASE", "pricing_value": 0.15,
            "required_ldp_operator": None, "required_ldp_value": None,
            "valid_from_month_id": "Jun'26", "valid_to_month_id": "Jul'26", "active": "N",
        },
    ]


def _repo():
    return MigrationMatrixRepository(InMemoryDataSource({
        "Migration Matrix": _matrix_rows(),
        "Months": months_rows(),
    }))


def _months():
    return MonthIndex.from_rows(months_rows())


def test_find_rule_selects_by_ldp_gate_low_ldp():
    repo, months = _repo(), _months()
    rule = repo.find_rule("TrustSEAL", "1 Year", "TrustSEAL", "1 Year", ldp=35000, days_consumed=None,
                           month_id="Jun'26", months=months)
    assert rule is not None and rule.matrix_id == "M001"


def test_find_rule_selects_by_ldp_gate_high_ldp():
    repo, months = _repo(), _months()
    rule = repo.find_rule("TrustSEAL", "1 Year", "TrustSEAL", "1 Year", ldp=45000, days_consumed=None,
                           month_id="Jun'26", months=months)
    assert rule is not None and rule.matrix_id == "M002"


def test_find_rule_none_when_ldp_matches_no_gate():
    repo, months = _repo(), _months()
    # ldp == 40000 satisfies M001's "<=40000" (boundary), not M002's ">40000"
    rule = repo.find_rule("TrustSEAL", "1 Year", "TrustSEAL", "1 Year", ldp=40000, days_consumed=None,
                           month_id="Jun'26", months=months)
    assert rule is not None and rule.matrix_id == "M001"


def test_find_rule_ignores_inactive_rows():
    repo, months = _repo(), _months()
    rule = repo.find_rule("Retired Svc", "1 Year", "New Svc", "1 Year", ldp=0, days_consumed=None,
                           month_id="Jun'26", months=months)
    assert rule is None


def test_find_rule_out_of_month_window_returns_none():
    repo, months = _repo(), _months()
    rule = repo.find_rule("TrustSEAL", "1 Year", "TrustSEAL", "1 Year", ldp=35000, days_consumed=None,
                           month_id="Aug'26", months=months)
    assert rule is None


def test_check_days_window_gate_is_a_deliberate_noop():
    # v2's Migration Matrix has no required_days_min/max columns today -- must always pass.
    repo = _repo()
    rule = repo.find_rule("TrustSEAL", "1 Year", "TrustSEAL", "1 Year", ldp=35000, days_consumed=None,
                           month_id="Jun'26", months=_months())
    assert check_days_window_gate(rule, days_consumed=99999) is True
    assert check_days_window_gate(rule, days_consumed=None) is True


def test_check_month_gate_and_validate_matrix_rule_agree():
    repo = _repo()
    months = _months()
    rule = repo.find_rule("TrustSEAL", "1 Year", "TrustSEAL", "1 Year", ldp=35000, days_consumed=None,
                           month_id="Jun'26", months=months)
    assert check_month_gate(rule, "Jun'26", months) is True
    assert check_month_gate(rule, "Aug'26", months) is False
    assert validate_matrix_rule(rule, ldp=35000, days_consumed=None, month_id="Jun'26", months=months) is True
    assert validate_matrix_rule(rule, ldp=99999, days_consumed=None, month_id="Jun'26", months=months) is False
