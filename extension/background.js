/* EcoLabel MV3 background service worker: relays measurements to http://localhost:8000
 * and stores daily local summaries in chrome.storage.local for offline fallback.
 *
 * Privacy (CLAUDE.md rule 4): prompt text is never received, stored, or sent anywhere.
 */
"use strict";

const ENGINE_URL = "http://localhost:8000";
const FETCH_TIMEOUT_MS = 3000;
const STORAGE_KEY = "ecolabel_local_days";

function todayKey() {
  const d = new Date();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${d.getFullYear()}-${m}-${day}`;
}

async function fetchJson(path, options = {}) {
  const ctrl = new AbortController();
  const timer = setTimeout(() => ctrl.abort(), FETCH_TIMEOUT_MS);
  try {
    const res = await fetch(ENGINE_URL + path, { ...options, signal: ctrl.signal });
    if (!res.ok) throw new Error(`HTTP ${res.status}`);
    return await res.json();
  } finally {
    clearTimeout(timer);
  }
}

async function recordLocalEvent(ev) {
  const key = todayKey();
  const store = await chrome.storage.local.get(STORAGE_KEY);
  const all = store[STORAGE_KEY] || {};
  const day = all[key] || {
    events: 0,
    co2_g: 0,
    water_ml: 0,
    energy_wh: 0,
    saved_co2_g: 0,
    saved_water_ml: 0,
    saved_energy_wh: 0,
    by_grade: { A: 0, B: 0, C: 0, D: 0, E: 0 },
    recent: [],
  };

  day.events += 1;
  day.co2_g += Number(ev.co2_g || 0);
  day.water_ml += Number(ev.water_ml || 0);
  day.energy_wh += Number(ev.energy_wh || 0);
  if (ev.grade && day.by_grade[ev.grade] !== undefined) day.by_grade[ev.grade] += 1;

  const sv = ev.saving_if_instant;
  if (sv && sv.policy_approved && sv.co2_g > 0) {
    day.saved_co2_g += Number(sv.co2_g || 0);
    day.saved_water_ml += Number(sv.water_ml || 0);
    day.saved_energy_wh += Number(sv.energy_wh || 0);
  }

  day.recent.unshift({
    ts: new Date().toISOString(),
    source: ev.source || "extension",
    site: ev.site || "chatgpt",
    mode: ev.mode || "no_thinking",
    task: ev.task || null,
    grade: ev.grade || "—",
    co2_g: Number(ev.co2_g || 0),
    water_ml: Number(ev.water_ml || 0),
    energy_wh: Number(ev.energy_wh || 0),
    seconds: Number(ev.seconds || ev.total_s || 0),
    saving_pct: sv && sv.policy_approved ? Number(sv.pct || 0) : 0,
    offline: !!ev.offline,
  });
  if (day.recent.length > 50) day.recent.length = 50;

  all[key] = day;
  // Keep only the last 14 days
  const keys = Object.keys(all).sort();
  while (keys.length > 14) delete all[keys.shift()];
  await chrome.storage.local.set({ [STORAGE_KEY]: all });
  return day;
}

async function getTodayLocal() {
  const store = await chrome.storage.local.get(STORAGE_KEY);
  const all = store[STORAGE_KEY] || {};
  return all[todayKey()] || {
    events: 0, co2_g: 0, water_ml: 0, energy_wh: 0,
    saved_co2_g: 0, saved_water_ml: 0, saved_energy_wh: 0,
    by_grade: { A: 0, B: 0, C: 0, D: 0, E: 0 }, recent: [],
  };
}

chrome.runtime.onMessage.addListener((msg, _sender, sendResponse) => {
  if (!msg || typeof msg !== "object") return false;

  if (msg.type === "ecolabel:health") {
    fetchJson("/health")
      .then((data) => sendResponse({ ok: true, data }))
      .catch(() => sendResponse({ ok: false, offline: true }));
    return true;
  }

  if (msg.type === "ecolabel:stats") {
    fetchJson("/api/stats")
      .then((data) => sendResponse({ ok: true, data }))
      .catch(() => sendResponse({ ok: false, offline: true }));
    return true;
  }

  if (msg.type === "ecolabel:measure") {
    // Strip any stray text/prompt fields as a defense-in-depth privacy guard
    const p = msg.payload || {};
    const safeBody = {
      source: p.source || "extension",
      site: p.site || "chatgpt",
      mode: p.mode || "auto",
      ttft_s: p.ttft_s != null ? Number(p.ttft_s) : null,
      total_s: Number(p.total_s || 0),
      thinking_s: p.thinking_s != null ? Number(p.thinking_s) : null,
      output_chars: Math.max(0, Math.round(Number(p.output_chars || 0))),
      task: p.task || null,
    };
    fetchJson("/api/measure", {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(safeBody),
    })
      .then(async (data) => {
        await recordLocalEvent({ ...data, source: safeBody.source, task: safeBody.task, offline: false });
        sendResponse({ ok: true, data });
      })
      .catch(() => sendResponse({ ok: false, offline: true }));
    return true;
  }

  if (msg.type === "ecolabel:record_local") {
    recordLocalEvent({ ...(msg.event || {}), offline: true })
      .then((day) => sendResponse({ ok: true, day }))
      .catch((err) => sendResponse({ ok: false, error: String(err) }));
    return true;
  }

  if (msg.type === "ecolabel:get_local_today") {
    getTodayLocal()
      .then((day) => sendResponse({ ok: true, day }))
      .catch((err) => sendResponse({ ok: false, error: String(err) }));
    return true;
  }

  return false;
});
