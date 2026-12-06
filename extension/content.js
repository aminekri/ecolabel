/* EcoLabel content script for chatgpt.com (T30-T33).
 *
 * Non-negotiable rules enforced:
 *  - Never blocks sending (no preventDefault / stopPropagation on Enter or Send click).
 *  - Never clicks any ChatGPT control (tips only explain, insert text into prompt box, or copy).
 *  - Privacy: prompt text stays strictly inside this browser tab; only labels, timings, and numbers
 *    are sent to background.js -> http://localhost:8000/api/measure.
 *  - Offline-capable: falls back seamlessly to self.EcoLogic.measure() when the local engine is down.
 */
(() => {
  "use strict";
  if (window.__ecoLabelLoaded) return;
  window.__ecoLabelLoaded = true;

  const SITE = "chatgpt";
  const DEBOUNCE_MS = 400;
  const MIN_CHARS = 15;
  const METER_TICK_MS = 500;
  const IDLE_END_MS = 2000;
  const MAX_WAIT_NO_START_MS = 20000;
  const DASHBOARD_URL = "http://localhost:8000/dashboard";

  // Single SELECTORS object (recorded in extension/SELECTORS.md)
  const SELECTORS = {
    promptBox: [
      "#prompt-textarea",
      'textarea[name="prompt"]',
      "#mobile-composer-prompt",
      'form [contenteditable="true"]',
      'div[role="textbox"]',
      "form textarea",
    ],
    sendButton: [
      'button[data-testid="send-button"]',
      'button[aria-label="Send prompt"]',
      'button[aria-label="Send message"]',
      'form button[type="submit"]',
    ],
    stopButton: [
      'button[data-testid="stop-button"]',
      'button[aria-label="Stop streaming"]',
      'button[aria-label*="Stop"]',
    ],
    assistantMsg: [
      '[data-message-author-role="assistant"]',
      '[data-turn="assistant"]',
      '[data-testid^="conversation-turn"] [data-message-author-role="assistant"]',
      'article[data-turn="assistant"]',
    ],
    modelSwitcher: [
      '[data-testid="model-switcher-dropdown-button"]',
      'button[aria-haspopup="menu"][aria-label*="model" i]',
      'header button[aria-haspopup="menu"]',
    ],
    thoughtRegex: /Thought for\s+(\d+)\s*(?:s|sec|seconds?)\b/i,
  };

  const MODE_LABELS = {
    no_thinking: "Instant",
    thinking: "Thinking",
    thinking_extended: "Extended",
    auto: "Auto",
  };

  let eco = null;
  let model = null;
  let tables = null;
  let manualMode = null; // null = auto-detect from ChatGPT picker
  let lastPrediction = null;
  let debounceTimer = null;
  let ui = null;

  // Live measurement session state
  let live = null;

  function qAll(list) {
    for (const sel of list) {
      try {
        const els = document.querySelectorAll(sel);
        if (els.length) return Array.from(els);
      } catch (_e) {}
    }
    return [];
  }

  function qFirst(list) {
    const els = qAll(list);
    return els.length ? els[els.length - 1] : null;
  }

  function matchesAny(el, list) {
    if (!el || !el.matches) return false;
    for (const sel of list) {
      try {
        if (el.matches(sel)) return true;
      } catch (_e) {}
    }
    return false;
  }

  function getPromptBox() {
    return qFirst(SELECTORS.promptBox);
  }

  function getPromptText(box) {
    if (!box) return "";
    if (box.tagName === "TEXTAREA" || box.tagName === "INPUT") return box.value || "";
    return (box.innerText || box.textContent || "").trim();
  }

  function detectModeFromPage() {
    if (manualMode) return manualMode;
    const btn = qFirst(SELECTORS.modelSwitcher);
    const txt = btn ? ((btn.innerText || btn.getAttribute("aria-label") || "").toLowerCase()) : "";
    if (!txt) return "auto";
    if (/\b(extended|pro|max|xhigh|heavy)\b/.test(txt)) return "thinking_extended";
    if (/\b(thinking|reason|o1|o3|o4)\b/.test(txt)) return "thinking";
    if (/\b(instant|fast|mini|4o|non-reasoning)\b/.test(txt)) return "no_thinking";
    return "auto";
  }

  function esc(s) {
    return String(s == null ? "—" : s).replace(/[&<>"']/g, (c) => (
      { "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]
    ));
  }

  function fmt(x, d) {
    return x == null || !isFinite(x) ? "—" : Number(x).toFixed(d);
  }

  // ---- UI widget --------------------------------------------------------------------------------
  function mountUI() {
    if (document.getElementById("ecolabel-root")) return;
    const root = document.createElement("div");
    root.id = "ecolabel-root";
    root.innerHTML = `
      <div class="ecolabel-card" role="region" aria-label="EcoLabel footprint meter">
        <div class="ecolabel-head">
          <div class="ecolabel-badge" id="eco-badge">E</div>
          <div class="ecolabel-meta">
            <div class="ecolabel-title-row">
              <span class="ecolabel-state" id="eco-state">EcoLabel ready</span>
              <div class="ecolabel-controls">
                <select class="ecolabel-mode-select" id="eco-mode" title="Detected ChatGPT mode (override if picker is hidden)">
                  <option value="">Auto-detect</option>
                  <option value="no_thinking">Instant</option>
                  <option value="thinking">Thinking</option>
                  <option value="thinking_extended">Extended</option>
                  <option value="auto">Auto</option>
                </select>
                <button type="button" class="ecolabel-icon-btn" id="eco-toggle" title="Collapse / expand">▾</button>
              </div>
            </div>
            <div class="ecolabel-nums" id="eco-nums">Type a prompt on chatgpt.com to predict its footprint</div>
            <div class="ecolabel-sub" id="eco-sub">Prompt text never leaves your browser</div>
          </div>
        </div>
        <div class="ecolabel-tips" id="eco-tips" hidden></div>
        <div class="ecolabel-foot">
          <span id="eco-engine">Local JS ready</span>
          <a href="${DASHBOARD_URL}" target="_blank" rel="noopener noreferrer">Dashboard ↗</a>
        </div>
      </div>
    `;
    document.body.appendChild(root);

    ui = {
      root,
      badge: root.querySelector("#eco-badge"),
      state: root.querySelector("#eco-state"),
      nums: root.querySelector("#eco-nums"),
      sub: root.querySelector("#eco-sub"),
      tips: root.querySelector("#eco-tips"),
      engine: root.querySelector("#eco-engine"),
      modeSelect: root.querySelector("#eco-mode"),
      toggle: root.querySelector("#eco-toggle"),
    };

    ui.toggle.addEventListener("click", () => {
      const collapsed = ui.root.classList.toggle("collapsed");
      ui.toggle.textContent = collapsed ? "▸" : "▾";
    });

    ui.modeSelect.addEventListener("change", () => {
      manualMode = ui.modeSelect.value || null;
      runPredictionNow();
    });
  }

  function setBadge(gradeText, colorGrade) {
    if (!ui) return;
    ui.badge.textContent = gradeText || "—";
    ui.badge.className = "ecolabel-badge" + (colorGrade ? " " + colorGrade : "");
  }

  function insertLengthPhrase(phrase, btnEl) {
    const box = getPromptBox();
    let inserted = false;
    if (box) {
      try {
        box.focus();
        // Move caret to end
        if (box.tagName === "TEXTAREA" || box.tagName === "INPUT") {
          const end = box.value.length;
          box.setSelectionRange(end, end);
        } else {
          const range = document.createRange();
          range.selectNodeContents(box);
          range.collapse(false);
          const sel = window.getSelection();
          sel.removeAllRanges();
          sel.addRange(range);
        }
        inserted = document.execCommand("insertText", false, " " + phrase);
        if (!inserted && (box.tagName === "TEXTAREA" || box.tagName === "INPUT")) {
          box.value = (box.value ? box.value.trimEnd() + " " : "") + phrase;
          inserted = true;
        }
        if (inserted) {
          box.dispatchEvent(new Event("input", { bubbles: true }));
        }
      } catch (_e) {
        inserted = false;
      }
    }
    if (inserted) {
      if (btnEl) btnEl.textContent = "Added ✓";
      setTimeout(runPredictionNow, 50);
      return;
    }
    if (navigator.clipboard && navigator.clipboard.writeText) {
      navigator.clipboard.writeText(phrase).then(() => {
        if (btnEl) btnEl.textContent = "Copied";
      }).catch(() => {
        if (btnEl) btnEl.textContent = "Copy failed";
      });
    }
  }

  function renderPrediction(res, mode) {
    if (!ui || live) return;
    const p = res.predicted;
    if (!p) {
      setBadge("—", null);
      ui.state.textContent = "Predicted (" + (MODE_LABELS[mode] || mode) + ")";
      ui.nums.textContent = "No reference for this mode";
      ui.sub.textContent = (res.warnings && res.warnings[0]) || "—";
      ui.tips.hidden = true;
      return;
    }

    const modeLbl = MODE_LABELS[mode] || mode;
    ui.state.textContent = "Predicted · " + modeLbl;

    if (p.mode === "auto") {
      const [gLo, gHi] = p.grade_range || ["—", "—"];
      setBadge(gLo === gHi ? gLo : `${gLo}–${gHi}`, gHi);
      ui.nums.textContent = `${fmt(p.co2_g_range[0], 2)}–${fmt(p.co2_g_range[1], 2)} g CO₂ · ${fmt(p.seconds_range[0], 0)}–${fmt(p.seconds_range[1], 0)} s`;
    } else {
      const [gLo, gHi] = p.grade_range || [p.grade, p.grade];
      setBadge(p.grade, p.grade);
      const rTxt = gLo !== gHi ? ` (${gLo}–${gHi})` : "";
      ui.nums.textContent = `${fmt(p.co2_g, 2)} g CO₂ · ${fmt(p.water_ml, 1)} mL · ${fmt(p.seconds, 1)} s${rTxt}`;
    }

    const taskTxt = res.task ? `${res.task.replace(/_/g, " ")} (${Math.round((res.task_confidence || 0) * 100)}%)` : "task —";
    ui.sub.textContent = `${taskTxt} · ${res.length_class} answer`;

    if (res.tips && res.tips.length) {
      ui.tips.hidden = false;
      ui.tips.innerHTML = "";
      for (const tip of res.tips) {
        const div = document.createElement("div");
        div.className = "ecolabel-tip " + (tip.kind === "advice" ? "advice" : "saving");
        const head = document.createElement("div");
        head.className = "ecolabel-tip-head";
        head.textContent = tip.label;
        div.appendChild(head);

        if (tip.action && tip.action.type === "tell_user") {
          const hint = document.createElement("div");
          hint.className = "ecolabel-tip-hint";
          hint.textContent = tip.evidence ? `${tip.action.hint}. ${tip.evidence}.` : tip.action.hint;
          div.appendChild(hint);
        } else if (tip.action && tip.action.type === "insert") {
          const btn = document.createElement("button");
          btn.type = "button";
          btn.className = "ecolabel-tip-btn";
          btn.textContent = "Insert into prompt";
          btn.addEventListener("click", () => insertLengthPhrase(tip.action.phrase, btn));
          div.appendChild(btn);
        }
        ui.tips.appendChild(div);
      }
    } else {
      ui.tips.hidden = true;
      ui.tips.innerHTML = "";
    }
  }

  function renderIdle() {
    if (!ui || live) return;
    setBadge("E", "A");
    ui.state.textContent = "EcoLabel ready";
    ui.nums.textContent = "Type a prompt (≥ 15 chars) to see predicted grade";
    ui.sub.textContent = "Mode: " + (MODE_LABELS[detectModeFromPage()] || "Auto") + " · Prompt text stays local";
    ui.tips.hidden = true;
    ui.tips.innerHTML = "";
  }

  function runPredictionNow() {
    if (!eco || live) return;
    const box = getPromptBox();
    const text = getPromptText(box);
    if (text.length < MIN_CHARS) {
      lastPrediction = null;
      renderIdle();
      return;
    }
    const mode = detectModeFromPage();
    try {
      lastPrediction = eco.predict(text, SITE, mode, model);
      renderPrediction(lastPrediction, mode);
    } catch (_e) {
      // Never throw into ChatGPT
    }
  }

  function schedulePrediction() {
    if (live) return;
    clearTimeout(debounceTimer);
    debounceTimer = setTimeout(runPredictionNow, DEBOUNCE_MS);
  }

  // ---- Live meter & end-of-reply measurement (T32) ----------------------------------------------
  function scanThoughtSeconds(assistantEl) {
    const root = assistantEl || document.querySelector("main") || document.body;
    const walker = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    let node;
    let found = null;
    while ((node = walker.nextNode())) {
      const t = node.nodeValue;
      if (!t || t.length > 90) continue;
      const m = SELECTORS.thoughtRegex.exec(t);
      if (m) found = Number(m[1]);
    }
    return found;
  }

  function updateLiveUI() {
    if (!live || !ui || !eco) return;
    const elapsed = Math.max(0, (performance.now() - live.startAt) / 1000);
    const fp = eco.footprint(elapsed, SITE);
    const g = eco.grade(fp.co2_g, fp.water_ml);
    setBadge(g, g);
    ui.state.innerHTML = '<span class="ecolabel-pulse"></span>Measuring live…';
    ui.nums.textContent = `${fmt(elapsed, 1)} s · ${fmt(fp.energy_wh, 2)} Wh · ${fmt(fp.co2_g, 2)} g CO₂ · ${fmt(fp.water_ml, 1)} mL`;
    ui.sub.textContent = live.ttftAt
      ? `First token at ${fmt((live.ttftAt - live.startAt) / 1000, 1)} s`
      : "Waiting for first token…";
    ui.tips.hidden = true;
  }

  function renderMeasured(data, offline, thinkingS) {
    if (!ui) return;
    const [gLo, gHi] = data.grade_range || [data.grade, data.grade];
    setBadge(data.grade, data.grade);
    const rTxt = gLo !== gHi ? ` (${gLo}–${gHi})` : "";
    ui.state.textContent = `Measured · ${MODE_LABELS[data.mode] || data.mode}${rTxt}`;
    ui.nums.textContent = `${fmt(data.co2_g, 2)} g CO₂ · ${fmt(data.water_ml, 1)} mL · ${fmt(data.energy_wh, 2)} Wh · ${fmt(data.seconds, 1)} s`;

    const subParts = [];
    if (thinkingS != null && thinkingS > 0) subParts.push(`thought for ${thinkingS} s`);
    const sv = data.saving_if_instant;
    if (sv && sv.mode && sv.grade && sv.pct > 0) {
      subParts.push(`with Instant ≈ ${sv.grade} (−${Math.round(sv.pct)} %)`);
    }
    subParts.push(offline ? "saved offline" : "sent to dashboard ✓");
    ui.sub.textContent = subParts.join(" · ");

    if (data.tips && data.tips.length) {
      ui.tips.hidden = false;
      ui.tips.innerHTML = "";
      for (const txt of data.tips.slice(0, 2)) {
        const div = document.createElement("div");
        div.className = "ecolabel-tip";
        div.textContent = txt;
        ui.tips.appendChild(div);
      }
    } else {
      ui.tips.hidden = true;
    }
    ui.engine.textContent = offline ? "Offline fallback (JS)" : "Engine connected (localhost:8000)";
  }

  function finishLive() {
    if (!live) return;
    const s = live;
    live = null;
    clearInterval(s.tickTimer);
    if (s.observer) s.observer.disconnect();

    const endAt = s.lastChangeAt || performance.now();
    const total_s = Math.max(0.1, (endAt - s.startAt) / 1000);
    const ttft_s = s.ttftAt ? Math.max(0, (s.ttftAt - s.startAt) / 1000) : null;
    const msgs = qAll(SELECTORS.assistantMsg);
    const lastEl = msgs.length > s.assistantBefore ? msgs[msgs.length - 1] : null;
    const output_chars = lastEl ? (lastEl.innerText || lastEl.textContent || "").length : 0;
    const thinking_s = scanThoughtSeconds(lastEl);

    const payload = {
      source: "extension",
      site: SITE,
      mode: s.mode,
      ttft_s: ttft_s != null ? Number(ttft_s.toFixed(2)) : null,
      total_s: Number(total_s.toFixed(2)),
      thinking_s: thinking_s != null ? Number(thinking_s) : null,
      output_chars,
      task: s.task,
    };

    chrome.runtime.sendMessage({ type: "ecolabel:measure", payload }, (resp) => {
      if (!chrome.runtime.lastError && resp && resp.ok && resp.data) {
        renderMeasured(resp.data, false, thinking_s);
      } else if (eco) {
        const local = eco.measure({
          site: payload.site,
          mode: payload.mode,
          total_s: payload.total_s,
          output_chars: payload.output_chars,
          task: payload.task,
          thinking_s: payload.thinking_s,
        });
        chrome.runtime.sendMessage({
          type: "ecolabel:record_local",
          event: { ...local, source: "extension", task: payload.task },
        });
        renderMeasured(local, true, thinking_s);
      }
    });
  }

  function startLiveMeasurement() {
    if (!eco || live) return;
    const box = getPromptBox();
    const text = getPromptText(box);
    // Capture predicted task/mode at send time (without keeping prompt text)
    const mode = detectModeFromPage();
    let task = lastPrediction && lastPrediction.task ? lastPrediction.task : null;
    if (!task && text.length >= MIN_CHARS && model) {
      try {
        const p = eco.predict(text, SITE, mode, model);
        task = p.task;
      } catch (_e) {}
    }

    const assistantBefore = qAll(SELECTORS.assistantMsg).length;
    const now = performance.now();
    live = {
      startAt: now,
      ttftAt: null,
      lastChangeAt: null,
      seenStop: false,
      mode,
      task,
      assistantBefore,
      observer: null,
      tickTimer: null,
    };

    live.observer = new MutationObserver((muts) => {
      if (!live) return;
      const t = performance.now();
      const msgs = qAll(SELECTORS.assistantMsg);
      if (msgs.length > live.assistantBefore) {
        const lastEl = msgs[msgs.length - 1];
        for (const m of muts) {
          if (lastEl.contains(m.target) || m.target === lastEl) {
            if (!live.ttftAt) live.ttftAt = t;
            live.lastChangeAt = t;
            break;
          }
        }
      }
    });
    live.observer.observe(document.body, { childList: true, subtree: true, characterData: true });

    updateLiveUI();
    live.tickTimer = setInterval(() => {
      if (!live) return;
      updateLiveUI();
      const nowTick = performance.now();
      const stopBtn = qFirst(SELECTORS.stopButton);
      if (stopBtn) live.seenStop = true;

      // End condition 1: stop button appeared and then disappeared
      if (live.seenStop && !stopBtn && nowTick - live.startAt > 800) {
        finishLive();
        return;
      }
      // End condition 2: assistant message changed and then stayed idle for 2 s
      if (live.lastChangeAt && nowTick - live.lastChangeAt >= IDLE_END_MS && !stopBtn) {
        finishLive();
        return;
      }
      // Safety fallback if no assistant DOM node ever matched
      if (!live.lastChangeAt && !live.seenStop && nowTick - live.startAt >= MAX_WAIT_NO_START_MS) {
        finishLive();
      }
    }, METER_TICK_MS);
  }

  // ---- Event listeners (passive/capture — NEVER block sending!) ---------------------------------
  function attachListeners() {
    document.addEventListener("input", (e) => {
      const box = getPromptBox();
      if (box && (e.target === box || box.contains(e.target))) {
        schedulePrediction();
      }
    }, true);

    document.addEventListener("keydown", (e) => {
      if (e.key !== "Enter" || e.shiftKey || e.isComposing) return;
      const box = getPromptBox();
      if (!box) return;
      if (e.target === box || box.contains(e.target) || (e.target.closest && e.target.closest("form"))) {
        if (getPromptText(box).trim().length > 0) {
          startLiveMeasurement();
        }
      }
    }, true);

    document.addEventListener("click", (e) => {
      const btn = e.target && e.target.closest && e.target.closest("button");
      if (btn && matchesAny(btn, SELECTORS.sendButton)) {
        startLiveMeasurement();
      }
    }, true);
  }

  // ---- Boot -------------------------------------------------------------------------------------
  async function init() {
    mountUI();
    try {
      const [tRes, mRes] = await Promise.all([
        fetch(chrome.runtime.getURL("extension_tables.json")),
        fetch(chrome.runtime.getURL("model.json")),
      ]);
      tables = await tRes.json();
      model = mRes.ok ? await mRes.json() : null;
      eco = self.EcoLogic.create(tables, self.EcoClassifier);
      attachListeners();
      renderIdle();

      chrome.runtime.sendMessage({ type: "ecolabel:health" }, (resp) => {
        if (ui) {
          ui.engine.textContent = (!chrome.runtime.lastError && resp && resp.ok)
            ? "Engine connected (localhost:8000)"
            : "Offline mode (local JS)";
        }
      });
    } catch (err) {
      if (ui) {
        ui.state.textContent = "EcoLabel error";
        ui.nums.textContent = String(err);
      }
    }
  }

  init();
})();
