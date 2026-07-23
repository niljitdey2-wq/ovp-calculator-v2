"""Runs the golden-master cases through ovp_engine + XlsxDataSource("OVP_v2_Sheet.xlsx")."""
import os

from ovp_engine.context import load_pricing_context
from ovp_engine.data.xlsx_source import XlsxDataSource
from ovp_engine.pricing.deal import DealInput
from ovp_engine.pricing.order import price_order

from .fixtures.cases import CASES, DEAL_MONTH

_PROJECT_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_XLSX_PATH = os.path.join(_PROJECT_ROOT, "OVP_v2_Sheet.xlsx")


def run_new_cases() -> dict:
    source = XlsxDataSource(_XLSX_PATH)
    ctx = load_pricing_context(DEAL_MONTH, source)

    results = {}
    for case in CASES:
        deals = [DealInput.from_dict(d) for d in case["new_deals"]]
        order = price_order(ctx, case["glid"], deals, **case["order"])
        results[case["name"]] = order
    return results


if __name__ == "__main__":
    import json
    print(json.dumps(run_new_cases(), indent=2, default=str))
