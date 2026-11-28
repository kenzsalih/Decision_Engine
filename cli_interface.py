import json
import os

from engine.engine import run_engine


SAMPLE_PATH = os.path.join(
    os.path.dirname(os.path.abspath(__file__)),
    "sample_inputs",
    "cloud_provider_selection.json",
)

MAX_FILE_BYTES = 1_000_000


# ----------------------------
# JSON files: same format as sample_inputs/ and the web demo's export
# ----------------------------

def clean_path(raw):
    """Trim spaces and surrounding quotes (Windows 'Copy as path' adds quotes)."""
    raw = raw.strip()
    if len(raw) >= 2 and raw[0] == raw[-1] and raw[0] in "\"'":
        raw = raw[1:-1]
    return os.path.expanduser(raw.strip())


def default_filename(topic):
    slug = "".join(ch if ch.isalnum() else "-" for ch in (topic or "").lower())
    slug = "-".join(part for part in slug.split("-") if part)[:60]
    return f"{slug or 'decision'}.json"


def load_decision_json(path):
    """Read a decision file. Raises ValueError with a readable message."""
    if not os.path.isfile(path):
        raise ValueError(f"File not found: {path}")

    if os.path.getsize(path) > MAX_FILE_BYTES:
        raise ValueError("File is too large to be a decision (over 1 MB).")

    try:
        with open(path, "r", encoding="utf-8-sig") as f:
            data = json.load(f)
    except json.JSONDecodeError as e:
        raise ValueError(f"Not valid JSON (line {e.lineno}, column {e.colno}).")
    except (OSError, UnicodeDecodeError) as e:
        raise ValueError(f"Could not read the file ({e}).")

    if not isinstance(data, dict):
        raise ValueError("The file is not a decision (expected a JSON object).")

    return data


def save_decision_json(data, path):
    """Write a decision in the engine's input format."""
    decision = {}
    if data.get("topic"):
        decision["topic"] = data["topic"]
    decision["criteria"] = data["criteria"]
    decision["options"] = data["options"]
    if data.get("constraints"):
        decision["constraints"] = data["constraints"]

    folder = os.path.dirname(os.path.abspath(path))
    os.makedirs(folder, exist_ok=True)

    with open(path, "w", encoding="utf-8") as f:
        json.dump(decision, f, indent=2, ensure_ascii=False)
        f.write("\n")


# ----------------------------
# Input helpers: re-prompt on bad input instead of crashing
# ----------------------------

def ask_text(prompt):
    while True:
        value = input(prompt).strip()
        if value:
            return value
        print("Please enter a value.")


def ask_int(prompt, minimum=1):
    while True:
        raw = input(prompt).strip()
        try:
            value = int(raw)
        except ValueError:
            print("Please enter a whole number.")
            continue
        if value < minimum:
            print(f"Please enter a number of at least {minimum}.")
            continue
        return value


def ask_float(prompt, positive=False):
    while True:
        raw = input(prompt).strip()
        try:
            value = float(raw)
        except ValueError:
            print("Please enter a number.")
            continue
        if value != value or value in (float("inf"), float("-inf")):
            print("Please enter a finite number.")
            continue
        if positive and value <= 0:
            print("Please enter a number greater than 0.")
            continue
        # keep whole numbers as ints so saved JSON reads 1000, not 1000.0
        return int(value) if value.is_integer() else value


def ask_yes_no(prompt):
    while True:
        raw = input(prompt).strip().lower()
        if raw in ("y", "yes"):
            return True
        if raw in ("n", "no"):
            return False
        print("Please enter 'y' or 'n'.")


def ask_choice(prompt, choices):
    while True:
        raw = input(prompt).strip().lower()
        if raw in choices:
            return raw
        print(f"Please enter one of: {', '.join(choices)}.")


def ask_unique_name(prompt, taken):
    while True:
        name = ask_text(prompt)
        if name in taken:
            print(f"'{name}' is already used. Please enter a different name.")
            continue
        return name


# ----------------------------
# Main menu
# ----------------------------

def start_cli():
    print("\n=== Decision Companion Engine ===")
    print("Deterministic MCDA decision system")

    try:
        while True:
            print("\nSelect mode:")
            print("1. Run cloud provider example")
            print("2. Create your own decision")
            print("3. Load a decision from a JSON file")
            print("4. Exit")

            choice = input("Enter choice: ").strip()

            if choice == "1":
                run_cloud_example()

            elif choice == "2":
                run_custom_decision()

            elif choice == "3":
                run_from_file()

            elif choice == "4":
                print("Exiting.")
                break

            else:
                print("Invalid choice.")

    except (KeyboardInterrupt, EOFError):
        print("\nExiting.")


def run_cloud_example():
    try:
        with open(SAMPLE_PATH, "r") as f:
            data = json.load(f)
    except (OSError, json.JSONDecodeError) as e:
        print(f"Error: could not load sample input ({e}).")
        return

    print("\nCloud Provider Selection Example")

    all_criteria = data["criteria"]

    print("\nAvailable Criteria:")
    for i, c in enumerate(all_criteria, start=1):
        print(f"{i}. {c['name']}")

    selected_indexes = []

    while not selected_indexes:
        selected = input(
            "\nEnter criteria numbers that you are interested in, separated by comma (example: 1,3): "
        )

        for x in selected.split(","):
            x = x.strip()
            if not x:
                continue
            try:
                idx = int(x) - 1
            except ValueError:
                print(f"Ignoring invalid input: {x}")
                continue
            if 0 <= idx < len(all_criteria) and idx not in selected_indexes:
                selected_indexes.append(idx)
            else:
                print(f"Ignoring invalid criterion number: {x}")

        if not selected_indexes:
            print("Please select at least one criterion.")

    use_weights = ask_yes_no("Do you want to assign weights? (y/n): ")
    use_builtin = ask_yes_no(
        "Use the example's built-in constraints (e.g. cost <= 120)? (y/n): "
    )

    selected_criteria = []
    weights = []

    for idx in selected_indexes:
        base = all_criteria[idx]

        criterion = {
            "name": base["name"],
            "type": base["type"],
        }

        if base.get("goal") is not None:
            criterion["goal"] = base["goal"]

        if use_builtin and base.get("constraints"):
            criterion["constraints"] = base["constraints"]

        if use_weights:
            weight = ask_float(f"Weight for {base['name']}: ", positive=True)
            weights.append(weight)
            criterion["weight"] = weight

        selected_criteria.append(criterion)

    if use_weights:
        total = sum(weights)
        if abs(total - 1.0) > 1e-6:
            print(f"\nNote: weights sum to {total:.3f}. They will be normalized by the engine.")

    data["topic"] = "Choosing a cloud provider"
    data["criteria"] = selected_criteria
    data["constraints"] = add_constraints(selected_criteria)

    if run_and_display(data):
        offer_export(data)


def run_custom_decision():
    topic = ask_text("\nEnter decision topic: ")

    num_options = ask_int("Number of options: ", minimum=2)
    options = []
    option_names = set()

    for i in range(num_options):
        name = ask_unique_name(f"Option {i+1} name: ", option_names)
        option_names.add(name)
        options.append({"name": name, "values": {}})

    num_criteria = ask_int("\nNumber of criteria: ", minimum=1)

    use_weights = ask_yes_no("Do you want to assign weights? (y/n): ")

    criteria = []
    criterion_names = set()
    weights = []

    for i in range(num_criteria):
        print(f"\nCriterion {i+1}")

        name = ask_unique_name("Name: ", criterion_names)
        criterion_names.add(name)

        ctype = ask_choice("Type (numeric/boolean): ", ["numeric", "boolean"])

        criterion = {
            "name": name,
            "type": ctype
        }

        if ctype == "numeric":
            criterion["goal"] = ask_choice("Goal (benefit/cost): ", ["benefit", "cost"])

        if use_weights:
            weight = ask_float("Weight: ", positive=True)
            weights.append(weight)
            criterion["weight"] = weight

        criteria.append(criterion)

    if use_weights:
        total = sum(weights)
        if abs(total - 1.0) > 1e-6:
            print(f"\nNote: weights sum to {total:.3f}. They will be normalized by the engine.")

    print("\nEnter values for each option:")

    for option in options:
        print(f"\nOption: {option['name']}")

        for c in criteria:
            if c["type"] == "boolean":
                value = ask_choice(f"{c['name']} (true/false): ", ["true", "false"]) == "true"
            else:
                value = ask_float(f"{c['name']}: ")

            option["values"][c["name"]] = value

    print("\nAll inputs collected.")

    data = {
        "topic": topic,
        "criteria": criteria,
        "options": options,
        "constraints": add_constraints(criteria)
    }

    print(f"\nDecision: {topic}")
    if run_and_display(data):
        offer_export(data)


def run_from_file():
    print("\nLoad a decision saved as JSON (for example one exported from the CLI or the web demo).")
    raw = input("Path to JSON file (leave empty to cancel): ")

    if not raw.strip():
        print("Cancelled.")
        return

    path = clean_path(raw)

    try:
        data = load_decision_json(path)
    except ValueError as e:
        print(f"Error: {e}")
        return

    if data.get("topic"):
        print(f"\nDecision: {data['topic']}")

    criteria = data.get("criteria")
    options = data.get("options")
    if isinstance(criteria, list) and isinstance(options, list):
        print(f"Loaded {len(options)} option(s) and {len(criteria)} criteria from {os.path.basename(path)}.")

    run_and_display(data)


def offer_export(data):
    if not ask_yes_no("\nSave this decision to a JSON file? (y/n): "):
        return

    default = default_filename(data.get("topic"))

    while True:
        raw = input(f"File name [{default}]: ")
        path = clean_path(raw) if raw.strip() else default

        if not path.lower().endswith(".json"):
            path += ".json"

        if os.path.exists(path) and not ask_yes_no(f"'{path}' already exists. Overwrite it? (y/n): "):
            continue

        try:
            save_decision_json(data, path)
        except OSError as e:
            print(f"Could not save the file ({e}).")
            if ask_yes_no("Try a different file name? (y/n): "):
                continue
            return

        print(f"Saved to {os.path.abspath(path)}")
        print("You can load it again with option 3, or import it in the web demo.")
        return


def add_constraints(criteria):
    constraints = []

    if not ask_yes_no("\nDo you want to add constraints? (y/n): "):
        return constraints

    while True:
        print("\nSelect criterion to constrain:")

        for i, c in enumerate(criteria, start=1):
            print(f"{i}. {c['name']}")

        while True:
            idx = ask_int("Enter number: ", minimum=1) - 1
            if idx < len(criteria):
                break
            print("Invalid selection.")

        c = criteria[idx]
        cname = c["name"]

        if c["type"] == "boolean":

            print("\nBoolean constraint:")
            print("1. must be True")
            print("2. must be False")

            choice = ask_choice("Enter choice: ", ["1", "2"])

            constraints.append({
                "criterion": cname,
                "operator": "==",
                "value": choice == "1"
            })

        else:

            print("\nConstraint type:")
            print("1. >")
            print("2. <")
            print("3. >=")
            print("4. <=")
            print("5. between")

            choice = ask_choice("Enter choice: ", ["1", "2", "3", "4", "5"])
            operators = {"1": ">", "2": "<", "3": ">=", "4": "<="}

            if choice in operators:
                value = ask_float("Enter value: ")
                constraints.append({
                    "criterion": cname,
                    "operator": operators[choice],
                    "value": value
                })

            else:
                min_v = ask_float("Minimum value: ")
                max_v = ask_float("Maximum value: ")

                if min_v > max_v:
                    print("Minimum was greater than maximum, so the two were swapped.")
                    min_v, max_v = max_v, min_v

                constraints.append({
                    "criterion": cname,
                    "operator": "between",
                    "min": min_v,
                    "max": max_v
                })

        if not ask_yes_no("\nAdd another constraint? (y/n): "):
            break

    return constraints


def run_and_display(data):
    """Run the engine and print the result. Returns True if it ran successfully."""
    try:
        result = run_engine(data)
    except (ValueError, NotImplementedError, KeyError, TypeError) as e:
        print(f"Error: {e}")
        return False

    display_results(result)
    return True


def display_results(result):

    print("\n=== Surviving Options ===")
    for option in result["surviving"]:
        print("-", option.name)

    if not result["surviving"]:
        print("\nNo options satisfy the constraints.")
        return

    print("\n=== Ranking ===")

    for item in result["ranked"]:
        name = item["name"]
        score = item["final_score"]

        print(f"\nRank {item['rank']} - {name} (Score: {score:.6f})")

        print("\nCriterion                 Value     Utility     Weight     Contribution")
        print("-----------------------------------------------------------------------")

        for row in item["breakdown"]:

            value = row.raw_value
            if isinstance(value, bool):
                value = str(value)
            elif isinstance(value, float) and value.is_integer():
                value = int(value)

            print(
                f"{row.criterion:<26}"
                f"{str(value):<10}"
                f"{row.utility:<12.3f}"
                f"{row.weight:<11.3f}"
                f"{row.contribution:<12.3f}"
            )

    print("\nDecision analysis complete.")
