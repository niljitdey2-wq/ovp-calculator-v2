"""Runs the golden-master cases through OVP Backend Engine.py (old engine, live Google Sheet).

Loaded via importlib.util.spec_from_file_location because the file has a space in its name --
the one place in this whole rewrite that shim is still needed, since we're deliberately running
the OLD, unmodified engine as the comparison baseline.
"""
import importlib.util
import os

from .fixtures.cases import CASES, DEAL_MONTH

_V2_ROOT = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_REPO_ROOT = os.path.dirname(_V2_ROOT)  # "OVP Backend Engine.py" lives one level above v2/
_OLD_ENGINE_PATH = os.path.join(_REPO_ROOT, "OVP Backend Engine.py")


def _load_old_engine():
    spec = importlib.util.spec_from_file_location("ovp_old_engine_gm", _OLD_ENGINE_PATH)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def run_old_cases() -> dict:
    old = _load_old_engine()
    ctx = old.load_pricing_context(DEAL_MONTH)

    results = {}
    for case in CASES:
        deals = [old.DealInput.from_dict(d) for d in case["old_deals"]]
        order = old.price_order(ctx, case["glid"], deals, **case["order"])
        results[case["name"]] = order
    return results


if __name__ == "__main__":
    import json
    print(json.dumps(run_old_cases(), indent=2, default=str))
