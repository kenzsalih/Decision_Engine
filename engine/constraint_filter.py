# engine/constraint_filter.py

"""
Hard constraint filtering.

- Constraints are evaluated on raw values, before normalization.
- AND logic: an option must satisfy every constraint on every criterion.
- Any criterion (required or not) may carry constraints.
- Numeric comparisons use a float tolerance (EPSILON) so values such as
  99.9000000001 vs 99.9 are not rejected because of floating-point noise.
"""

from typing import List
from models.dataclasses import Criterion, Option


EPSILON = 1e-6


def apply_constraints(criteria: List[Criterion], options: List[Option]) -> List[Option]:
    """
    Filter options based on constraints defined on criteria.
    """

    surviving = []

    for option in options:
        if _satisfies_all_constraints(option, criteria):
            surviving.append(option)

    return surviving


def _satisfies_all_constraints(
    option: Option,
    criteria: List[Criterion]
) -> bool:

    for criterion in criteria:

        # Skip criteria that have no constraints
        if not criterion.constraints:
            continue

        value = option.values.get(criterion.name)

        # Missing value fails constraint check
        if value is None:
            return False

        for constraint in criterion.constraints:
            if not _check_constraint(value, constraint):
                return False

    return True


def _is_number(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _check_constraint(value, constraint: dict) -> bool:

    if "operator" not in constraint:
        raise ValueError("Invalid constraint format: missing 'operator'.")

    operator = constraint["operator"]

    if operator == "between":
        return (constraint["min"] - EPSILON) <= value <= (constraint["max"] + EPSILON)

    target = constraint["value"]

    if operator == "==":
        if _is_number(value) and _is_number(target):
            return abs(value - target) <= EPSILON
        return value == target

    if operator == ">=":
        return value >= target - EPSILON

    if operator == "<=":
        return value <= target + EPSILON

    if operator == ">":
        return value > target + EPSILON

    if operator == "<":
        return value < target - EPSILON

    raise ValueError(f"Unsupported operator: {operator}")
