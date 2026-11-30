"use strict";

/* Settings: provider + model fallback configuration. */
let formDirty = false;
let orModels = [];
let agyModels = [];
let currentSettings = {};

const MODEL_FIELDS = [
  "BRIDGE_OPENCODE_MODEL",
  "BRIDGE_WORKER_MODEL",
  "BRIDGE_ORCHESTRATOR_MODEL",
  "BRIDGE_AUDITOR_MODEL",
  "BRIDGE_AGY_MODEL",
  "BRIDGE_CLAUDE_MODEL",
];
const SINGLE_MODEL_FIELDS = new Set(["BRIDGE_WORKER_MODEL"]);

const STATIC_CATALOGS = {
  opencode: [
    "openrouter/google/gemini-2.5-flash",
    "openrouter/google/gemini-2.5-pro",
    "openrouter/google/gemini-2.5-flash-lite",
    "openrouter/anthropic/claude-haiku-5.5",
    "openrouter/mistralai/devstral-2512",
    "openrouter/deepseek/deepseek-v4.1-flash",
    "openrouter/z-ai/glm-5.3",
  ],
  agy: [
    "gemini-4-neon-high",
    "gemini-4-neon-xhigh",
    "gemini-4-neon-medium",
    "gemini-4-neon-low",
    "gemini-4-carbon-medium",
    "gemini-4-carbon-high",
    "gemini-4-carbon-low",
    "gemini-4-argon-medium",
    "gemini-4-argon-high",
    "gemini-4-argon-low",
    "gemini-4-hydrogen-high",
    "gemini-4-hydrogen-xhigh",
    "gemini-4-hydrogen-medium",
    "gemini-4-hydrogen-low",
    "gemini-pro-orchestrator-neon",
    "gemini-pro-orchestrator",
    "gemini-pro-orchestrator-argon",
    "gemini-3.8-flash-high",
    "gemini-3.8-flash-medium",
    "gemini-3.8-flash-low",
    "claude-opus-5-5-low",
    "claude-opus-5-5-medium",
    "claude-opus-5-5-high",
    "claude-sonnet-5-5-low",
    "claude-sonnet-5-5-medium",
    "claude-sonnet-5-5-high",
    "gpt-oss-120b-medium",
  ],
  claude: [
    "claude-sonnet-4-6",
    "claude-opus-4-6",
    "claude-haiku-4-5",
    "sonnet",
    "opus",
    "haiku",
  ],
};

function getFieldProvider(field) {
  if (field === "BRIDGE_AGY_MODEL") return "agy";
  if (field === "BRIDGE_CLAUDE_MODEL") return "claude";
  if (field === "BRIDGE_OPENCODE_MODEL" || field === "BRIDGE_WORKER_MODEL") return "opencode";
  return document.getElementById("BRIDGE_AGENT_PROVIDER").value || "opencode";
}

function valueMatchesProvider(val, prov) {
  if (!val) return true;
  if (prov === "opencode") return val.startsWith("openrouter/") || !val.includes("gemini-4-");
  return !val.startsWith("openrouter/");
}

function buildOptionsForField(field, selectedValues) {
  const prov = getFieldProvider(field);
  const opts = [];
  const seen = new Set();

  function addOpt(val, label) {
    if (!val || seen.has(val)) return;
    seen.add(val);
    opts.push({ val, label: label || val });
  }

  for (const v of selectedValues) {
    if (valueMatchesProvider(v, prov)) addOpt(v, v);
  }
  if (prov === "opencode") {
    for (const m of orModels) {
      addOpt(m.openrouter_id, `${m.openrouter_id} ($${m.input_per_m}/M in · $${m.output_per_m}/M out)`);
    }
    for (const v of STATIC_CATALOGS.opencode) addOpt(v, v);
  } else if (prov === "agy") {
    for (const m of agyModels) {
      addOpt(m.id, m.label ? `${m.id} — ${m.label}` : m.id);
    }
    for (const v of STATIC_CATALOGS.agy) addOpt(v, v);
  } else {
    for (const v of (STATIC_CATALOGS[prov] || [])) addOpt(v, v);
  }
  return opts;
}

function renderModelField(field, values) {
  const stack = document.getElementById("stack-" + field);
  if (!stack) return;
  const prov = getFieldProvider(field);
  const filtered = values.filter(v => valueMatchesProvider(v, prov));
  const list = filtered.length ? filtered : [""];
  const opts = buildOptionsForField(field, list);
  const allowMulti = !SINGLE_MODEL_FIELDS.has(field);

  const html = list.map((val, idx) => {
    const optHtml = ['<option value="">(unset / default)</option>']
      .concat(opts.map(o => `<option value="${Console.escapeHtml(o.val)}"${o.val === val ? " selected" : ""}>${Console.escapeHtml(o.label)}</option>`))
      .join("");
    const rmBtn = (allowMulti && idx > 0)
      ? `<button type="button" class="mini danger" onclick="removeFallback('${field}', ${idx})">×</button>`
      : "";
    return `<div class="model-row">
      <select data-model-field="${field}" onchange="onModelSelectChange('${field}')">${optHtml}</select>
      ${rmBtn}
    </div>`;
  }).join("");
  if (stack.dataset.rendered !== html) {
    stack.dataset.rendered = html;
    stack.innerHTML = html;
  }
  updateLivePrices(field);
}

function readModelFieldValues(field) {
  const selects = document.querySelectorAll(`select[data-model-field="${field}"]`);
  return Array.from(selects).map(s => s.value.trim()).filter(Boolean);
}

function onModelSelectChange(field) {
  formDirty = true;
  updateLivePrices(field);
}

function addFallback(field) {
  formDirty = true;
  const vals = readModelFieldValues(field);
  vals.push("");
  renderModelField(field, vals);
}

function removeFallback(field, idx) {
  formDirty = true;
  const stack = document.getElementById("stack-" + field);
  const vals = Array.from(stack.querySelectorAll("select")).map(s => s.value.trim());
  vals.splice(idx, 1);
  renderModelField(field, vals.filter((v, i) => v || i === 0));
}

function updateLivePrices(field) {
  const box = document.getElementById("prices-" + field);
  if (!box) return;
  if (getFieldProvider(field) !== "opencode") {
    box.innerHTML = "";
    return;
  }
  const vals = readModelFieldValues(field);
  const byId = new Map(orModels.map(m => [m.openrouter_id, m]));
  box.innerHTML = vals.map(v => {
    const info = byId.get(v);
    const rate = info ? `$${info.input_per_m}/M in · $${info.output_per_m}/M out` : "no cached price";
    return `<span class="price-tag"><strong>${Console.escapeHtml(v)}</strong>: ${rate}</span>`;
  }).join("");
}

function updateProviderVisibility() {
  const prov = document.getElementById("BRIDGE_AGENT_PROVIDER").value || "opencode";
  for (const el of document.querySelectorAll("[data-providers]")) {
    const allowed = el.getAttribute("data-providers").split(",");
    el.classList.toggle("hidden", !allowed.includes("all") && !allowed.includes(prov));
  }
}

function onProviderChange() {
  formDirty = true;
  updateProviderVisibility();
  renderModelField("BRIDGE_ORCHESTRATOR_MODEL", readModelFieldValues("BRIDGE_ORCHESTRATOR_MODEL"));
  renderModelField("BRIDGE_AUDITOR_MODEL", readModelFieldValues("BRIDGE_AUDITOR_MODEL"));
}

function applySettings(settings) {
  currentSettings = settings || {};
  if (formDirty) return;
  for (const k of ["BRIDGE_AGENT_PROVIDER", "BRIDGE_MAX_CONCURRENT", "BRIDGE_RUN_TIMEOUT", "BRIDGE_OPENCODE_AGENT", "BRIDGE_AGY_EFFORT"]) {
    const el = document.getElementById(k);
    if (el) el.value = currentSettings[k] || "";
  }
  updateProviderVisibility();
  for (const f of MODEL_FIELDS) {
    renderModelField(f, Console.parseList(currentSettings[f]));
  }
}

async function loadSettings() {
  try {
    applySettings(await Console.fetchJSON("/api/settings"));
  } catch (e) {
    Console.setToast("Failed to load settings: " + e.message, true);
  }
}

async function loadModelSuggestions() {
  try {
    const data = await Console.fetchJSON("/api/models?limit=2000");
    orModels = data.models || [];
    agyModels = data.agy_models || [];
    if (!formDirty) {
      for (const f of MODEL_FIELDS) {
        renderModelField(f, Console.parseList(currentSettings[f]));
      }
    }
  } catch (_) {}
}

async function saveSettings(andRestart) {
  const form = document.getElementById("settings-form");
  const payload = { restart: !!andRestart, settings: {} };
  for (const el of form.elements) {
    if (el.name) payload.settings[el.name] = el.value;
  }
  for (const f of MODEL_FIELDS) {
    payload.settings[f] = readModelFieldValues(f).join(", ");
  }
  try {
    await Console.fetchJSON("/api/settings", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(payload),
    });
    formDirty = false;
    Console.setToast(andRestart ? "Settings saved. Restarting bridge..." : "Settings saved to env file.", false);
    if (!andRestart) await loadSettings();
  } catch (e) {
    Console.setToast(e.message, true);
  }
  return false;
}

document.addEventListener("DOMContentLoaded", function () {
  loadSettings().then(loadModelSuggestions);
});
Console.setPageRefresh(loadSettings);
