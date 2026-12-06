/* EcoLabel T02 probe: finds the real chatgpt.com selectors and timings, so the extension (T30-T32) can rely on them.

   HOW TO USE (2 minutes, signed in to chatgpt.com in Chrome, desktop-size window):
     1. Open https://chatgpt.com, press F12, open the "Console" tab.
     2. Paste this whole file and press Enter.  It prints "[probe] armed".
     3. (optional but useful) Click the model / mode picker once so the probe can read its menu entries, then close it.
     4. Choose a mode, type a short prompt and send it normally.  Instant: "Say hello in one sentence."
        Thinking: "A bat and a ball cost 1.10 together; the bat costs 1 more than the ball. What does the ball cost?"
     5. Wait until the reply is finished.  The probe prints "[probe] DONE".
     6. In the console type:   copy(__ecoProbe.json)    and paste the result into the chat with Claude Code.
     7. Run it a second time in the other mode:   __ecoProbe.again()   then send another prompt (repeat steps 3-6).

   PRIVACY: the report holds element names (tag, id, data-testid, aria-label, role), the short text of buttons (for example
   the mode picker), and timings.  It never reads your prompt or the reply text.  Skim it before you paste it anyway.
   The probe changes nothing on the page and never clicks anything. */
(() => {
  if (window.__ecoProbe && window.__ecoProbe.running) { console.log("[probe] already running: send a prompt"); return; }

  // candidates, best guess first; the report says which of them match on the real page
  const SEL = {
    promptBox: ['#prompt-textarea', 'textarea[name="prompt"]', 'form [contenteditable="true"]', 'div[role="textbox"]', 'form textarea'],
    sendButton: ['button[data-testid="send-button"]', 'button[aria-label="Send prompt"]', 'button[aria-label="Send message"]', 'form button[type="submit"]'],
    stopButton: ['button[data-testid="stop-button"]', 'button[aria-label="Stop streaming"]', 'button[aria-label*="Stop"]'],
    assistantMsg: ['[data-message-author-role="assistant"]', '[data-turn="assistant"]', '[data-testid^="conversation-turn"] [data-message-author-role]', 'article [data-message-author-role]'],
    modelSwitcher: ['[data-testid="model-switcher-dropdown-button"]', 'button[aria-haspopup="menu"][aria-label*="odel"]', 'button[aria-label*="odel" i]'],
  };
  const MODE_RE = /\b(instant|thinking|auto|pro|extended|standard|gpt[- ]?\d|chatgpt)\b/i;
  const THOUGHT_RE = /Thought for\s+(\d+)\s*(?:s|sec|seconds?)\b/i;

  const short = (s, n = 60) => String(s == null ? "" : s).replace(/\s+/g, " ").trim().slice(0, n);
  const visible = el => !!(el && (el.offsetWidth || el.offsetHeight || (el.getClientRects && el.getClientRects().length)));
  const attrVal = v => String(v).replace(/"/g, '\\"');
  const cssOf = el => {
    if (!el || !el.tagName) return null;
    const tag = el.tagName.toLowerCase();
    if (el.id) return "#" + CSS.escape(el.id);
    for (const a of ["data-testid", "data-message-author-role", "aria-label", "name", "role"]) {
      const v = el.getAttribute(a);
      if (v) return `${tag}[${a}="${attrVal(v)}"]`;
    }
    return tag;
  };
  const describe = (el, withText) => !el ? null : {
    css: cssOf(el), tag: el.tagName.toLowerCase(), id: el.id || null, testid: el.getAttribute("data-testid"),
    aria: el.getAttribute("aria-label"), role: el.getAttribute("role"), name: el.getAttribute("name"), type: el.getAttribute("type"),
    haspopup: el.getAttribute("aria-haspopup"), disabled: !!el.disabled, visible: visible(el),
    text: withText ? short(el.innerText || el.textContent, 40) : undefined,
  };
  const all = sel => { try { return [...document.querySelectorAll(sel)]; } catch (e) { return []; } };
  const find = list => { for (const s of list) { const els = all(s); if (els.length) return els; } return []; };
  const matchesAny = (el, list) => list.some(s => { try { return el.matches(s); } catch (e) { return false; } });
  const probeAll = () => Object.fromEntries(Object.entries(SEL).map(([k, list]) => [k, list.map(s => {
    const els = all(s), el = els[els.length - 1];
    return { selector: s, count: els.length, last: describe(el, k === "sendButton" || k === "stopButton" || k === "modelSwitcher") };
  })]));
  const modeButtons = () => all("header button, form button, [role=combobox], button[aria-haspopup]")
    .filter(b => { const t = short(b.innerText || b.getAttribute("aria-label"), 40); return t && MODE_RE.test(t); })
    .slice(0, 12).map(b => describe(b, true));

  const P = window.__ecoProbe = { running: true, json: null, report: null, menus: [] };
  let S, observer, timer, listeners = [];
  const seenMenus = new Set();

  const reset = () => {
    S = { sendAt: null, via: null, sendEl: null, modeAtSend: null, assistantBefore: 0, firstAssistantAt: null, assistantDesc: null,
          firstChangeAt: null, firstTokenAt: null, stopFirstAt: null, stopLastSeenAt: null, stopDesc: null, lastChangeAt: null,
          thought: null, thinkingLabel: null, done: false, lastThoughtScan: 0 };
    S.idle = probeAll(); S.modeAtStart = modeButtons();
  };
  const rel = t => (t == null || S.sendAt == null ? null : Math.round(t - S.sendAt));

  // --- menus (the mode picker's entries, if the user opens it) ---------------------------------------------------------
  const readMenus = node => {
    if (!node || node.nodeType !== 1) return;
    const menus = node.matches && node.matches('[role="menu"], [role="listbox"]') ? [node] : [...node.querySelectorAll('[role="menu"], [role="listbox"]')];
    for (const m of menus) {
      const items = [...m.querySelectorAll('[role^="menuitem"], [role="option"]')].slice(0, 16).map(i => ({
        text: short(i.innerText, 50), checked: i.getAttribute("aria-checked") || i.getAttribute("aria-selected") || i.getAttribute("data-state"),
        testid: i.getAttribute("data-testid"), role: i.getAttribute("role") }));
      const key = JSON.stringify(items);
      if (items.length && !seenMenus.has(key)) { seenMenus.add(key); P.menus.push({ container: describe(m, false), items }); console.log("[probe] saw a menu with", items.length, "entries"); }
    }
  };

  // --- sending -----------------------------------------------------------------------------------------------------------
  const start = (via, el) => {
    if (S.sendAt || S.done) return;
    S.sendAt = performance.now(); S.via = via; S.sendEl = describe(el, via === "click");
    S.assistantBefore = find(SEL.assistantMsg).length; S.modeAtSend = modeButtons();
    console.log("[probe] send detected via", via, "- wait for the reply to finish");
  };
  const onClick = e => { const b = e.target && e.target.closest && e.target.closest("button"); if (b && matchesAny(b, SEL.sendButton)) start("click", b); };
  const onKey = e => {
    if (e.key !== "Enter" || e.shiftKey || e.isComposing) return;
    const t = e.target;
    if (t && t.closest && (matchesAny(t, SEL.promptBox) || t.closest("form"))) start("enter", t);
  };
  document.addEventListener("click", onClick, true); document.addEventListener("keydown", onKey, true);
  listeners = [["click", onClick], ["keydown", onKey]];

  // --- DOM changes after sending ------------------------------------------------------------------------------------------
  observer = new MutationObserver(muts => {
    const now = performance.now();
    for (const m of muts) for (const n of m.addedNodes) readMenus(n);
    if (!S.sendAt || S.done) return;
    const ms = find(SEL.assistantMsg), last = ms[ms.length - 1];
    if (!last || ms.length <= S.assistantBefore) return;
    for (const m of muts) {
      if (last.contains(m.target)) { S.lastChangeAt = now; if (S.firstChangeAt == null) S.firstChangeAt = now; }
    }
  });
  observer.observe(document.body, { childList: true, subtree: true, characterData: true });

  const scanThought = () => {
    const root = document.querySelector("main") || document.body;
    const w = document.createTreeWalker(root, NodeFilter.SHOW_TEXT);
    let n, found = null, label = null;
    while ((n = w.nextNode())) {
      const t = n.nodeValue;
      if (!t || t.length > 80) continue;
      const m = THOUGHT_RE.exec(t);
      if (m) found = { text: short(t, 40), seconds: Number(m[1]), parent: describe(n.parentElement, true), grandparent: describe(n.parentElement && n.parentElement.parentElement, false) };
      else if (!label && /^\s*Thinking(?:…|\.{3})?\s*$/.test(t)) label = { text: short(t, 20), parent: describe(n.parentElement, false) };
    }
    if (found) S.thought = found;
    if (label && !S.thinkingLabel) S.thinkingLabel = label;
  };

  const finish = reason => {
    if (S.done) return;
    S.done = true;
    const ms = find(SEL.assistantMsg);
    const report = {
      probe_version: 1, when: new Date().toISOString(),
      page: location.origin + location.pathname.replace(/[0-9a-f]{8}-[0-9a-f-]{20,}/gi, "<id>"),
      viewport: [innerWidth, innerHeight], chrome: (navigator.userAgent.match(/Chrome\/[\d.]+/) || [null])[0],
      end_reason: reason,
      mode_buttons_at_start: S.modeAtStart, mode_buttons_at_send: S.modeAtSend, menus_seen: P.menus,
      sent_via: S.via, send_element: S.sendEl,
      candidates_idle: S.idle, candidates_at_end: probeAll(),
      stop_button: S.stopDesc, assistant_message: S.assistantDesc, assistant_nodes_after: ms.length, assistant_nodes_before: S.assistantBefore,
      thought_for: S.thought, thinking_label: S.thinkingLabel,
      timeline_ms_from_send: {
        first_assistant_node: rel(S.firstAssistantAt), first_dom_change_in_reply: rel(S.firstChangeAt), first_reply_text: rel(S.firstTokenAt),
        stop_button_first_seen: rel(S.stopFirstAt), stop_button_last_seen: rel(S.stopLastSeenAt), last_dom_change_in_reply: rel(S.lastChangeAt),
      },
    };
    P.report = report; P.json = JSON.stringify(report, null, 1);
    console.log("[probe] DONE (" + reason + "). Now type:  copy(__ecoProbe.json)   and paste it to Claude Code.");
    console.log(report);
  };

  const tick = () => {
    if (!S.sendAt || S.done) return;
    const now = performance.now();
    if (now - S.sendAt > 15 * 60 * 1000) return finish("gave up after 15 minutes");
    const stop = find(SEL.stopButton).find(visible);
    if (stop) { if (S.stopFirstAt == null) { S.stopFirstAt = now; S.stopDesc = describe(stop, true); } S.stopLastSeenAt = now; }
    const ms = find(SEL.assistantMsg), last = ms[ms.length - 1];
    if (last && ms.length > S.assistantBefore) {
      if (S.firstAssistantAt == null) { S.firstAssistantAt = now; S.assistantDesc = describe(last, false); }
      if (S.firstTokenAt == null && (last.textContent || "").trim().length > 0) S.firstTokenAt = now;
    }
    if (now - S.lastThoughtScan > 1000) { S.lastThoughtScan = now; scanThought(); }
    if (S.stopFirstAt != null && !stop && now - S.stopLastSeenAt >= 2000) { scanThought(); return finish("stop button gone for 2 s"); }
    if (S.stopFirstAt == null && S.firstTokenAt != null && S.lastChangeAt != null && now - S.lastChangeAt >= 4000) { scanThought(); return finish("no stop button seen; no change for 4 s"); }
  };
  timer = setInterval(tick, 250);

  P.again = () => { reset(); P.json = null; P.report = null; P.running = true; console.log("[probe] armed again: send a prompt"); };
  P.stop = () => { clearInterval(timer); observer.disconnect(); listeners.forEach(([t, f]) => document.removeEventListener(t, f, true)); P.running = false; console.log("[probe] stopped"); };

  reset();
  console.log("[probe] armed. Idle page: prompt box, send, mode picker found:",
    S.idle.promptBox.filter(c => c.count).map(c => c.selector), S.idle.sendButton.filter(c => c.count).map(c => c.selector),
    S.modeAtStart.map(b => b.text));
  console.log("[probe] now choose a mode, send a prompt, and wait for the reply to end.");
})();
