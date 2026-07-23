"""Migration Matrix rule lookup + gatekeeping.

v2's `path`, `required_ldp_operator`, `required_ldp_value` are already split/typed columns, so the
old free-text "Special Price"/"Discount on Base Price"/"<=40000" parsing disappears entirely.
`required_days_min`/`required_days_max` do NOT exist in the actual built workbook (present in the
design doc, not carried into the .xlsx) -- check_days_window_gate is kept as its own function that
always returns True today, a deliberate no-op slot rather than a removed feature.
"""
from dataclasses import dataclass
from typing import Literal, Optional

from ..core.months import MonthIndex
from ..core.parsing import clean_str, parse_bool_flag, parse_num
from ..data.source import DataSource
from ..data import tables

PathType = Literal["SPECIAL_PRICE", "DISCOUNT_ON_BASE"]


@dataclass(frozen=True)
class MatrixRule:
    matrix_id: str
    current_service_name: str
    current_tenure_label: str
    current_package_label: Optional[str]
    new_service_name: str
    new_tenure_label: str
    new_package_label: Optional[str]
    path: str
    pricing_value: float
    required_ldp_operator: Optional[str]
    required_ldp_value: Optional[float]
    valid_from_month_id: Optional[str]
    valid_to_month_id: Optional[str]
    active: bool


def _norm(s: str) -> str:
    return clean_str(s).casefold()


class MigrationMatrixRepository:
    def __init__(self, source: DataSource):
        self._rules: list[MatrixRule] = []
        for row in source.get_rows(tables.MIGRATION_MATRIX):
            self._rules.append(
                MatrixRule(
                    matrix_id=clean_str(row.get("matrix_id")),
                    current_service_name=clean_str(row.get("current_service_name")),
                    current_tenure_label=clean_str(row.get("current_tenure_label")),
                    current_package_label=clean_str(row.get("current_package_label")) or None,
                    new_service_name=clean_str(row.get("new_service_name")),
                    new_tenure_label=clean_str(row.get("new_tenure_label")),
                    new_package_label=clean_str(row.get("new_package_label")) or None,
                    path=clean_str(row.get("path")).upper(),
                    pricing_value=parse_num(row.get("pricing_value")) or 0.0,
                    required_ldp_operator=clean_str(row.get("required_ldp_operator")) or None,
                    required_ldp_value=parse_num(row.get("required_ldp_value")),
                    valid_from_month_id=clean_str(row.get("valid_from_month_id")) or None,
                    valid_to_month_id=clean_str(row.get("valid_to_month_id")) or None,
                    active=parse_bool_flag(row.get("active")),
                )
            )

    def find_rule(
        self,
        current_service_name: str,
        current_tenure_label: str,
        new_service_name: str,
        new_tenure_label: str,
        ldp: float,
        days_consumed: Optional[int],
        month_id: str,
        months: MonthIndex,
    ) -> Optional[MatrixRule]:
        """Replaces _get_matrix_rule. Matches on (current, new) service+tenure pairs -- v2 stores
        these as plain columns, so no concat-string cleaning/splitting is needed (the old code's
        aggressive `.replace(" ","").replace("-","").lower()` existed only to tame a hand-typed
        concatenated identifier that no longer exists)."""
        if not current_service_name or not new_service_name:
            return None
        c_svc, c_ten = _norm(current_service_name), _norm(current_tenure_label)
        n_svc, n_ten = _norm(new_service_name), _norm(new_tenure_label)
        for rule in self._rules:
            if not rule.active:
                continue
            if (
                _norm(rule.current_service_name) == c_svc
                and _norm(rule.current_tenure_label) == c_ten
                and _norm(rule.new_service_name) == n_svc
                and _norm(rule.new_tenure_label) == n_ten
            ):
                if validate_matrix_rule(rule, ldp, days_consumed, month_id, months):
                    return rule
        return None


def check_ldp_gate(rule: MatrixRule, ldp: float) -> bool:
    """Replaces Gatekeeper 1 -- operator/value are already split columns, no more parsing "<=40000"."""
    if rule.required_ldp_operator is None or rule.required_ldp_value is None:
        return True
    op, req_val = rule.required_ldp_operator.strip(), rule.required_ldp_value
    if op == "<=":
        return ldp <= req_val
    if op == ">=":
        return ldp >= req_val
    if op == "<":
        return ldp < req_val
    if op == ">":
        return ldp > req_val
    if op == "==":
        return ldp == req_val
    return True


def check_days_window_gate(rule: MatrixRule, days_consumed: Optional[int]) -> bool:
    """Gatekeeper 2 slot. v2's Migration Matrix has no required_days_min/max columns today
    (confirmed absent from the actual built workbook) -- deliberate no-op, not a removed feature.
    Wiring the real Upsell-days-consumed-window check back in later is a body-only change here."""
    return True


def check_month_gate(rule: MatrixRule, month_id: str, months: MonthIndex) -> bool:
    """Replaces Gatekeeper 3 -- valid_from/valid_to range via MonthIndex, not a substring match."""
    return months.is_within(month_id, rule.valid_from_month_id, rule.valid_to_month_id)


def validate_matrix_rule(
    rule: MatrixRule, ldp: float, days_consumed: Optional[int], month_id: str, months: MonthIndex
) -> bool:
    """Replaces _validate_matrix_rule -- composes the 3 gates above."""
    if rule is None:
        return False
    return (
        check_ldp_gate(rule, ldp)
        and check_days_window_gate(rule, days_consumed)
        and check_month_gate(rule, month_id, months)
    )
