/* EcoLabel popup (T34): today's totals, offline-capable paste-a-prompt tester, and greener-models finder. */
"use strict";

const $ = (id) => document.getElementById(id);
let eco = null;
let model = null;
let compactModels = [];
let lastTest = null;

function esc(s) {
  return String(s == null ? "—" : s).replace(/[&<>"']/g, (c) => (
    { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]
  ));
}

function fmtCo2(g) {
  if (g == null || !isFinite(g)) return "—";
  return g >= 1000 ? `${(g / 1000).toFixed(2)} kg` : `${Number(g).toFixed(2)} g`;
}

function loadTotals() {
  chrome.runtime.sendMessage({ type: "ecolabel:stats" }, (resp) => {
    const pill = $("engine-status");
    if (!chrome.runtime.lastError && resp && resp.ok && resp.data) {
      pill.textContent = "Engine online";
      pill.className = "pill on";
      const t = resp.data.totals || {};
      const sv = resp.data.savings || {};
      $("t-events").textContent = String(t.events || 0);
      $("t-co2").textContent = fmtCo2(t.co2_g || 0);
      $("t-saved").textContent = fmtCo2(sv.co2_g || 0);
    } else {
      pill.textContent = "Offline mode";
      pill.className = "pill off";
      chrome.runtime.sendMessage({ type: "ecolabel:get_local_today" }, (loc) => {
        if (loc && loc.ok && loc.day) {
          $("t-events").textContent = String(loc.day.events || 0);
          $("t-co2").textContent = fmtCo2(loc.day.co2_g || 0);
          $("t-saved").textContent = fmtCo2(loc.day.saved_co2_g || 0);
        }
      });
    }
  });
}

function runPromptTest() {
  if (!eco) return;
  const text = $("prompt-input").value.trim();
  const mode = $("mode-select").value;
  const out = $("test-result");
  if (!text) {
    out.hidden = true;
    return;
  }
  const res = eco.predict(text, "chatgpt", mode, model);
  lastTest = { mode, res };
  out.hidden = false;

  const p = res.predicted;
  let badge = "—", cls = "", nums = "No reference for this mode";
  if (p) {
    if (p.mode === "auto") {
      badge = `${p.grade_range[0]}–${p.grade_range[1]}`;
      cls = p.grade_range[1];
      nums = `${p.co2_g_range[0].toFixed(2)}–${p.co2_g_range[1].toFixed(2)} g CO₂ · ${p.seconds_range[0].toFixed(0)}–${p.seconds_range[1].toFixed(0)} s`;
    } else {
      badge = p.grade;
      cls = p.grade;
      nums = `${p.co2_g.toFixed(2)} g CO₂ · ${p.water_ml.toFixed(1)} mL · ${p.seconds.toFixed(1)} s`;
    }
  }
  const taskStr = res.task ? `${res.task.replace(/_/g, " ")} (${Math.round((res.task_confidence || 0) * 100)}%)` : "—";
  const tipsHtml = (res.tips || []).map((t) => (
    `<div class="tip ${t.kind === "advice" ? "advice" : ""}"><b>${esc(t.label)}</b>${t.evidence ? `<br><small>${esc(t.evidence)}</small>` : ""}</div>`
  )).join("");

  out.innerHTML = `
    <div style="display:flex;align-items:center;">
      <span class="grade ${esc(cls)}">${esc(badge)}</span>
      <div><b>${esc(nums)}</b><br><small style="color:#5f6368;">${esc(taskStr)} · ${esc(res.length_class)} answer</small></div>
    </div>
    ${tipsHtml}
  `;
}

function logSimulatedToDashboard() {
  if (!lastTest) runPromptTest();
  if (!lastTest || !lastTest.res || !lastTest.res.predicted) return;
  const { mode, res } = lastTest;
  const p = res.predicted;
  const sec = p.mode === "auto" ? p.seconds_range[1] : p.seconds;
  const outTokens = { Short: 300, Medium: 1000, Long: 1500 }[res.length_class] || 300;
  const payload = {
    source: "popup",
    site: "chatgpt",
    mode: mode === "auto" ? "thinking" : mode,
    ttft_s: Number((sec * 0.7).toFixed(2)),
    total_s: Number(sec.toFixed(2)),
    thinking_s: mode === "no_thinking" ? null : Math.round(sec * 0.7),
    output_chars: outTokens * 4,
    task: res.task,
  };
  const btn = $("btn-log");
  btn.textContent = "Sending…";
  chrome.runtime.sendMessage({ type: "ecolabel:measure", payload }, (resp) => {
    if (!chrome.runtime.lastError && resp && resp.ok) {
      btn.textContent = "Logged ✓";
      loadTotals();
    } else if (eco) {
      const local = eco.measure(payload);
      chrome.runtime.sendMessage({ type: "ecolabel:record_local", event: { ...local, source: "popup", task: payload.task } }, () => {
        btn.textContent = "Saved offline";
        loadTotals();
      });
    }
    setTimeout(() => { btn.textContent = "Log to dashboard"; }, 1600);
  });
}

function renderAlternatives() {
  const mName = $("model-select").value;
  const task = $("task-select").value;
  const list = $("alt-list");
  const entry = compactModels.find((m) => m.model === mName);
  const alts = entry && entry.greener_alternatives ? (entry.greener_alternatives[task] || []) : [];
  if (!alts.length) {
    list.innerHTML = `<li style="color:#5f6368;">No ≥ 30 % greener alternative keeps ≥ 95 % quality for this task.</li>`;
    return;
  }
  list.innerHTML = alts.map((a) => `
    <li>
      <span>${esc(a.model)}${a.estimated ? '<span class="est">estimated</span>' : ""}</span>
      <b>−${Math.round(a.co2_saving * 100)} % (${a.co2_g.toFixed(2)} g)</b>
    </li>
  `).join("");
}

async function boot() {
  loadTotals();
  try {
    const [tRes, mRes, cRes] = await Promise.all([
      fetch(chrome.runtime.getURL("extension_tables.json")),
      fetch(chrome.runtime.getURL("model.json")),
      fetch(chrome.runtime.getURL("model_table_compact.json")),
    ]);
    const tables = await tRes.json();
    model = mRes.ok ? await mRes.json() : null;
    compactModels = cRes.ok ? await cRes.json() : [];
    eco = self.EcoLogic.create(tables, self.EcoClassifier);

    // Populate greener-models selectors
    const mSel = $("model-select");
    const tSel = $("task-select");
    const sorted = [...compactModels].sort((a, b) => (b.medium_co2_g || 0) - (a.medium_co2_g || 0));
    mSel.innerHTML = sorted.map((m) => `<option value="${esc(m.model)}">${esc(m.model)} (${(m.medium_co2_g || 0).toFixed(2)} g)</option>`).join("");
    const def = sorted.find((m) => m.model === "GPT-6.1 Terra (xhigh)") || sorted[0];
    if (def) mSel.value = def.model;

    const tasks = def && def.greener_alternatives ? Object.keys(def.greener_alternatives) : [];
    tSel.innerHTML = tasks.map((t) => `<option value="${esc(t)}">${esc(t.replace(/_/g, " "))}</option>`).join("");
    mSel.addEventListener("change", renderAlternatives);
    tSel.addEventListener("change", renderAlternatives);
    renderAlternatives();
  } catch (err) {
    $("test-result").hidden = false;
    $("test-result").textContent = "Failed to load local tables: " + err;
  }

  $("btn-test").addEventListener("click", runPromptTest);
  $("btn-log").addEventListener("click", logSimulatedToDashboard);
  $("mode-select").addEventListener("change", () => { if ($("prompt-input").value.trim()) runPromptTest(); });
}

boot();
