# engine/engine.py

from engine.validator import validate_input
from engine.input_parser import parse_input
from engine.constraint_filter import apply_constraints
from engine.normalization import normalize_all
from engine.scoring import score_options
from engine.ranking import rank_options

def run_engine(data: dict):

    validate_input(data)

    criteria, options = parse_input(data)

    # Attach top-level constraints (e.g. from the CLI) to their criteria.
    # The validator has already checked that every referenced criterion exists.
    criterion_lookup = {c.name: c for c in criteria}

    for constraint in data.get("constraints") or []:
        criterion = criterion_lookup[constraint["criterion"]]
        if criterion.constraints is None:
            criterion.constraints = []
        criterion.constraints.append(constraint)

    surviving_options = apply_constraints(criteria, options)

    if not surviving_options:
        return {
            "surviving": [],
            "normalized": {},
            "scored": {},
            "ranked": []
        }

    normalized = normalize_all(criteria, surviving_options)

    scored = score_options(criteria, surviving_options, normalized)

    ranked = rank_options(scored)

    return {
        "surviving": surviving_options,
        "normalized": normalized,
        "scored": scored,
        "ranked": ranked
    }