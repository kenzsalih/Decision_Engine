"""
Runs the hand-written JSON fixtures in tests/validation_tests and
tests/constraint_filtering_tests through the full engine.
"""

import json
from pathlib import Path

import pytest

from engine.engine import run_engine


HERE = Path(__file__).parent


def load(folder, name):
    return json.loads((HERE / folder / name).read_text(encoding="utf-8"))


@pytest.mark.parametrize("name, message", [
    ("test_invalid_type.json", "must be boolean"),
    ("test_missing_value.json", "missing value for criterion 'latency_ms'"),
    ("test_partial_weight.json", "Partial weight configuration"),
    ("test_zero_weight.json", "Zero weights are not allowed"),
])
def test_invalid_fixtures_are_rejected(name, message):
    with pytest.raises(ValueError, match=message):
        run_engine(load("validation_tests", name))


@pytest.mark.parametrize("name, expected_ranking", [
    ("all_survive.json", ["GCP", "AWS"]),
    ("partial.json", ["AWS"]),
    ("all_eliminate.json", []),
    # availability 99.949 vs limit >= 99.95: the gap (0.001) is far larger than
    # the 1e-6 tolerance, so the option is correctly eliminated.
    ("tolerance_checking.json", []),
])
def test_constraint_fixtures(name, expected_ranking):
    result = run_engine(load("constraint_filtering_tests", name))
    assert [r["name"] for r in result["ranked"]] == expected_ranking
