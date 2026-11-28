# Build Process Log

---

## Date: 2026-02-23

### What I worked on today

Today I focused on understanding how I want the decision engine to actually work internally before coding.



---

### Important Decisions Made

- I will use a weighted-sum model.
- No machine learning inside scoring core.
- The engine must be fully deterministic.
- Hard constraints must eliminate options before normalization and scoring.
- Normalization must only consider surviving options.
- If max == min in normalization, utility will be set to 1.
- Dense ranking method will be used.
- Tie tolerance will be 1e-6.
- Output precision fixed to 6 decimal places.

---

## Date: 2026-02-24

Goal:

- Create proper folder structure
- Implement dataclasses
- Implement validation logic
- Implement hard constraint filtering
- Make sure determinism is preserved


---

### 1. Project Structure

I created the layered structure exactly as designed:

- validator
- constraint_filter
- normalization (empty for now)
- scoring (empty for now)
- ranking (empty for now)
- explanation (empty for now)
- orchestrator (planned)



---

### 2. Dataclass Models

I implemented:

- Criterion
- Option
- UtilityBreakdown

Important decision:
No logic inside these models. They only hold data.

I did this because:

- Easier testing
- Cleaner architecture
- Keeps computation inside engine layers


---

### 3. Validator Layer


What I implemented:

- Check if "criteria" and "options" exist
- Ensure they are not empty
- Validate allowed criterion types (numeric, categorical, boolean)
- Enforce weight rules:
  - Either all non-required criteria define weight
  - Or none define weight
  - Partial weight configuration is rejected
  - Zero weights are rejected

Why I enforced this strictly:

Partial weights can silently bias scoring and create undefined normalization behavior. I want the engine to fail fast instead of behaving unpredictably.

Validation happens before constraint filtering. I wanted structural correctness guaranteed before any decision logic runs.


---

### 4. Hard Constraint Filtering

I implemented simple AND-based constraint filtering.

Rules:

- Constraints evaluated using raw values
- Applied before normalization
- If an option fails any constraint → eliminated
- Constraints do NOT influence normalization bounds

This ensures constraints act as strict eligibility filters, not weighted preferences.

I kept operators simple for now (>=, <=, ==). Can expand later if needed.


---

### 5. Determinism Principles Applied

Even though scoring is not implemented yet, I made sure:

- No randomness anywhere
- No external calls
- Execution order is fixed

The idea is: identical input should always produce identical output.


---

### After Day 2

Now the project has:

- Proper structure
- Clear data models
- Strong validation rules
- Working constraint filtering

## Date: 2026-02-25

I stress-tested the validator using multiple intentionally broken JSON files.

Found gaps in:
- Missing criterion value detection
- Type enforcement
- Error handling (raw traceback exposure)

Updated the validator to:
- Strictly enforce value presence
- Enforce numeric/boolean/categorical types
- Fail fast with clean CLI error messages

This ensures downstream modules (constraint filtering, normalization, scoring) only receive structurally valid input.


## Date 2026-02-26

Implement hard constraint elimination before normalization and scoring.

### Core Design Rules

- Only `required: true` criteria act as hard filters.
- Required criteria:
  - Cannot have `weight`
  - Are excluded from scoring
- Constraints use operator/value pairs:
  - `>=`
  - `<=`
  - `>`
  - `<`
  - `==`
- AND logic is applied:
  - Within a single criterion (multiple constraints)
  - Across all required criteria
- Float tolerance introduced:
  - `EPSILON = 1e-6`
  - Prevents rejection due to minor floating-point precision issues.

---

### Edge Cases Tested

- All options survive.
- Partial elimination.
- All options eliminated.
- Float boundary behavior (tolerance validation).
- Boolean equality constraints.
- Weight policy enforcement.

## Date 2026-02-26 (09:31 pm)

Completed normalization layer.

- Implemented deterministic normalization
- Added benefit and cost handling
- Enforced constraint-first rule (normalize only after filtering)

Testing:

- Unit tests for normalization logic
- Integration tests to verify:
  - Benefit normalization
  - Cost normalization
  - Constraint interaction
- Ensured filtering happens before normalization


---

## Date: 2026-03-02 

Cleaning up architecture before moving to scoring.

### Problem Identified

Even though I had defined dataclasses earlier, most of the engine was still operating directly on raw dictionaries.  
That was not aligned with the layered architecture I originally designed.

There was also a schema inconsistency:
- Validator expected `"benefit": true/false`
- Normalization expected `"goal": "benefit" | "cost"`

This needed to be standardized before continuing.

---

### What I changed

1. Standardized numeric criteria to use: "goal": "benefit" | "cost"
2. Introduced `input_parser.py`:
- Converts JSON into `Criterion` and `Option` objects.
- After validation, raw dicts are no longer used internally.

3. Updated:
- constraint_filter
- normalization
- engine (orchestrator)

to use dataclass attribute access instead of dict indexing.

4. Fixed return contract:
- Engine now always returns a structured dictionary.
- Removed mixed return types (`[]` vs dict).

---

This updating  was done  to avoid confusion and more errors while implementing the next steps.

---

## Date: 2026-03-03 (10:55 pm)

Implemented scoring and ranking

### Steps done:

1. Implemented scoring layer.
2. Normalized weights internally.
3. Added UtilityBreakdown for full explainability.
4. Implemented dense ranking logic.
6. Added lexicographic ordering for deterministic results.
7. Wrote integration tests.

After this, the core engine is complete.

---

## Date: 2026-03-04 (08:45 pm)

Interactive CLI Interface

### Changes made:
- Created cli_interface.py to handle user interaction.
- Refactored main.py to only start the CLI.
- Added two CLI modes:
  - run predefined example (cloud provider selection)
  - create a custom decision interactively.

The CLI collects input and converts it into the same JSON structure expected by the engine.

### Important design decision:
The engine pipeline was **not modified**.  
The CLI only prepares input and calls `run_engine()`.

This keeps the architecture clean and the scoring logic isolated from the interface.

---

## Date : 2026-03-05 (03:30 pm)

Improved the constraint filtering and CLI behaviour.

### Changes made:
- Fixed constraint filtering logic so criteria constraints are applied correctly.
- Fixed CLI display bug where ranking tables were not printing correctly.
- Added proper handling for cases where all options get filtered by constraints.
- Improved explanation table output for scoring breakdown.

### Testing done:
- Normal decision scenario
- Equal-value normalization case
- Constraint removing all options
- Tie score scenario

All tests produced expected results.  

---
---

## Date: 2026-11-28

Review pass: aligned the code with the documentation and hardened the CLI.

### Changes made:
- Constraint filter now actually uses the documented float tolerance (`EPSILON = 1e-6`).
- Clarified the constraint rule: any criterion (required or not) can carry constraints; required criteria are additionally excluded from scoring.
- Validator now checks top-level constraints (from the CLI): the criterion must exist, the operator must suit the criterion type, values must be numeric/boolean, and `between` needs `min <= max`.
- Validator rejects negative weights, non-numeric weights and duplicate option names.
- Categorical criteria are rejected with a clear "not supported yet" message instead of failing later in normalization.
- CLI re-prompts on invalid input instead of crashing, handles Ctrl+C cleanly, and lets the cloud example keep its built-in constraints.
- Removed the empty `explanation.py` and `orchestrator.py` placeholders; the architecture diagram now shows that explanation comes from `UtilityBreakdown`.
- Fixed the clone URL in the README and noted that tests need `pytest`.

---

## Date: 2026-11-28 (web demo)

Added a browser demo as an optional extra; the CLI stays the main entry point.

### Design decisions:
- The website runs the existing Python engine in the browser through Pyodide instead of re-implementing it in JavaScript, so there is one tested source of truth.
- `web/bridge.py` only calls `run_engine()` and converts the output to JSON (plus a human-readable reason for each eliminated option). The engine itself was not changed.
- Fully static (HTML/CSS/JS), so it can be hosted for free on GitHub Pages with no server.
- Limits from the page are sent as top-level constraints, exactly like the CLI.

### Testing done:
- Cloud example scores in the browser match the CLI engine exactly (DigitalOcean 0.700000, AWS 0.589324, GCP 0.580000, Azure 0.354887).
- Example with limits removes GCP, Azure and DigitalOcean with correct reasons.
- Invalid input (empty value, between with min > max) shows the validator's message.
- Checked layout at phone width and in light and dark mode.

---

## Date: 2026-11-28 (decision history)

Added saved decisions and JSON export/import to the web demo.

### Design decisions:
- History is stored in the browser's local storage, so the site stays fully static and free to host. The trade-off is that saved decisions belong to one browser on one device.
- Saved entries and exported files use the engine's JSON input format, not the page's internal state. One loader turns that format back into the form, so examples, saved decisions and imported files all go through the same code.
- Imported files are checked before anything changes (valid JSON, criteria/options lists, supported types, at most 8 criteria); a bad file leaves the current decision untouched.
- Deleting asks for confirmation, since it cannot be undone.

### Testing done:
- Save, save changes, save as new, open and delete; saved decisions survive a page reload.
- Exported file includes topic and limits, and importing it back restores the same decision and result.
- The repository's sample input file imports directly.
- Invalid JSON, a non-object file and a categorical criterion are rejected with clear messages.

---

## Date: 2026-11-28 (CLI import/export)

Added JSON import and export to the CLI, using the same file format as the web demo.

### Changes made:
- New menu option 3: load a decision from a JSON file and run it.
- After a cloud-example or custom run, the CLI offers to save the decision as JSON (default name from the topic, asks before overwriting, creates missing folders).
- Whole numbers typed in the CLI are kept as integers, so saved files read `1000` instead of `1000.0`.

### Bug found and fixed:
- `input_parser` reused the input's constraint list instead of copying it, and the engine appends top-level constraints to that list. So `run_engine()` changed the caller's dict, and saving after a run would have written limits twice. The parser now makes a copy; a test checks `run_engine()` leaves its input unchanged.

### Testing done:
- Unit tests for save/load round trip, missing folders, bad JSON, non-object files, missing files, UTF-8 BOM files (Windows editors), quoted paths and default file names.
- Ran the CLI end to end: create → save → load with mode 3; missing file; overwrite prompt.
- A file exported by the CLI imports into the web demo with the same result, and a web-demo export loads in the CLI.

---

## Date: 2026-11-28 (portfolio polish)

Prepared the project for the portfolio after the web demo went live on GitHub Pages.

### Changes made:
- README now opens with the live demo link, a screenshot of the results and a tests badge, followed by highlights and a quick start.
- Added a GitHub Actions workflow that runs the test suite on every push (Python 3.11 and 3.13). The first run used 3.9, which failed to install because it is end-of-life and no longer offered on GitHub's runners.
- The JSON fixtures in `tests/validation_tests` and `tests/constraint_filtering_tests` were not used by any test; they now run through the full engine in `tests/test_json_fixtures.py`.
- Fixed a web demo bug: the "Save as new" button showed even when no saved decision was open, because the button's CSS overrode the `hidden` attribute.

### Testing done:
- Ran the live site: engine loads; scores match the CLI; limits, error messages, save/reload and export/import work; layout checked at phone width.
- 51 tests pass locally.
