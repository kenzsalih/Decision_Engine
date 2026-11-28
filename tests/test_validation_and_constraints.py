import copy

import pytest

from engine.engine import run_engine
from engine.validator import validate_input


BASE = {
    "criteria": [
        {"name": "price", "type": "numeric", "goal": "cost"},
        {"name": "ssd", "type": "boolean"},
    ],
    "options": [
        {"name": "A", "values": {"price": 100, "ssd": True}},
        {"name": "B", "values": {"price": 120, "ssd": False}},
    ],
}


def make(**changes):
    data = copy.deepcopy(BASE)
    data.update(changes)
    return data


# ---------- tolerance ----------

def test_constraint_tolerance_accepts_float_noise():
    data = make(constraints=[{"criterion": "price", "operator": "<=", "value": 99.9999999}])
    names = [o.name for o in run_engine(data)["surviving"]]
    assert names == ["A"]


def test_between_constraint_filters():
    data = make(constraints=[{"criterion": "price", "operator": "between", "min": 110, "max": 130}])
    names = [r["name"] for r in run_engine(data)["ranked"]]
    assert names == ["B"]


def test_all_eliminated_returns_full_contract():
    data = make(constraints=[{"criterion": "price", "operator": "<", "value": 50}])
    result = run_engine(data)
    assert result == {"surviving": [], "normalized": {}, "scored": {}, "ranked": []}


# ---------- top-level constraint validation ----------

@pytest.mark.parametrize("constraint, message", [
    ({"criterion": "ram", "operator": ">=", "value": 8}, "unknown criterion"),
    ({"criterion": "price", "operator": "!=", "value": 8}, "Unsupported operator"),
    ({"criterion": "price", "operator": ">=", "value": "cheap"}, "numeric 'value'"),
    ({"criterion": "price", "operator": "between", "min": 200, "max": 100}, "greater than max"),
    ({"criterion": "ssd", "operator": ">=", "value": True}, "only supports"),
    ({"criterion": "ssd", "operator": "==", "value": 1}, "true/false"),
])
def test_invalid_top_level_constraints_rejected(constraint, message):
    with pytest.raises(ValueError, match=message):
        validate_input(make(constraints=[constraint]))


def test_per_criterion_between_constraint_is_valid():
    data = copy.deepcopy(BASE)
    data["criteria"][0]["constraints"] = [{"operator": "between", "min": 90, "max": 110}]
    names = [r["name"] for r in run_engine(data)["ranked"]]
    assert names == ["A"]


# ---------- weights, types, names ----------

def test_negative_weight_rejected():
    data = copy.deepcopy(BASE)
    data["criteria"][0]["weight"] = -1
    data["criteria"][1]["weight"] = 2
    with pytest.raises(ValueError, match="positive"):
        validate_input(data)


def test_categorical_rejected_with_clear_message():
    data = copy.deepcopy(BASE)
    data["criteria"].append({"name": "brand", "type": "categorical"})
    for o in data["options"]:
        o["values"]["brand"] = "x"
    with pytest.raises(ValueError, match="not supported yet"):
        validate_input(data)


def test_duplicate_option_names_rejected():
    data = copy.deepcopy(BASE)
    data["options"][1]["name"] = "A"
    with pytest.raises(ValueError, match="Duplicate option"):
        validate_input(data)


def test_boolean_not_accepted_as_numeric_value():
    data = copy.deepcopy(BASE)
    data["options"][0]["values"]["price"] = True
    with pytest.raises(ValueError, match="must be numeric"):
        validate_input(data)
