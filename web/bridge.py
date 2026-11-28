"""
Browser bridge for the Decision Companion Engine.

Runs inside Pyodide. It calls the exact same `run_engine()` the CLI uses and
only converts the result to JSON for the web page. It also explains *why*
eliminated options were filtered out, using the engine's own constraint check.
"""

import json
from dataclasses import asdict

from engine.engine import run_engine
from engine.constraint_filter import _check_constraint


SYMBOLS = {">=": "≥", "<=": "≤", ">": ">", "<": "<", "==": "="}


def _describe(constraint):
    op = constraint["operator"]
    if op == "between":
        return f"between {constraint['min']:g} and {constraint['max']:g}"
    value = constraint["value"]
    if isinstance(value, bool):
        return f"must be {'yes' if value else 'no'}"
    return f"{SYMBOLS.get(op, op)} {value:g}"


def _all_constraints(data):
    """Per-criterion constraints plus top-level ones, keyed by criterion name."""
    found = {}
    for c in data["criteria"]:
        for constraint in c.get("constraints") or []:
            found.setdefault(c["name"], []).append(constraint)
    for constraint in data.get("constraints") or []:
        found.setdefault(constraint["criterion"], []).append(constraint)
    return found


def _eliminations(data, survivors):
    constraints = _all_constraints(data)
    out = []
    for option in data["options"]:
        if option["name"] in survivors:
            continue
        reasons = []
        for cname, items in constraints.items():
            value = option["values"].get(cname)
            for constraint in items:
                if value is None or not _check_constraint(value, constraint):
                    shown = ("yes" if value else "no") if isinstance(value, bool) else value
                    reasons.append({
                        "criterion": cname,
                        "value": shown,
                        "rule": _describe(constraint),
                    })
        out.append({"name": option["name"], "reasons": reasons})
    return out


def run(json_text):
    data = json.loads(json_text)

    try:
        result = run_engine(data)
    except (ValueError, NotImplementedError, KeyError, TypeError) as e:
        return json.dumps({"ok": False, "error": str(e)})

    survivors = {o.name for o in result["surviving"]}

    ranked = [
        {
            "name": item["name"],
            "rank": item["rank"],
            "final_score": item["final_score"],
            "breakdown": [asdict(b) for b in item["breakdown"]],
        }
        for item in result["ranked"]
    ]

    return json.dumps({
        "ok": True,
        "total": len(data["options"]),
        "ranked": ranked,
        "eliminated": _eliminations(data, survivors),
    })
