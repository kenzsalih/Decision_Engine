/*
 * Decision Companion Engine - web demo.
 *
 * The page only collects input and draws results. All decision logic runs in
 * the project's own Python engine (../engine/*.py), loaded into the browser
 * with Pyodide and called through web/bridge.py.
 */

"use strict";

const ENGINE_FILES = [
  "engine/engine.py",
  "engine/validator.py",
  "engine/input_parser.py",
  "engine/constraint_filter.py",
  "engine/normalization.py",
  "engine/scoring.py",
  "engine/ranking.py",
  "models/dataclasses.py",
];
const SAMPLE_URL = "../sample_inputs/cloud_provider_selection.json";
const MAX_CRITERIA = 8; // one colour slot per criterion, never recycled

const state = { topic: "", useWeights: false, criteria: [], options: [] };
let nextId = 1;
let bridge = null;
let runTimer = null;

const $ = (sel) => document.querySelector(sel);
const els = {
  topic: $("#topic"),
  useWeights: $("#use-weights"),
  criteria: $("#criteria"),
  values: $("#values"),
  addCriterion: $("#add-criterion"),
  addOption: $("#add-option"),
  json: $("#json-out"),
  results: $("#results"),
  status: $("#engine-status"),
  tooltip: $("#tooltip"),
};

// ---------------------------------------------------------------- helpers

function esc(value) {
  return String(value ?? "")
    .replace(/&/g, "&amp;")
    .replace(/</g, "&lt;")
    .replace(/>/g, "&gt;")
    .replace(/"/g, "&quot;");
}

function freeSlot() {
  const used = new Set(state.criteria.map((c) => c.slot));
  for (let i = 1; i <= MAX_CRITERIA; i++) if (!used.has(i)) return i;
  return null;
}

function makeCriterion(fields = {}) {
  return {
    id: nextId++,
    slot: freeSlot(),
    name: "",
    type: "numeric",
    goal: "benefit",
    weight: "",
    filterOnly: false,
    op: "",
    value: "",
    min: "",
    max: "",
    ...fields,
  };
}

function makeOption(name = "") {
  return { id: nextId++, name, values: {} };
}

function toNumber(raw) {
  if (raw === "" || raw === null || raw === undefined) return null;
  const n = Number(raw);
  return Number.isFinite(n) ? n : null;
}

function fmt(n, digits = 3) {
  return Number(n).toFixed(digits);
}

function fmtRaw(v) {
  if (typeof v === "boolean") return v ? "Yes" : "No";
  return String(v);
}

// ---------------------------------------------------------------- payload

function buildPayload() {
  const criteria = state.criteria.map((c) => {
    const out = { name: c.name.trim(), type: c.type, required: c.filterOnly };
    if (c.type === "numeric") out.goal = c.goal;
    if (state.useWeights && !c.filterOnly) {
      const w = toNumber(c.weight);
      out.weight = w === null ? String(c.weight) : w;
    }
    return out;
  });

  const options = state.options.map((o) => {
    const values = {};
    for (const c of state.criteria) {
      const raw = o.values[c.id];
      values[c.name.trim()] = c.type === "boolean" ? Boolean(raw) : toNumber(raw);
    }
    return { name: o.name.trim(), values };
  });

  const constraints = [];
  for (const c of state.criteria) {
    if (!c.op) continue;
    const criterion = c.name.trim();
    if (c.type === "boolean") {
      constraints.push({ criterion, operator: "==", value: c.op === "true" });
    } else if (c.op === "between") {
      constraints.push({ criterion, operator: "between", min: toNumber(c.min), max: toNumber(c.max) });
    } else {
      constraints.push({ criterion, operator: c.op, value: toNumber(c.value) });
    }
  }

  const payload = { criteria, options, constraints };
  if (state.topic.trim()) payload.topic = state.topic.trim();
  return payload;
}

function precheck() {
  if (state.criteria.some((c) => !c.name.trim())) return "Every criterion needs a name.";
  if (state.options.some((o) => !o.name.trim())) return "Every option needs a name.";
  return null;
}

// ---------------------------------------------------------------- builder UI

function criterionCard(c) {
  const numeric = c.type === "numeric";
  const weightDisabled = !state.useWeights || c.filterOnly;

  const goal = numeric
    ? `<select data-field="goal" aria-label="Goal">
         <option value="benefit" ${c.goal === "benefit" ? "selected" : ""}>Higher is better</option>
         <option value="cost" ${c.goal === "cost" ? "selected" : ""}>Lower is better</option>
       </select>`
    : `<select disabled aria-label="Goal"><option>Yes is better</option></select>`;

  const limitOptions = numeric
    ? [["", "No limit"], [">=", "At least"], ["<=", "At most"], [">", "More than"], ["<", "Less than"], ["between", "Between"]]
    : [["", "No limit"], ["true", "Must be yes"], ["false", "Must be no"]];

  const limitSelect = `<select data-field="op" aria-label="Limit">${limitOptions
    .map(([v, label]) => `<option value="${v}" ${c.op === v ? "selected" : ""}>${label}</option>`)
    .join("")}</select>`;

  const limitFields = !numeric ? [] : c.op === "between"
    ? [["min", "Min"], ["max", "Max"]]
    : [["value", "Value"]];
  const limitInputs = limitFields
    .map(([field, label]) => `
      <label class="field"><span>${label}</span>
        <input type="number" step="any" data-field="${field}" value="${esc(c[field])}"
               placeholder="${c.op ? "" : "—"}" ${c.op ? "" : "disabled"}>
      </label>`)
    .join("");

  return `
    <div class="crit" style="--c: var(--s${c.slot})" data-id="${c.id}">
      <div class="crit-top">
        <span class="swatch" aria-hidden="true"></span>
        <input type="text" data-field="name" value="${esc(c.name)}" placeholder="Criterion name" aria-label="Criterion name">
        <button type="button" class="icon-btn" data-action="remove" aria-label="Remove criterion">×</button>
      </div>
      <div class="crit-row">
        <label class="field"><span>Type</span>
          <select data-field="type">
            <option value="numeric" ${numeric ? "selected" : ""}>Number</option>
            <option value="boolean" ${numeric ? "" : "selected"}>Yes / No</option>
          </select>
        </label>
        <label class="field"><span>Goal</span>${goal}</label>
      </div>
      <div class="crit-row">
        <label class="field"><span>Weight</span>
          <input type="number" step="any" min="0" data-field="weight" value="${esc(c.weight)}"
                 placeholder="${weightDisabled ? (c.filterOnly ? "not scored" : "equal") : "e.g. 0.3"}"
                 ${weightDisabled ? "disabled" : ""}>
        </label>
        <label class="toggle" style="align-self:end; padding-bottom:8px">
          <input type="checkbox" data-field="filterOnly" ${c.filterOnly ? "checked" : ""}>
          <span>Filter only</span>
        </label>
      </div>
      <div class="crit-row ${numeric ? "three" : ""}">
        <label class="field"><span>Limit</span>${limitSelect}</label>
        ${limitInputs}
      </div>
    </div>`;
}

function renderCriteria() {
  els.criteria.innerHTML = state.criteria.map(criterionCard).join("");
  els.useWeights.checked = state.useWeights;
  els.addCriterion.disabled = state.criteria.length >= MAX_CRITERIA;
  els.addCriterion.textContent = state.criteria.length >= MAX_CRITERIA
    ? `Maximum of ${MAX_CRITERIA} criteria`
    : "+ Add criterion";
}

function renderValues() {
  const head = `<thead><tr><th>Option</th>${state.criteria
    .map((c) => {
      const hint = c.type === "boolean" ? "yes / no" : c.goal === "cost" ? "lower is better" : "higher is better";
      return `<th><span class="swatch" style="--c: var(--s${c.slot})"></span>${esc(c.name || "(unnamed)")}
              <div class="tag" style="font-weight:400;color:var(--text-3)">${hint}</div></th>`;
    })
    .join("")}</tr></thead>`;

  const rows = state.options
    .map((o) => {
      const cells = state.criteria
        .map((c) => {
          const v = o.values[c.id];
          if (c.type === "boolean") {
            return `<td class="center"><input type="checkbox" data-opt="${o.id}" data-crit="${c.id}"
                     ${v ? "checked" : ""} aria-label="${esc(c.name)} for ${esc(o.name)}"></td>`;
          }
          return `<td><input type="number" step="any" data-opt="${o.id}" data-crit="${c.id}"
                   value="${esc(v ?? "")}" aria-label="${esc(c.name)} for ${esc(o.name)}"></td>`;
        })
        .join("");
      return `<tr>
        <td class="name-cell"><div>
          <input type="text" data-opt="${o.id}" data-field="name" value="${esc(o.name)}" placeholder="Option name" aria-label="Option name">
          <button type="button" class="icon-btn" data-remove-opt="${o.id}" aria-label="Remove option">×</button>
        </div></td>${cells}</tr>`;
    })
    .join("");

  els.values.innerHTML = head + `<tbody>${rows}</tbody>`;
}

function renderBuilder() {
  els.topic.value = state.topic;
  renderCriteria();
  renderValues();
  schedule();
}

// ---------------------------------------------------------------- builder events

els.topic.addEventListener("input", () => {
  state.topic = els.topic.value;
  schedule();
});

els.useWeights.addEventListener("change", () => {
  state.useWeights = els.useWeights.checked;
  renderCriteria();
  schedule();
});

const STRUCTURAL = new Set(["type", "op", "filterOnly"]);

function onCriterionEdit(e) {
  const card = e.target.closest(".crit");
  const field = e.target.dataset.field;
  if (!card || !field) return;
  const c = state.criteria.find((x) => x.id === Number(card.dataset.id));

  if (field === "filterOnly") c.filterOnly = e.target.checked;
  else c[field] = e.target.value;

  if (field === "type") {
    c.op = "";
    c.value = c.min = c.max = "";
    for (const o of state.options) o.values[c.id] = c.type === "boolean" ? false : "";
  }

  if (STRUCTURAL.has(field)) renderCriteria();
  if (field === "name" || field === "type" || field === "goal") renderValues();
  schedule();
}

els.criteria.addEventListener("input", onCriterionEdit);
els.criteria.addEventListener("change", (e) => {
  if (e.target.tagName === "SELECT" || e.target.type === "checkbox") onCriterionEdit(e);
});
els.criteria.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-action='remove']");
  if (!btn) return;
  const id = Number(btn.closest(".crit").dataset.id);
  state.criteria = state.criteria.filter((c) => c.id !== id);
  for (const o of state.options) delete o.values[id];
  renderCriteria();
  renderValues();
  schedule();
});

els.addCriterion.addEventListener("click", () => {
  if (state.criteria.length >= MAX_CRITERIA) return;
  const c = makeCriterion({ name: `Criterion ${state.criteria.length + 1}` });
  state.criteria.push(c);
  for (const o of state.options) o.values[c.id] = "";
  renderCriteria();
  renderValues();
  schedule();
  els.criteria.querySelector(`[data-id="${c.id}"] input[data-field="name"]`)?.select();
});

function onValueEdit(e) {
  const t = e.target;
  if (!t.dataset.opt) return;
  const o = state.options.find((x) => x.id === Number(t.dataset.opt));
  if (t.dataset.field === "name") o.name = t.value;
  else o.values[Number(t.dataset.crit)] = t.type === "checkbox" ? t.checked : t.value;
  schedule();
}

els.values.addEventListener("input", onValueEdit);
els.values.addEventListener("change", (e) => {
  if (e.target.type === "checkbox") onValueEdit(e);
});
els.values.addEventListener("click", (e) => {
  const btn = e.target.closest("[data-remove-opt]");
  if (!btn) return;
  state.options = state.options.filter((o) => o.id !== Number(btn.dataset.removeOpt));
  renderValues();
  schedule();
});

els.addOption.addEventListener("click", () => {
  const o = makeOption(`Option ${String.fromCharCode(65 + (state.options.length % 26))}`);
  for (const c of state.criteria) o.values[c.id] = c.type === "boolean" ? false : "";
  state.options.push(o);
  renderValues();
  schedule();
  els.values.querySelector(`input[data-opt="${o.id}"][data-field="name"]`)?.select();
});

// ---------------------------------------------------------------- loading decisions

/*
 * Load a decision written in the engine's JSON format into the form.
 * Used by the examples, saved decisions and imported files, so the web page,
 * the saved history and the exported files all share one format with the CLI.
 * Returns a list of warnings (empty when everything was loaded).
 */
function loadDecision(data, { withLimits = true, topic } = {}) {
  const problem = checkDecisionShape(data);
  if (problem) throw new Error(problem);

  const warnings = [];
  nextId = 1;
  state.criteria = [];
  state.topic = topic ?? (typeof data.topic === "string" ? data.topic : "");
  const scoredRaw = data.criteria.filter((c) => !c.required);
  state.useWeights = scoredRaw.length > 0 && scoredRaw.every((c) => c.weight != null);

  for (const raw of data.criteria) {
    state.criteria.push(makeCriterion({
      name: String(raw.name ?? ""),
      type: raw.type,
      goal: raw.goal === "cost" ? "cost" : "benefit",
      weight: raw.weight != null ? String(raw.weight) : "",
      filterOnly: Boolean(raw.required),
    }));
  }

  if (withLimits) {
    const byName = new Map(state.criteria.map((c) => [c.name, c]));
    const limits = [];
    for (const raw of data.criteria) {
      for (const k of raw.constraints || []) limits.push([raw.name, k]);
    }
    for (const k of data.constraints || []) limits.push([k.criterion, k]);

    for (const [name, k] of limits) {
      const c = byName.get(name);
      if (!c || !k || typeof k !== "object") {
        warnings.push(`Skipped a limit on unknown criterion "${name}".`);
        continue;
      }
      if (c.op) warnings.push(`"${name}" has more than one limit; the web demo keeps only the last one.`);
      if (c.type === "boolean") {
        c.op = k.value ? "true" : "false";
      } else if (k.operator === "between") {
        Object.assign(c, { op: "between", min: textOf(k.min), max: textOf(k.max), value: "" });
      } else {
        Object.assign(c, { op: String(k.operator ?? ""), value: textOf(k.value), min: "", max: "" });
      }
    }
  }

  state.options = data.options.map((raw) => {
    const o = makeOption(String(raw.name ?? ""));
    const values = raw.values && typeof raw.values === "object" ? raw.values : {};
    for (const c of state.criteria) {
      const v = values[c.name];
      o.values[c.id] = c.type === "boolean" ? v === true : textOf(v);
    }
    return o;
  });

  renderBuilder();
  return warnings;
}

function textOf(v) {
  return v === null || v === undefined ? "" : String(v);
}

function checkDecisionShape(data) {
  if (!data || typeof data !== "object" || Array.isArray(data)) return "The file is not a decision (expected a JSON object).";
  if (!Array.isArray(data.criteria) || !Array.isArray(data.options)) return "The file needs 'criteria' and 'options' lists.";
  if (!data.criteria.length) return "The file has no criteria.";
  if (data.criteria.length > MAX_CRITERIA) return `The web demo supports up to ${MAX_CRITERIA} criteria; this file has ${data.criteria.length}.`;
  for (const c of data.criteria) {
    if (!c || typeof c !== "object") return "Each criterion must be an object.";
    if (c.type !== "numeric" && c.type !== "boolean") {
      return `Criterion "${c.name}" has type "${c.type}"; only numeric and boolean are supported.`;
    }
  }
  for (const o of data.options) {
    if (!o || typeof o !== "object") return "Each option must be an object.";
  }
  return null;
}

// ---------------------------------------------------------------- presets

async function loadExample(withLimits = false) {
  let data;
  try {
    const res = await fetch(SAMPLE_URL);
    if (!res.ok) throw new Error(res.status);
    data = await res.json();
  } catch {
    showError("Could not load the sample input. Serve the repository folder over HTTP (see the README) and open /web/.");
    return;
  }
  currentSavedId = null;
  loadDecision(data, {
    withLimits,
    topic: withLimits ? "Choosing a cloud provider (with limits)" : "Choosing a cloud provider",
  });
  renderHistory();
}

function loadBlank() {
  nextId = 1;
  currentSavedId = null;
  state.topic = "";
  state.useWeights = false;
  state.criteria = [];
  state.criteria.push(makeCriterion({ name: "Price", goal: "cost" }));
  state.criteria.push(makeCriterion({ name: "Quality", goal: "benefit" }));
  state.options = [makeOption("Option A"), makeOption("Option B")];
  for (const o of state.options) for (const c of state.criteria) o.values[c.id] = "";
  renderBuilder();
  renderHistory();
}

$("#load-example").addEventListener("click", () => loadExample(false));
$("#load-example-limits").addEventListener("click", () => loadExample(true));
$("#load-blank").addEventListener("click", loadBlank);

// ---------------------------------------------------------------- saved decisions (browser storage)

const STORAGE_KEY = "decision-companion.saved.v1";
let currentSavedId = null;

const store = {
  available: (() => {
    try {
      const k = "__dce_test__";
      localStorage.setItem(k, "1");
      localStorage.removeItem(k);
      return true;
    } catch {
      return false;
    }
  })(),
  read() {
    try {
      const list = JSON.parse(localStorage.getItem(STORAGE_KEY) || "[]");
      return Array.isArray(list) ? list.filter((x) => x && x.id && x.data) : [];
    } catch {
      return [];
    }
  },
  write(list) {
    try {
      localStorage.setItem(STORAGE_KEY, JSON.stringify(list));
      return true;
    } catch {
      return false;
    }
  },
};

const hx = {
  save: $("#save-decision"),
  saveNew: $("#save-new"),
  exportBtn: $("#export-decision"),
  importBtn: $("#import-decision"),
  importFile: $("#import-file"),
  flash: $("#history-flash"),
  panel: $("#history"),
  count: $("#history-count"),
  list: $("#history-list"),
};

let flashTimer = null;
function flash(message, kind = "ok") {
  hx.flash.textContent = message;
  hx.flash.dataset.kind = kind;
  clearTimeout(flashTimer);
  flashTimer = setTimeout(() => { hx.flash.textContent = ""; }, kind === "ok" ? 3000 : 7000);
}

function decisionName() {
  return state.topic.trim() || "Untitled decision";
}

function saveDecision(asNew = false) {
  if (!store.available) return flash("Saving isn't available in this browser (private mode or blocked storage).", "error");
  const list = store.read();
  const entry = {
    id: !asNew && currentSavedId ? currentSavedId : `d${Date.now().toString(36)}${Math.random().toString(36).slice(2, 6)}`,
    name: decisionName(),
    savedAt: new Date().toISOString(),
    data: { ...buildPayload(), topic: decisionName() },
  };
  const i = list.findIndex((x) => x.id === entry.id);
  if (i >= 0) list[i] = entry;
  else list.unshift(entry);
  if (!store.write(list)) return flash("Could not save: the browser's storage is full or blocked.", "error");
  const updated = i >= 0;
  currentSavedId = entry.id;
  renderHistory();
  flash(updated ? `Updated "${entry.name}".` : `Saved "${entry.name}".`);
}

function openSaved(id) {
  const entry = store.read().find((x) => x.id === id);
  if (!entry) return;
  try {
    const warnings = loadDecision(entry.data, { topic: entry.name });
    currentSavedId = id;
    renderHistory();
    flash(warnings.length ? `Opened "${entry.name}". ${warnings.join(" ")}` : `Opened "${entry.name}".`, warnings.length ? "warn" : "ok");
    document.querySelector("#try").scrollIntoView({ behavior: "smooth" });
  } catch (err) {
    flash(`Could not open "${entry.name}": ${err.message}`, "error");
  }
}

function deleteSaved(id) {
  const list = store.read();
  const entry = list.find((x) => x.id === id);
  if (!entry) return;
  if (!confirm(`Delete "${entry.name}" from this browser? This cannot be undone (export it first if you want a copy).`)) return;
  store.write(list.filter((x) => x.id !== id));
  if (currentSavedId === id) currentSavedId = null;
  renderHistory();
  flash(`Deleted "${entry.name}".`);
}

function formatDate(iso) {
  const d = new Date(iso);
  if (Number.isNaN(d.getTime())) return "";
  return d.toLocaleString(undefined, { dateStyle: "medium", timeStyle: "short" });
}

function renderHistory() {
  hx.save.textContent = currentSavedId ? "Save changes" : "Save decision";
  hx.saveNew.hidden = !currentSavedId;
  hx.save.disabled = !store.available;

  const list = store.read();
  hx.count.textContent = String(list.length);

  if (!store.available) {
    hx.list.innerHTML = `<p class="hint">Saving isn't available in this browser (private mode or blocked storage). You can still export and import files.</p>`;
    return;
  }
  if (!list.length) {
    hx.list.innerHTML = `<p class="hint">No saved decisions yet. Click <strong>Save decision</strong> to keep the current one in this browser.</p>`;
    return;
  }

  hx.list.innerHTML = `<ul class="saved">${list
    .map((x) => {
      const nOpt = Array.isArray(x.data.options) ? x.data.options.length : 0;
      const nCrit = Array.isArray(x.data.criteria) ? x.data.criteria.length : 0;
      return `<li class="${x.id === currentSavedId ? "current" : ""}">
        <div class="saved-main">
          <strong>${esc(x.name)}</strong>${x.id === currentSavedId ? ` <span class="tag">open now</span>` : ""}
          <span class="saved-meta">${nOpt} option${nOpt === 1 ? "" : "s"} · ${nCrit} criteri${nCrit === 1 ? "on" : "a"} · saved ${esc(formatDate(x.savedAt))}</span>
        </div>
        <div class="saved-actions">
          <button type="button" class="btn btn-sm" data-open="${esc(x.id)}">Open</button>
          <button type="button" class="btn btn-sm" data-export="${esc(x.id)}">Export</button>
          <button type="button" class="btn btn-sm btn-danger" data-delete="${esc(x.id)}">Delete</button>
        </div>
      </li>`;
    })
    .join("")}</ul>`;
}

hx.list.addEventListener("click", (e) => {
  const t = e.target.closest("button");
  if (!t) return;
  if (t.dataset.open) openSaved(t.dataset.open);
  else if (t.dataset.delete) deleteSaved(t.dataset.delete);
  else if (t.dataset.export) {
    const entry = store.read().find((x) => x.id === t.dataset.export);
    if (entry) downloadJson({ ...entry.data, topic: entry.name }, entry.name);
  }
});

hx.save.addEventListener("click", () => saveDecision(false));
hx.saveNew.addEventListener("click", () => saveDecision(true));

// ---------------------------------------------------------------- export / import (JSON files)

function fileNameFor(name) {
  const slug = name.toLowerCase().replace(/[^a-z0-9]+/g, "-").replace(/^-+|-+$/g, "").slice(0, 60);
  return `${slug || "decision"}.json`;
}

function downloadJson(data, name) {
  const blob = new Blob([JSON.stringify(data, null, 2) + "\n"], { type: "application/json" });
  const url = URL.createObjectURL(blob);
  const a = document.createElement("a");
  a.href = url;
  a.download = fileNameFor(name);
  document.body.appendChild(a);
  a.click();
  a.remove();
  setTimeout(() => URL.revokeObjectURL(url), 1000);
  flash(`Exported ${a.download}.`);
}

hx.exportBtn.addEventListener("click", () => {
  downloadJson({ ...buildPayload(), topic: decisionName() }, decisionName());
});

hx.importBtn.addEventListener("click", () => hx.importFile.click());

hx.importFile.addEventListener("change", async () => {
  const file = hx.importFile.files[0];
  hx.importFile.value = "";
  if (!file) return;
  if (file.size > 1_000_000) return flash("That file is too large to be a decision (over 1 MB).", "error");
  try {
    const data = JSON.parse(await file.text());
    const fallback = file.name.replace(/\.json$/i, "").replace(/[-_]+/g, " ");
    const warnings = loadDecision(data, { topic: typeof data.topic === "string" && data.topic.trim() ? data.topic : fallback });
    currentSavedId = null;
    renderHistory();
    const base = `Imported "${decisionName()}". Click Save decision to keep it in this browser.`;
    flash(warnings.length ? `${base} ${warnings.join(" ")}` : base, warnings.length ? "warn" : "ok");
  } catch (err) {
    flash(`Could not import ${file.name}: ${err instanceof SyntaxError ? "it is not valid JSON." : err.message}`, "error");
  }
});

renderHistory();

// ---------------------------------------------------------------- running

function schedule() {
  els.json.textContent = JSON.stringify(buildPayload(), null, 2);
  clearTimeout(runTimer);
  runTimer = setTimeout(runNow, 200);
}

function runNow() {
  if (!bridge) return;
  const problem = precheck();
  if (problem) return showError(problem);
  const payload = buildPayload();
  let result;
  try {
    result = JSON.parse(bridge.run(JSON.stringify(payload)));
  } catch (err) {
    return showError(`Unexpected error: ${err.message || err}`);
  }
  if (!result.ok) return showError(result.error);
  renderResults(result);
}

function showError(message) {
  els.results.innerHTML = `<div class="error"><strong>The engine rejected this input.</strong><br>${esc(message)}</div>`;
}

// ---------------------------------------------------------------- results UI

function renderResults(result) {
  const slotByName = new Map(state.criteria.map((c) => [c.name.trim(), c.slot]));
  const scored = state.criteria.filter((c) => !c.filterOnly);
  const { ranked, eliminated, total } = result;
  const topic = state.topic.trim();

  const stats = `
    <div class="summary">
      <div class="stat"><b>${total}</b><span>options entered</span></div>
      <div class="stat"><b>${eliminated.length}</b><span>removed by limits</span></div>
      <div class="stat"><b>${ranked.length}</b><span>ranked</span></div>
    </div>`;

  let body = "";

  if (!ranked.length) {
    body = `<div class="empty">No option meets every limit. Loosen a limit to see a ranking.</div>`;
  } else {
    const top = ranked.filter((r) => r.rank === 1);
    const best = top[0];
    const lead = [...best.breakdown].sort((a, b) => b.contribution - a.contribution)[0];
    const winnerNames = top.map((r) => `<strong>${esc(r.name)}</strong>`).join(" and ");
    const tieNote = top.length > 1 ? " (tied)" : "";
    body += `
      <div class="winner">
        <div>${topic ? `${esc(topic)}: ` : ""}${winnerNames} ${top.length > 1 ? "rank" : "ranks"} first${tieNote}
          with a score of <strong>${fmt(best.final_score)}</strong> out of 1.</div>
        ${lead && ranked.length > 1 ? `<p>Biggest contributor for ${esc(best.name)}: <strong>${esc(lead.criterion)}</strong>
          (${fmt(lead.contribution)} of its score).</p>` : ""}
        ${ranked.length === 1 ? `<p>Only one option is left after filtering, so it gets full marks on every criterion.</p>` : ""}
      </div>`;

    body += `<ul class="legend" aria-label="Criteria colours">${scored
      .map((c) => `<li><span class="swatch" style="--c: var(--s${c.slot})"></span>${esc(c.name)}</li>`)
      .join("")}</ul>`;

    const rankCounts = ranked.reduce((m, r) => m.set(r.rank, (m.get(r.rank) || 0) + 1), new Map());

    body += `<div class="cards">${ranked
      .map((r) => {
        const segs = r.breakdown
          .filter((b) => b.contribution > 0)
          .map((b) => `<div class="seg" style="width:${(b.contribution * 100).toFixed(4)}%; --c: var(--s${slotByName.get(b.criterion)})"
                 data-tip="${esc(JSON.stringify(b))}"></div>`)
          .join("");
        const rows = r.breakdown
          .map((b) => `<tr>
              <td><span class="swatch" style="--c: var(--s${slotByName.get(b.criterion)})"></span>${esc(b.criterion)}</td>
              <td>${esc(fmtRaw(b.raw_value))}</td>
              <td>${fmt(b.utility)}</td>
              <td>${fmt(b.weight)}</td>
              <td>${fmt(b.contribution)}</td></tr>`)
          .join("");
        return `
          <article class="card ${r.rank === 1 ? "top" : ""}">
            <div class="card-head">
              <span class="rank" aria-label="Rank ${r.rank}">#${r.rank}</span>
              <span class="card-name">${esc(r.name)}</span>
              ${rankCounts.get(r.rank) > 1 ? `<span class="tie">tied</span>` : ""}
              <span class="card-score">${fmt(r.final_score, 6)} <small>/ 1</small></span>
            </div>
            <div class="bar" role="img" aria-label="Score ${fmt(r.final_score)} made of ${r.breakdown
              .map((b) => `${b.criterion} ${fmt(b.contribution)}`)
              .join(", ")}">${segs}</div>
            <div class="scale"><span>0</span><span>1 (best possible)</span></div>
            <details>
              <summary>Show the calculation</summary>
              <div class="breakdown-scroll">
                <table class="breakdown">
                  <thead><tr><th>Criterion</th><th>Value</th><th>Normalized (0–1)</th><th>Weight</th><th>Contribution</th></tr></thead>
                  <tbody>${rows}</tbody>
                  <tfoot><tr><td>Total score</td><td></td><td></td><td></td><td>${fmt(r.final_score, 6)}</td></tr></tfoot>
                </table>
              </div>
            </details>
          </article>`;
      })
      .join("")}</div>`;
  }

  if (eliminated.length) {
    body += `
      <div class="eliminated">
        <h3>Removed by limits</h3>
        <ul>${eliminated
          .map((e) => `<li><strong>${esc(e.name)}</strong> <span class="why">— ${e.reasons
            .map((r) => `${esc(r.criterion)} is ${esc(fmtRaw(r.value))}, limit ${esc(r.rule)}`)
            .join("; ")}</span></li>`)
          .join("")}</ul>
      </div>`;
  }

  els.results.innerHTML = stats + body;
}

// Tooltip for bar segments
els.results.addEventListener("mousemove", (e) => {
  const seg = e.target.closest(".seg");
  if (!seg) return hideTip();
  const b = JSON.parse(seg.dataset.tip);
  els.tooltip.innerHTML = `<b>${esc(b.criterion)}</b>
    Value: ${esc(fmtRaw(b.raw_value))}<br>
    Normalized: ${fmt(b.utility)} × weight ${fmt(b.weight)}<br>
    Contribution: <strong>${fmt(b.contribution)}</strong>`;
  els.tooltip.hidden = false;
  const pad = 14;
  const { offsetWidth: w, offsetHeight: h } = els.tooltip;
  let x = e.clientX + pad;
  let y = e.clientY + pad;
  if (x + w > window.innerWidth - 8) x = e.clientX - w - pad;
  if (y + h > window.innerHeight - 8) y = e.clientY - h - pad;
  els.tooltip.style.left = `${Math.max(8, x)}px`;
  els.tooltip.style.top = `${Math.max(8, y)}px`;
});
els.results.addEventListener("mouseleave", hideTip);
window.addEventListener("scroll", hideTip, { passive: true });

function hideTip() {
  els.tooltip.hidden = true;
}

// ---------------------------------------------------------------- boot

async function boot() {
  loadExample();

  try {
    if (typeof loadPyodide !== "function") throw new Error("Pyodide could not be downloaded.");
    const py = await loadPyodide();
    py.FS.mkdirTree("/app/engine");
    py.FS.mkdirTree("/app/models");

    const files = await Promise.all(
      [...ENGINE_FILES.map((f) => [f, `../${f}`]), ["bridge.py", "bridge.py"]].map(async ([dest, url]) => {
        const res = await fetch(url);
        if (!res.ok) throw new Error(`Could not load ${url} (${res.status}).`);
        return [dest, await res.text()];
      })
    );
    for (const [dest, text] of files) py.FS.writeFile(`/app/${dest}`, text);

    py.runPython("import sys; sys.path.insert(0, '/app')");
    bridge = py.pyimport("bridge");

    els.status.textContent = "Python engine ready · results update as you type";
    els.status.classList.add("ready");
    runNow();
  } catch (err) {
    els.status.textContent = "Engine failed to load";
    showError(`${err.message || err} Serve the repository folder over HTTP (see the README) and open /web/.`);
  }
}

boot();
