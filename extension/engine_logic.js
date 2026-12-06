/* EcoLabel: the in-browser logic (CLAUDE.md v2, 4.1-4.7).  The JS twin of engine/{footprint,grading,policy,tips,predict,measure}.py.
 *
 *   const eco = EcoLogic.create(tables, EcoClassifier);   // tables = extension/extension_tables.json (after scripts/sync_extension_data.py)
 *   eco.predict(text, site, mode, model)                  // while typing: task, length, grade + range, thinking advice, the two tips
 *   eco.measure({site, mode, total_s, output_chars, task, thinking_s})   // after the reply (offline fallback of /api/measure)
 *   eco.grade(co2_g, water_ml), eco.footprint(seconds, site), ...
 *
 * RULES
 *  - Same inputs give the same grades as the Python engine: tests/parity/parity.js runs both on the same cases.  If you change a
 *    rule or a constant here, change engine/*.py too (and the other way round), then run `node tests/parity/parity.js`.
 *  - Output keys are snake_case, exactly like the engine's JSON, so the extension can use the engine's answer or this one.
 *  - Every number comes from extension_tables.json (built from the dataset) or from a measurement.  Nothing is invented here.
 *  - The prompt text is processed in memory and never stored or sent anywhere.
 *  - Browser timing includes network delay and rendering, so measured seconds slightly OVER-estimate server time (conservative).
 *
 * Plain JavaScript, no dependencies.  Loaded by content.js / popup.js as a classic script (global EcoLogic) and by Node (require).
 */
(function (root, factory) {
  if (typeof module === "object" && module.exports) module.exports = factory();
  else root.EcoLogic = factory();
})(typeof self !== "undefined" ? self : this, function () {
  "use strict";

  // ---- constants (engine/policy.py, engine/tips.py, engine/measure.py) --------------------------------------------------
  const DEFAULT_LENGTH = "Medium";   // only when neither a rule nor the length model can say (length_source = "default")
  const WORDS_PER_TOKEN = 0.75;      // rule of thumb for English (100 tokens ~ 75 words); not from the dataset
  const LONG_INPUT_WORDS = 6000;     // CLAUDE.md 4.5: an input of more than ~6,000 words is the dataset's "Long" case
  const CODE_LONG_LINES = 15;        // CLAUDE.md 4.4: code with more than 15 lines counts as a hard coding prompt
  const LENGTH_TIP_WORDS = 100;      // "Keep it under 100 words."
  const CHARS_PER_TOKEN = 4.0;       // ~4 characters per token (rule of thumb); only picks the length class of the "with Instant" comparison
  const MAX_TIPS = 2;
  const WASTE_TIERS = [[0.8, 2], [0.5, 1]];   // (minimum share of CO2 saved by a >= 95 %-quality alternative, extra points)
  const MODEL_MISSING = "classifier model not found (extension/model.json): train it with notebook 03 (T20); task, advice and tips are unavailable";

  const NUMBERS = { one: 1, two: 2, three: 3, four: 4, five: 5, six: 6, seven: 7, eight: 8, nine: 9, ten: 10 };
  const NUM = "(\\d{1,2}|" + Object.keys(NUMBERS).join("|") + ")";

  // length rules (matched on the lower-cased prompt)
  const WORDS_LIMIT = /\b(?:in|within|under|less than|fewer than|no more than|at most|max(?:imum)?(?: of)?) (\d{1,5}) words?\b/;
  const BULLETS = new RegExp("\\b" + NUM + " bullet(?:ed)?(?:[ -](?:points?|items?)|s)?\\b");
  const SHORT_CUES = /\bbrief(?:ly)?\b|\bone[- ]sentence\b|\bin (?:a|one|1) (?:sentence|line|word)\b|\byes[ \/]or[ \/]no\b/;
  const LONG_CUES = /\bdetailed\b|\bin (?:great |full |more )?detail\b|\bin[- ]depth\b|\bessays?\b|\bfull report\b|\bcomplete code\b|\bcomprehensive\b|\bstep[- ]by[- ]step\b/;
  // thinking-policy cues for code
  const ERROR_TRACE = /traceback \(most recent call last\)|\bstack ?trace\b|\bexception\b|\berror:|\bsegmentation fault\b|\bat \S+\(\S+:\d+\)|file ".+", line \d+/;
  const ALGORITHM_CUES = /\balgorithm|\boptimi[sz]|\bdebug/;
  const FENCE = /```[^\n`]*\n?([\s\S]*?)```/g;   // a fenced block; its first line (```python) is not code

  const LENGTH_PHRASE = "Keep it under " + LENGTH_TIP_WORDS + " words.";
  const NO_LENGTH_TIP_TASKS = ["code", "math"];   // a short answer would hurt these
  const TASK_LABELS = {
    math: "maths problems", code: "coding", factual_hard: "hard factual questions", factual_simple: "simple factual questions",
    rewrite_translate: "rewriting and translation", summarize_extract: "summaries and extraction", writing_brainstorm: "writing and brainstorming",
  };
  const MODE_NAMES = {   // how each site calls its modes; unknown combinations fall back to a generic name
    chatgpt: { no_thinking: "Instant", thinking: "Thinking", thinking_extended: "Thinking (extended)" },
    deepseek: { no_thinking: "standard mode", thinking: "DeepThink" },
    claude: { no_thinking: "standard mode", thinking: "extended thinking" },
  };
  const SITE_NAMES = { chatgpt: "ChatGPT", deepseek: "DeepSeek", claude: "Claude" };

  // ---- small helpers -----------------------------------------------------------------------------------------------------
  function bisectLeft(arr, x) { let n = 0; for (const c of arr) if (c < x) n++; return n; }    // cuts strictly below x
  function bisectRight(arr, x) { let n = 0; for (const c of arr) if (c <= x) n++; return n; }  // cuts below or equal to x

  // Python's f"{x:.{d}f}": same as toFixed except on an EXACT tie, where Python rounds half to even and toFixed rounds up.
  function fixed(x, d) {
    const a = Math.abs(x);
    let s = a.toFixed(d);
    const exact = a.toFixed(Math.min(100, d + 40));
    const dot = exact.indexOf(".");
    if (/^50*$/.test(exact.slice(dot + 1 + d))) {
      const kept = d === 0 ? exact.slice(0, dot) : exact.slice(0, dot + 1 + d);
      if (Number(kept.slice(-1)) % 2 === 0) s = kept;
    }
    return (x < 0 ? "-" : "") + s;
  }

  const wordCount = (text) => text.split(/[\s\x1c-\x1f\x85]+/).filter(Boolean).length;   // Python str.split()
  const splitLines = (text) => text.split(/\r\n|[\n\r\v\f\x1c\x1d\x1e\x85\u2028\u2029]/);   // Python str.splitlines()
  const modeName = (site, mode) => (MODE_NAMES[site] && MODE_NAMES[site][mode]) || mode.replace(/_/g, " ");
  // ChatGPT's choice is Instant vs Thinking: both reasoning levels (medium, high) count as "thinking"
  const thinkingFamily = (mode) => (mode === "thinking" || mode === "thinking_extended" ? "thinking" : mode);

  function create(T, C) {
    const PER_SECOND = T.per_second, RANGE = T.per_second_range || null, SITE_REF = T.site_reference, WRITING_S = T.writing_s_per_token;
    const OUTPUT_TOKENS = T.output_tokens, POLICY = T.policy, EVIDENCE = T.policy_evidence, RULES = T.rules;
    const MIN_CONFIDENCE = RULES.tip_min_confidence, LENGTH_TIP_MIN_SAVING = RULES.length_tip_min_saving;
    const CO2_CUTS = T.thresholds.co2_g, WATER_CUTS = T.thresholds.water_ml, GRADES = ["A", "B", "C", "D", "E"];
    const LENGTHS = Object.keys(OUTPUT_TOKENS);   // ["Short", "Medium", "Long"] = 300 / 1000 / 1500 output tokens in the dataset
    // a reply of N tokens belongs to the nearest dataset class: cut points = midpoints of 300 / 1000 / 1500
    const TOKEN_EDGES = LENGTHS.slice(0, -1).map((a, i) => (OUTPUT_TOKENS[a] + OUTPUT_TOKENS[LENGTHS[i + 1]]) / 2);
    const evidenceOf = (task) => (task && EVIDENCE[task] !== undefined ? EVIDENCE[task] : null);

    // ---- grading (engine/grading.py, CLAUDE.md 4.1) ----------------------------------------------------------------------
    function points(value, cuts) {
      if (!(value >= 0)) throw new Error("value must be a number >= 0, got " + value);   // also rejects NaN
      return bisectLeft(cuts, value);
    }
    function gradePoints(co2_g, water_ml, wasteSaving = 0) {
      let pts = Math.floor((points(co2_g, CO2_CUTS) + points(water_ml, WATER_CUTS)) / 2 + 0.5);   // round half up
      for (const [minSaving, extra] of WASTE_TIERS) { if (wasteSaving >= minSaving) { pts += extra; break; } }
      return Math.min(pts, GRADES.length - 1);
    }
    const grade = (co2_g, water_ml, wasteSaving = 0) => GRADES[gradePoints(co2_g, water_ml, wasteSaving)];
    const gradeRange = (co2Range, waterRange, wasteSaving = 0) =>
      [grade(co2Range[0], waterRange[0], wasteSaving), grade(co2Range[1], waterRange[1], wasteSaving)];

    // ---- footprint (engine/footprint.py): seconds x the site's per-second cost, as in CLAUDE.md 4.2 ---------------------------
    // The engine uses the full host/power tables; the browser only has the rounded per-second values (5 decimals), so its
    // numbers differ from the engine's by < 0.05 %.  The min/max-utilisation range needs per_second_range (added by the sync script).
    function footprintAt(seconds, site) {
      const ps = PER_SECOND[site];
      return { energy_wh: seconds * ps.energy_wh, co2_g: seconds * ps.co2_g, water_ml: seconds * ps.water_ml };
    }
    function footprint(seconds, site) {
      if (!(seconds >= 0)) throw new Error("seconds must be >= 0");
      const r = RANGE && RANGE[site];
      return Object.assign(footprintAt(seconds, site), {
        co2_range: r ? [seconds * r.co2_g[0], seconds * r.co2_g[1]] : null,
        water_range: r ? [seconds * r.water_ml[0], seconds * r.water_ml[1]] : null,
      });
    }

    // ---- reference footprint of a mode and answer length (engine/policy.py) -----------------------------------------------
    const secondsFor = (site, mode, length) => { const ref = (SITE_REF[site + "|" + mode] || {})[length]; return ref ? ref.seconds : null; };
    // grade_range = the grades at the two ends of seconds_range (P25-P75 of the daily snapshots)
    function footprintFor(site, mode, length) {
      const ref = (SITE_REF[site + "|" + mode] || {})[length];
      if (!ref) return null;
      const fp = footprintAt(ref.seconds, site), lo = footprintAt(ref.seconds_range[0], site), hi = footprintAt(ref.seconds_range[1], site);
      return {
        mode, length_class: length, seconds: ref.seconds, seconds_range: [ref.seconds_range[0], ref.seconds_range[1]],
        energy_wh: fp.energy_wh, co2_g: fp.co2_g, water_ml: fp.water_ml,
        grade: grade(fp.co2_g, fp.water_ml), grade_range: [grade(lo.co2_g, lo.water_ml), grade(hi.co2_g, hi.water_ml)],
      };
    }

    // ---- answer length (rules win over the model; CLAUDE.md 4.5) ----------------------------------------------------------
    const lengthClassFromTokens = (tokens) => LENGTHS[bisectRight(TOKEN_EDGES, tokens)];
    const lengthClassFromWords = (words) => lengthClassFromTokens(words / WORDS_PER_TOKEN);
    function bulletsCount(low) {
      const m = BULLETS.exec(low);
      return m ? (NUMBERS[m[1]] || parseInt(m[1], 10)) : null;
    }
    function lengthClass(text, predictedWords) {   // -> [class, source], source in rule | model | default
      const low = text.toLowerCase();
      if (wordCount(text) > LONG_INPUT_WORDS) return ["Long", "rule"];
      const m = WORDS_LIMIT.exec(low);
      if (m) return [lengthClassFromWords(parseInt(m[1], 10)), "rule"];
      const bullets = bulletsCount(low);
      if (SHORT_CUES.test(low) || (bullets !== null && bullets >= 1 && bullets <= 10)) return ["Short", "rule"];
      if (LONG_CUES.test(low)) return ["Long", "rule"];
      if (predictedWords !== null && predictedWords !== undefined) return [lengthClassFromWords(predictedWords), "model"];
      return [DEFAULT_LENGTH, "default"];
    }

    // ---- thinking policy (CLAUDE.md 4.4) ----------------------------------------------------------------------------------
    function codeNeedsThinking(text) {   // > 15 lines of code, an error trace, or "algorithm / optimise / debug"
      const low = text.toLowerCase();
      const fenced = Array.from(text.matchAll(FENCE), (m) => m[1]);
      const lines = (fenced.length ? fenced.flatMap(splitLines) : splitLines(text)).filter((ln) => ln.trim() !== "");
      return lines.length > CODE_LONG_LINES || ERROR_TRACE.test(low) || ALGORITHM_CUES.test(low);
    }
    const policyMode = (task) => (task && POLICY[task] !== undefined ? POLICY[task] : null);   // thinking | thinking_if_cues | instant
    function advisedMode(task, text) {   // "thinking" | "no_thinking" | null (no task)
      const p = policyMode(task);
      if (p === null) return null;
      if (p === "thinking_if_cues") return codeNeedsThinking(text) ? "thinking" : "no_thinking";
      return p === "thinking" ? "thinking" : "no_thinking";   // "instant" -> the site's no_thinking mode
    }

    // ---- tips (engine/tips.py, CLAUDE.md 4.6) -------------------------------------------------------------------------------
    // the saving of generating for secondsAfter instead of secondsBefore: seconds x the site's per-second cost
    function savingOf(site, secondsBefore, secondsAfter) {
      const d = secondsBefore - secondsAfter, ps = PER_SECOND[site];
      return {
        co2_saving_pct: 100 * d / secondsBefore, co2_saving_g: d * ps.co2_g, water_saving_ml: d * ps.water_ml,
        energy_saving_wh: d * ps.energy_wh, seconds_before: secondsBefore, seconds_after: secondsAfter,
      };
    }
    // Switch mode: the policy's mode differs from the current one.  A saving, or "worth the extra energy" advice.
    function modeTip(site, mode, task, advised, length) {
      if (mode === "auto" || thinkingFamily(mode) === advised) return null;   // Auto: the mode is unknown before sending
      const sCur = secondsFor(site, mode, length), sNew = secondsFor(site, advised, length);
      if (!sCur || !sNew) return null;
      const name = modeName(site, advised), after = footprintFor(site, advised, length);
      const base = {
        id: "mode", action: { type: "tell_user", hint: "Choose " + name + " in the model picker" },
        mode_after: advised, grade_after: after ? after.grade : null,
      };
      if (sNew < sCur) {
        const sv = savingOf(site, sCur, sNew), speedup = sCur / sNew;
        let label = "Switch to " + name + ": −" + fixed(sv.co2_saving_pct, 0) + " % CO₂";
        if (speedup >= 1.5) label += ", ~" + Math.floor(speedup) + "× faster";   // rounded down: "at least ~N times", never an over-claim
        return Object.assign({}, base, { kind: "saving", label }, sv, { speedup });
      }
      return Object.assign({}, base, {
        kind: "advice", label: name + " is worth the extra energy for " + TASK_LABELS[task],
        co2_extra_pct: 100 * (sNew / sCur - 1), evidence: evidenceOf(task),
      });
    }
    // Add "Keep it under 100 words.": the predicted answer is long and writing it dominates the time
    function lengthTip(site, mode, task, length) {
      if (NO_LENGTH_TIP_TASKS.includes(task) || (length !== "Medium" && length !== "Long")) return null;
      const use = mode === "auto" ? "no_thinking" : mode;   // Auto: judged on the Instant slope, the lower bound
      const seconds = secondsFor(site, use, length), sPerToken = (WRITING_S[site + "|" + use] || {})[length];
      if (!seconds || !sPerToken) return null;
      const deltaTokens = OUTPUT_TOKENS[length] - LENGTH_TIP_WORDS / WORDS_PER_TOKEN;
      if (deltaTokens <= 0) return null;
      const saved = Math.min(deltaTokens * sPerToken, seconds);
      if (saved / seconds < LENGTH_TIP_MIN_SAVING) return null;
      const sv = savingOf(site, seconds, seconds - saved), after = footprintAt(seconds - saved, site);
      return Object.assign({
        id: "length", kind: "saving", label: "Add “" + LENGTH_PHRASE + "”: −" + fixed(sv.co2_saving_pct, 0) + " % CO₂",
        action: { type: "insert", phrase: LENGTH_PHRASE },
      }, sv, { length_after: "Short", grade_after: mode !== "auto" ? grade(after.co2_g, after.water_ml) : null });
    }
    // Up to 2 tips while typing: the mode tip first, then the length tip.  Needs a confident task.
    function preSendTips({ site, mode, task, confidence, length, advised }) {
      if (task === null || confidence < MIN_CONFIDENCE) return [];
      const out = [];
      if (advised !== null) { const tip = modeTip(site, mode, task, advised, length); if (tip) out.push(tip); }
      const tip = lengthTip(site, mode, task, length);
      if (tip) out.push(tip);
      return out.slice(0, MAX_TIPS);
    }

    // ---- prediction before sending (engine/predict.py) --------------------------------------------------------------------
    function rangePrediction(site, length) {   // ChatGPT Auto: the span between Instant and Thinking
      const modes = ["no_thinking", "thinking"].filter((m) => footprintFor(site, m, length));
      const fps = modes.map((m) => footprintFor(site, m, length));
      if (!fps.length) return null;
      const lo = fps.reduce((a, b) => (b.co2_g < a.co2_g ? b : a)), hi = fps.reduce((a, b) => (b.co2_g > a.co2_g ? b : a));
      return {
        mode: "auto", length_class: length, grade: null, grade_range: [lo.grade_range[0], hi.grade_range[1]],
        co2_g: null, water_ml: null, energy_wh: null, seconds: null,
        co2_g_range: [lo.co2_g, hi.co2_g],
        seconds_range: [Math.min(...fps.map((f) => f.seconds_range[0])), Math.max(...fps.map((f) => f.seconds_range[1]))],
        modes_considered: modes,
      };
    }
    // model = the parsed extension/model.json (or null: then only the footprint is predicted, with a warning)
    function predict(text, site, mode, model) {
      const warnings = [];
      let task = null, confidence = null, probs = null, feats = null;
      if (model) {
        feats = C.features(model, text);
        const cls = C.classify(model, text, feats);
        task = cls.label; confidence = cls.confidence; probs = cls.probs;
      } else warnings.push(MODEL_MISSING);

      const predictedWords = model ? C.predictWords(model, text, feats) : null;
      const [length, source] = lengthClass(text, predictedWords);

      const advised = advisedMode(task, text);
      const confident = task !== null && confidence >= MIN_CONFIDENCE;
      const recommended = confident ? advised : null;

      let predicted;
      if (mode === "auto") predicted = rangePrediction(site, length);
      else {
        predicted = footprintFor(site, mode, length);
        if (predicted === null) warnings.push("the dataset has no reference for " + site + " / " + mode + ": no footprint can be predicted");
      }
      return {
        task, task_confidence: confidence, task_probs: probs, length_class: length, length_source: source, predicted_words: predictedWords,
        recommended_mode: recommended, predicted, if_recommended: recommended ? footprintFor(site, recommended, length) : null,
        tips: preSendTips({ site, mode, task, confidence: confidence || 0.0, length, advised }),
        model_loaded: !!model, warnings,
      };
    }

    // ---- measured reply (engine/measure.py): the offline fallback of POST /api/measure ------------------------------------------
    const NO_SAVING = () => ({ mode: null, pct: 0.0, co2_g: 0.0, water_ml: 0.0, energy_wh: 0.0, grade: null, length_class: null, policy_approved: false, evidence: null });
    function resolveMode(mode, thinkingS) {   // ChatGPT "Auto" only reveals its mode after the reply: "Thought for N s" means it thought
      return mode !== "auto" ? mode : (thinkingS && thinkingS > 0 ? "thinking" : "no_thinking");
    }
    // what Instant would have saved: the MEASURED footprint `used` vs the dataset's reference for Instant at the same answer length
    function savingIfInstant(site, mode, task, tokens, used) {
      if (thinkingFamily(mode) === "no_thinking") return NO_SAVING();
      const length = lengthClassFromTokens(tokens), ref = footprintFor(site, "no_thinking", length);
      if (ref === null || used.co2_g <= 0 || ref.co2_g >= used.co2_g) return NO_SAVING();
      return {
        mode: "no_thinking", pct: 100 * (1 - ref.co2_g / used.co2_g), co2_g: used.co2_g - ref.co2_g, water_ml: used.water_ml - ref.water_ml,
        energy_wh: used.energy_wh - ref.energy_wh, grade: ref.grade,   // "with Instant this would have been ~X"
        length_class: length, policy_approved: policyMode(task) === "instant", evidence: evidenceOf(task),
      };
    }
    function measureTips({ site, mode, task, tokens, saving: sv }) {   // up to 3 short tips: thinking advice (both ways), then length
      const tips = [], label = TASK_LABELS[task] || null, pol = policyMode(task), evidence = evidenceOf(task);
      if (sv.mode && sv.policy_approved) {
        tips.push("For " + label + ", " + modeName(site, sv.mode) + " is enough: about " + fixed(sv.pct, 0) + " % less CO₂ (" +
          fixed(sv.co2_g, 2) + " g saved on this reply). Evidence: " + evidence + ".");
      } else if (pol === "thinking" && thinkingFamily(mode) === "no_thinking") {
        tips.push("For " + label + ", " + modeName(site, "thinking") + " is worth the extra energy. Evidence: " + evidence +
          ". Double-check this answer or retry with it.");
      } else if ((pol === "thinking" || pol === "instant") && thinkingFamily(mode) === (pol === "thinking" ? "thinking" : "no_thinking")) {
        tips.push(modeName(site, mode) + " is the right mode for " + label + ". Evidence: " + evidence + ".");
      }
      const sPerToken = (WRITING_S[site + "|" + mode] || {})[lengthClassFromTokens(tokens)];
      if (sPerToken && tokens >= OUTPUT_TOKENS.Medium) {
        tips.push("Long answers add up: about " + fixed(100 * sPerToken * PER_SECOND[site].energy_wh, 2) + " Wh per 100 tokens on " +
          (SITE_NAMES[site] || site) + " " + modeName(site, mode) + ". Ask for a shorter answer when you can.");
      }
      return tips;
    }
    function measure({ site, mode, total_s, output_chars = 0, task = null, thinking_s = null }) {
      mode = resolveMode(mode, thinking_s);
      const tokens = output_chars / CHARS_PER_TOKEN;
      const fp = footprint(total_s, site);
      const sv = savingIfInstant(site, mode, task, tokens, fp);
      const waste = sv.policy_approved ? sv.pct / 100 : 0.0;   // share of CO2 a policy-approved alternative would have saved
      const pts = gradePoints(fp.co2_g, fp.water_ml, waste), plainPts = gradePoints(fp.co2_g, fp.water_ml);
      return {
        site, mode, seconds: total_s, energy_wh: fp.energy_wh, co2_g: fp.co2_g, water_ml: fp.water_ml,
        grade: GRADES[pts], grade_range: fp.co2_range ? gradeRange(fp.co2_range, fp.water_range, waste) : null, waste_penalty: pts - plainPts,
        output_tokens: tokens, saving_if_instant: sv, tips: measureTips({ site, mode, task, tokens, saving: sv }),
      };
    }

    return {
      predict, measure, grade, gradePoints, gradeRange, footprint, footprintAt, footprintFor, secondsFor,
      lengthClass, lengthClassFromWords, lengthClassFromTokens, advisedMode, codeNeedsThinking, policyMode,
      preSendTips, modeTip, lengthTip, measureTips, savingIfInstant, resolveMode, modeName, thinkingFamily,
    };
  }

  return {
    create, fixed, wordCount, bisectLeft, bisectRight,
    constants: { DEFAULT_LENGTH, WORDS_PER_TOKEN, LONG_INPUT_WORDS, CODE_LONG_LINES, LENGTH_TIP_WORDS, CHARS_PER_TOKEN, MAX_TIPS, MODEL_MISSING },
  };
});
