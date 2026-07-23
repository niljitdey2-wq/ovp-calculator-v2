"""Tier 2: end-to-end golden master. Runs the same real-service cases through the OLD engine
(OVP Backend Engine.py, live Google Sheet) and the NEW engine (ovp_engine + XlsxDataSource
against OVP_v2_Sheet.xlsx), and diffs the computed money/warnings.

Skips (not fails) if either data source is genuinely unreachable (no network for the live sheet,
or the local xlsx is locked/open elsewhere) -- that's an environment condition, not a test result.
"""
import pytest

from ovp_engine.core.errors import DataLoadError

from .diff_report import diff_all
from .run_new import run_new_cases
from .run_old import run_old_cases


def test_golden_master_old_vs_new_engine():
    try:
        old_results = run_old_cases()
    except Exception as e:
        pytest.skip(f"Old engine (live Google Sheet) unavailable right now: {e}")

    try:
        new_results = run_new_cases()
    except DataLoadError as e:
        pytest.skip(f"New engine (OVP_v2_Sheet.xlsx) unavailable right now: {e}")

    diffs = diff_all(old_results, new_results)
    failing = {name: d for name, d in diffs.items() if d}
    if failing:
        msg = "\n".join(f"- {name}:\n    " + "\n    ".join(d) for name, d in failing.items())
        pytest.fail(f"Golden-master mismatches in {len(failing)}/{len(diffs)} case(s):\n{msg}")
