# Decision Companion Engine

[![tests](https://github.com/kenzsalih/Decision_Engine/actions/workflows/tests.yml/badge.svg)](https://github.com/kenzsalih/Decision_Engine/actions/workflows/tests.yml)

A deterministic, explainable decision engine written in Python. Compare several options across several criteria, drop the ones that break your hard limits, and get a ranked result that shows exactly how every score was calculated.

**[▶ Try the live demo](https://kenzsalih.github.io/Decision_Engine/web/)** (runs the same Python engine in your browser, nothing to install)

[![Ranked results in the web demo: DigitalOcean first with 0.700, each score split into coloured contributions per criterion](docs/screenshot.png)](https://kenzsalih.github.io/Decision_Engine/web/)

### Highlights

- **Deterministic weighted-sum model.** No randomness and no AI in the scoring: the same input always gives the same output.
- **Hard limits before scoring.** Options that break a limit are removed first, and normalization only uses the options that remain.
- **Fully explainable.** Every score is broken down per criterion: raw value, normalized value, weight and contribution.
- **CLI first, web demo as an extra.** `python main.py` is the main tool; the [web demo](https://kenzsalih.github.io/Decision_Engine/web/) runs the exact same engine through Pyodide.
- **Save and reuse decisions.** Decisions are saved as JSON files that work in both the CLI and the web demo.
- **Tested.** 51 automated tests, run on every push with Python 3.11 and 3.13.

### Quick start

```bash
git clone https://github.com/kenzsalih/Decision_Engine
cd Decision_Engine
python main.py
```

No packages are needed to run it. Details are in the [Installation Guide](#installation-guide) and [How to Run](#how-to-run) below.

---

## Why?

In real life, most decisions depend on multiple factors.  
We usually compare things informally. This engine brings structure to that process using a deterministic weighted scoring approach.

No randomness. No hidden logic.

Same input → same output. Always.

---

## Core Scoring Model

The engine uses a deterministic weighted-sum model:

Score = Σ (wᵢ × uᵢ)

Where:
- wᵢ = normalized weight of criterion
- uᵢ = normalized utility value (0–1)

Boolean criteria are mapped directly to utility values:
True → 1
False → 0

Weights are internally normalized before scoring.  
Utilities are computed using min-max normalization (benefit or cost).

---

## Engine Flow

validator → input_parser → constraint_filter → normalization → scoring → ranking

Step-by-step:

1. Validate raw JSON input.
2. Convert input to internal dataclass models.
3. Apply constraint filtering (user-defined constraints).
4. Normalize surviving options.
5. Compute weighted scores.
6. Rank using dense ranking method.

---

## Main Design Decisions

- Fully deterministic engine (no AI in scoring core).
- Hard constraints eliminate options before normalization (AND logic, any criterion can carry constraints).
- Constraint comparisons use a float tolerance of 1e-6.
- Required criteria are excluded from scoring.
- Normalization computed only on surviving options.
- Numeric criteria support benefit and cost modes.
- Boolean criteria mapped to 0 / 1.
- Fixed precision (6 decimals).
- Dense ranking method.
- Tie tolerance = 1e-6.
- Lexicographic secondary sorting (case-insensitive).
- Full explainability via UtilityBreakdown (per-criterion value, utility, weight and contribution), printed as a table by the CLI.

---

## Assumptions

- Input must follow the defined JSON schema.
- No cross-criterion conditional logic.
- Either all non-required criteria define weights or none.
- If none define weights → equal weights.
- Zero and negative weights are invalid.
- Supported criterion types: numeric and boolean (categorical is planned, not yet supported).
- Option names and criterion names must be unique.
- Required criteria act only as hard filters.

---

## Current Status

Completed:

- Folder structure
- Dataclass models
- Validation layer
- Hard constraint filtering
- Normalization layer
- Weighted scoring layer
- Dense ranking layer
- Full explainability breakdown
- Unit tests for each layer
- Full pipeline integration tests
- Interactive CLI with JSON import/export
- Web demo (Pyodide) with saved decisions and JSON import/export
- Automated tests on every push (GitHub Actions)

Core deterministic engine is now complete and stable.

---

## Installation Guide

### Prerequisites

- Python 3.11 or higher
- Git (for cloning the repository)

### Steps

1. **Clone the repository**

   ```bash
   git clone https://github.com/kenzsalih/Decision_Engine
   cd Decision_Engine
   ```

2. **Verify Python installation**

   ```bash
   python --version
   ```

   Ensure you have Python 3.11 or higher installed.

3. **No external dependencies required**

   The engine and CLI use only the Python standard library. Running the test suite needs `pytest`:

   ```bash
   pip install pytest
   ```

4. **Verify installation**

   Run the test suite to ensure everything is working correctly:

   ```bash
   python -m pytest tests/
   ```

   Or simply run the main program:

   ```bash
   python main.py
   ```

You are now ready to use the Decision Companion Engine.

---

## How to Run

Run in command line:

python main.py

You will see two modes:

1. Run cloud provider example  
   Loads the predefined cloud provider dataset and allows selecting which criteria to use, optional weights, whether to keep the example's built-in constraints, and extra constraints.

2. Create your own decision  
   The CLI asks for:
   - decision topic
   - options
   - criteria (numeric or boolean)
   - goal type for numeric criteria (benefit / cost)
   - optional weights
   - values for each option
   - optional constraints

3. Load a decision from a JSON file  
   Asks for a file path (quotes from Windows "Copy as path" are fine) and runs the engine on it. Works with files saved by the CLI, files exported from the web demo, and `sample_inputs/cloud_provider_selection.json`.

The CLI converts the inputs into the same JSON structure expected by the engine and runs the full pipeline.

After modes 1 and 2 show their results, the CLI offers to **save the decision to a JSON file** (default name based on the topic, e.g. `choosing-a-cloud-provider.json`; it asks before overwriting). The file uses the engine's input format, so it can be loaded again with mode 3 or imported into the web demo, and the other way round.

---

## Web Demo (optional extra)

The CLI is the main way to use the project. The `web/` folder adds a small website so anyone can see the engine work without installing Python.

- It runs the **same Python engine** (`engine/*.py`) in the browser using [Pyodide](https://pyodide.org). The engine logic is not rewritten in JavaScript, so results match the CLI exactly.
- `web/bridge.py` calls `run_engine()` and converts the result to JSON for the page. It also explains why each eliminated option was removed.
- The page lets you load the cloud provider example (with or without its limits) or build your own decision, and shows the ranking, a contribution bar per option, the full calculation table, and the exact JSON sent to the engine.

### Saved decisions, export and import

- **Save decision** keeps the current decision in the browser's local storage, so it is still there after closing the tab. **My saved decisions** lists them with Open, Export and Delete. Once a saved decision is open, **Save changes** updates it and **Save as new** makes a copy.
- Saved decisions stay in that one browser on that one device; there are no accounts or servers.
- **Export JSON** downloads the current decision as a file, and **Import JSON** loads one back. Files use the engine's own input format (the same structure as `sample_inputs/cloud_provider_selection.json`), so you can also import the sample file directly. Use export/import to back up a decision or move it to another device.

### Run it locally

From the project root:

```bash
python -m http.server 8000
```

Then open http://localhost:8000/web/ (opening `index.html` directly from disk will not work, because the browser has to fetch the engine files).

### Publish it on GitHub Pages

1. Push the repository to GitHub.
2. In the repository, go to **Settings → Pages**.
3. Under **Build and deployment**, choose **Deploy from a branch**, pick `main` and the `/ (root)` folder, and save.
4. After a minute the demo is live at `https://kenzsalih.github.io/Decision_Engine/web/`.

The first visit downloads Pyodide (about 10 MB), so it takes a few seconds to load; later visits are cached.

---

## Future Enhancements

If I had more time to continue working on this project, there are several things I would like to improve or add.

### Improving Usability

- **Web Interface**  
  A browser demo now exists in `web/` (see *Web Demo* above). A fuller web app could add saved decisions, sharing links and user accounts.

- **Mobile Version**  
  Another useful improvement would be a mobile version. Having the ability to use the decision engine on a phone could be helpful when making quick decisions on the go.

### Additional Features

- **Data Visualization**  
  The web demo shows a contribution bar for each option. Radar charts or heatmaps comparing all options across all criteria would make the comparison even easier to read.

- **Decision History and Templates**  
  The web demo can now save decisions in the browser and export/import them as JSON. The CLI loads and saves the same JSON files. A next step would be syncing history across devices, which needs accounts and a server.
  
- **Export Options**  
  Another improvement would be adding export functionality. For example, generating a PDF report or exporting the results to Excel would make it easier to share the results with others or include them in reports.

- **AI-Assisted Suggestions**  
  While the core scoring engine should remain deterministic, a lightweight AI assistant could help by suggesting possible criteria for a given decision type or highlighting unusual weight distributions.