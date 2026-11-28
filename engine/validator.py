"""
Validation layer - the only layer that inspects raw JSON input.

Fails fast with a clear message so later layers only ever see
structurally valid data.
"""

SUPPORTED_TYPES = ["numeric", "boolean"]
NUMERIC_OPERATORS = [">=", "<=", ">", "<", "==", "between"]
BOOLEAN_OPERATORS = ["=="]


def _is_number(x) -> bool:
    return isinstance(x, (int, float)) and not isinstance(x, bool)


def _validate_constraint(constraint, criterion: dict):
    """Validate one constraint against the criterion it applies to."""

    name = criterion["name"]

    if not isinstance(constraint, dict):
        raise ValueError(f"Each constraint on '{name}' must be an object.")

    operator = constraint.get("operator")

    if operator is None:
        raise ValueError(f"Constraint on '{name}' must define an 'operator'.")

    if criterion["type"] == "boolean":
        if operator not in BOOLEAN_OPERATORS:
            raise ValueError(
                f"Boolean criterion '{name}' only supports the '==' operator."
            )
        if not isinstance(constraint.get("value"), bool):
            raise ValueError(
                f"Constraint on boolean criterion '{name}' needs a true/false 'value'."
            )
        return

    # Numeric criterion
    if operator not in NUMERIC_OPERATORS:
        raise ValueError(f"Unsupported operator '{operator}' on '{name}'.")

    if operator == "between":
        lo, hi = constraint.get("min"), constraint.get("max")
        if not (_is_number(lo) and _is_number(hi)):
            raise ValueError(
                f"'between' constraint on '{name}' needs numeric 'min' and 'max'."
            )
        if lo > hi:
            raise ValueError(
                f"'between' constraint on '{name}' has min ({lo}) greater than max ({hi})."
            )
    elif not _is_number(constraint.get("value")):
        raise ValueError(f"Constraint on '{name}' needs a numeric 'value'.")


def validate_input(data: dict):
    # ----------------------------
    # Top-level structure
    # ----------------------------
    if not isinstance(data, dict):
        raise ValueError("Input must be a JSON object.")

    if "criteria" not in data or "options" not in data:
        raise ValueError("Input must contain 'criteria' and 'options'.")

    criteria = data["criteria"]
    options = data["options"]

    if not isinstance(criteria, list) or not isinstance(options, list):
        raise ValueError("'criteria' and 'options' must be lists.")

    if not criteria:
        raise ValueError("Criteria cannot be empty.")

    if not options:
        raise ValueError("Options cannot be empty.")

    # ----------------------------
    # Validate Criteria Definitions
    # ----------------------------
    seen_names = set()

    for c in criteria:
        if not isinstance(c, dict) or "name" not in c or "type" not in c:
            raise ValueError("Each criterion must contain 'name' and 'type'.")

        name = c["name"]

        if name in seen_names:
            raise ValueError(f"Duplicate criterion name detected: '{name}'")

        seen_names.add(name)

        if c["type"] == "categorical":
            raise ValueError(
                f"Criterion '{name}': categorical criteria are not supported yet "
                f"(use 'numeric' or 'boolean')."
            )

        if c["type"] not in SUPPORTED_TYPES:
            raise ValueError(f"Invalid criterion type: {c['type']}")

        # Required flag must be boolean if present
        if "required" in c and not isinstance(c["required"], bool):
            raise ValueError(f"'required' must be boolean for criterion '{name}'.")

        # Numeric-specific validation
        if c["type"] == "numeric":
            if "goal" not in c:
                raise ValueError(f"Numeric criterion '{name}' must define 'goal'.")

            if c["goal"] not in ["benefit", "cost"]:
                raise ValueError(
                    f"Numeric criterion '{name}' goal must be 'benefit' or 'cost'."
                )

        # Constraint structure validation
        if "constraints" in c and c["constraints"] is not None:
            if not isinstance(c["constraints"], list):
                raise ValueError(f"'constraints' must be a list in '{name}'.")

            for constraint in c["constraints"]:
                _validate_constraint(constraint, c)

    criterion_lookup = {c["name"]: c for c in criteria}

    # ----------------------------
    # Top-level constraints (e.g. added by the CLI)
    # ----------------------------
    top_constraints = data.get("constraints", [])

    if top_constraints is None:
        top_constraints = []

    if not isinstance(top_constraints, list):
        raise ValueError("'constraints' must be a list.")

    for constraint in top_constraints:
        if not isinstance(constraint, dict) or "criterion" not in constraint:
            raise ValueError("Each top-level constraint must name a 'criterion'.")

        target = constraint["criterion"]

        if target not in criterion_lookup:
            raise ValueError(f"Constraint refers to unknown criterion '{target}'.")

        _validate_constraint(constraint, criterion_lookup[target])

    # ----------------------------
    # Weight Policy Validation
    # ----------------------------
    non_required = [c for c in criteria if not c.get("required", False)]

    weights_defined = [c.get("weight") is not None for c in non_required]

    if any(weights_defined) and not all(weights_defined):
        raise ValueError("Partial weight configuration is not allowed.")

    for c in non_required:
        weight = c.get("weight")

        if weight is None:
            continue

        if not _is_number(weight):
            raise ValueError(f"Weight for '{c['name']}' must be a number.")

        if weight == 0:
            raise ValueError("Zero weights are not allowed.")

        if weight < 0:
            raise ValueError(f"Weight for '{c['name']}' must be positive.")

    for c in criteria:
        if c.get("required", False) and c.get("weight") is not None:
            raise ValueError(
                f"Required criterion '{c['name']}' cannot have a weight."
            )

    # Reject case where all criteria are required (nothing to score)
    if all(c.get("required", False) for c in criteria):
        raise ValueError("At least one non-required criterion is required for scoring.")

    # ----------------------------
    # Validate Options
    # ----------------------------
    seen_options = set()

    for option in options:
        if not isinstance(option, dict) or "name" not in option or "values" not in option:
            raise ValueError("Each option must contain 'name' and 'values'.")

        if option["name"] in seen_options:
            raise ValueError(f"Duplicate option name detected: '{option['name']}'")

        seen_options.add(option["name"])

        if not isinstance(option["values"], dict):
            raise ValueError(f"'values' must be an object in option '{option['name']}'.")

        for criterion_name, criterion in criterion_lookup.items():

            if criterion_name not in option["values"]:
                raise ValueError(
                    f"Option '{option['name']}' missing value for criterion '{criterion_name}'."
                )

            value = option["values"][criterion_name]
            ctype = criterion["type"]

            # Type enforcement
            if ctype == "numeric":
                if not _is_number(value):
                    raise ValueError(
                        f"Value for '{criterion_name}' in option '{option['name']}' must be numeric."
                    )

            elif ctype == "boolean":
                if not isinstance(value, bool):
                    raise ValueError(
                        f"Value for '{criterion_name}' in option '{option['name']}' must be boolean."
                    )

    # If we reach here, input is valid
