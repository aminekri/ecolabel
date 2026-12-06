/* Parity test: the browser logic (extension/classifier.js + extension/engine_logic.js) must give the same answers as the Python engine.
 *
 *   node tests/parity/parity.js
 *
 * The Python answers are in tests/parity/expected.json (made by tests/parity/make_fixtures.py from the real model and tables).
 * Checks, with the tolerances below:
 *   classifier  same top label for every text, probabilities and predicted answer length equal
 *   predict     the 26 parity prompts: the whole result (task, length, grades, advice, tips with their labels and savings) equal
 *   grading     same grade and points on the threshold boundaries and waste-penalty tiers
 *   footprint   same grades and grade ranges for 11 footprint cases (the browser uses the rounded per-second table: < 0.05 % apart)
 *   measure     the offline fallback of /api/measure gives the same grade, saving and tips
 *   fixed       number formatting identical to Python's f"{x:.nf}"
 *   length      the answer-length rules and model mapping, at their class boundaries; advised = the thinking-policy cues
 *   tips        the mode tip and the length tip for synthetic task / confidence / length (every kind, the 10 % rule, the 0.70 gate)
 * Exit code 0 = all equal, 1 = something differs (the first differences are printed).
 */
"use strict";
const fs = require("fs");
const path = require("path");

const ROOT = path.resolve(__dirname, "..", "..");
const C = require(path.join(ROOT, "extension", "classifier.js"));
const L = require(path.join(ROOT, "extension", "engine_logic.js"));
const readJson = (...p) => JSON.parse(fs.readFileSync(path.join(...p), "utf8"));
const model = readJson(ROOT, "extension", "model.json");
const tables = readJson(ROOT, "extension", "extension_tables.json");
const expected = readJson(__dirname, "expected.json");
const eco = L.create(tables, C);

const TOL_EXACT = { abs: 1e-9, rel: 1e-9 };      // same arithmetic on the same numbers (float noise only)
const TOL_ROUNDED = { abs: 1e-9, rel: 5e-4 };    // JS uses the per-second table rounded to 5 decimals, Python the full host tables

let failures = 0;
const sections = [];

// Deep comparison; returns the list of differences (path: expected vs got).
function diff(exp, got, tol, where = "$", out = []) {
  if (typeof exp === "number" && typeof got === "number") {
    if (!(Math.abs(exp - got) <= tol.abs + tol.rel * Math.max(Math.abs(exp), Math.abs(got)))) out.push(`${where}: expected ${exp}, got ${got}`);
  } else if (Array.isArray(exp) || Array.isArray(got)) {
    if (!Array.isArray(exp) || !Array.isArray(got) || exp.length !== got.length) out.push(`${where}: expected ${JSON.stringify(exp)}, got ${JSON.stringify(got)}`);
    else exp.forEach((v, i) => diff(v, got[i], tol, `${where}[${i}]`, out));
  } else if (exp !== null && typeof exp === "object" && got !== null && typeof got === "object") {
    for (const k of new Set([...Object.keys(exp), ...Object.keys(got)])) {
      if (!(k in exp)) out.push(`${where}.${k}: unexpected key (value ${JSON.stringify(got[k])})`);
      else if (!(k in got)) out.push(`${where}.${k}: missing (expected ${JSON.stringify(exp[k])})`);
      else diff(exp[k], got[k], tol, `${where}.${k}`, out);
    }
  } else if (exp !== got) out.push(`${where}: expected ${JSON.stringify(exp)}, got ${JSON.stringify(got)}`);
  return out;
}

function section(name, cases, check, summary) {
  const problems = [];
  cases.forEach((c, i) => {
    let d;
    try { d = check(c); } catch (e) { d = [`threw ${e.message}`]; }
    if (d.length) problems.push(`  #${i} ${JSON.stringify(c.text || c.args || c.x || c).slice(0, 90)}\n      ` + d.slice(0, 4).join("\n      "));
  });
  failures += problems.length;
  sections.push(`${problems.length ? "FAIL" : "ok  "} ${name.padEnd(11)} ${cases.length - problems.length}/${cases.length} identical${summary ? " · " + summary() : ""}`);
  if (problems.length) sections.push(problems.slice(0, 8).join("\n") + (problems.length > 8 ? `\n  ... and ${problems.length - 8} more` : ""));
}

// 1. classifier + length model, on every text ----------------------------------------------------------------------------------
let maxProb = 0, maxWords = 0, sameLabel = 0;
section("classifier", expected.classifier, (c) => {
  const got = C.classify(model, c.text), words = C.predictWords(model, c.text);
  if (got.label === c.label) sameLabel++;
  for (const k of Object.keys(c.probs)) maxProb = Math.max(maxProb, Math.abs(c.probs[k] - got.probs[k]));
  maxWords = Math.max(maxWords, Math.abs(c.words - words) / c.words);
  return diff({ label: c.label, confidence: c.confidence, probs: c.probs, words: c.words }, { label: got.label, confidence: got.confidence, probs: got.probs, words }, TOL_EXACT);
}, () => `${sameLabel}/${expected.classifier.length} same top label · max probability difference ${maxProb.toExponential(1)} · max words difference ${maxWords.toExponential(1)}`);

// 2. predict() on the parity prompts ------------------------------------------------------------------------------------------
section("predict", expected.predict, (c) => diff(c.result, eco.predict(c.text, c.site, c.mode, model), TOL_EXACT));

// 3. grading ------------------------------------------------------------------------------------------------------------------
section("grading", expected.grading, (c) => diff({ grade: c.grade, points: c.points }, { grade: eco.grade(c.co2_g, c.water_ml, c.waste), points: eco.gradePoints(c.co2_g, c.water_ml, c.waste) }, TOL_EXACT));

// 4. footprint (seconds -> grade) ---------------------------------------------------------------------------------------------
section("footprint", expected.footprint, (c) => {
  const fp = eco.footprint(c.seconds, c.site);
  const got = { energy_wh: fp.energy_wh, co2_g: fp.co2_g, water_ml: fp.water_ml, co2_range: fp.co2_range, water_range: fp.water_range,
    grade: eco.grade(fp.co2_g, fp.water_ml), grade_range: eco.gradeRange(fp.co2_range, fp.water_range) };
  const { site, seconds, energy_range, ...exp } = c;   // energy_range is not part of the browser table
  return diff(exp, got, TOL_ROUNDED);
});

// 5. measure() (offline fallback of /api/measure) ------------------------------------------------------------------------------
section("measure", expected.measure, (c) => diff(c.result, eco.measure(c.args), TOL_ROUNDED));

// 6. number formatting ----------------------------------------------------------------------------------------------------------
section("fixed", expected.fixed, (c) => diff(c.text, L.fixed(c.x, c.digits), TOL_EXACT));

// 6b. rules and tips, tested directly (independent of what the model happens to output) ------------------------------------------
section("length", expected.length_words.map((c) => ({ x: c.words, c, kind: "words" }))
  .concat(expected.length_tokens.map((c) => ({ x: c.tokens, c, kind: "tokens" })), expected.length), (c) => {
  if (c.kind === "words") return diff(c.c.class, eco.lengthClassFromWords(c.c.words), TOL_EXACT);
  if (c.kind === "tokens") return diff(c.c.class, eco.lengthClassFromTokens(c.c.tokens), TOL_EXACT);
  return diff(c.result, eco.lengthClass(c.text, c.predicted_words), TOL_EXACT);
});
section("advised", expected.advised, (c) => diff(c.result, eco.advisedMode(c.task, c.text), TOL_EXACT));
section("tips", expected.tips, (c) => diff(c.result, eco.preSendTips({ site: c.site, mode: c.mode, task: c.task, confidence: c.confidence, length: c.length, advised: c.advised }), TOL_EXACT));

// 7. things only the browser twin has to get right ------------------------------------------------------------------------------
const extra = [];
const noModel = eco.predict("Translate this to French: hello there my friend", "chatgpt", "thinking", null);
// without a model the length falls back to "Medium" and uses site_reference["chatgpt|thinking"].Medium
const wantNoModelGrade = tables.site_reference["chatgpt|thinking"].Medium.grade;
if (noModel.model_loaded !== false || noModel.task !== null || noModel.tips.length || !noModel.warnings.length || noModel.predicted.grade !== wantNoModelGrade) extra.push("predict without a model must still predict the footprint, with a warning and no tips");
for (const bad of [NaN, -1]) { let threw = false; try { eco.grade(bad, 1); } catch (e) { threw = true; } if (!threw) extra.push(`grade(${bad}) must throw`); }
if (eco.predict("hi", "chatgpt", "thinking_extended", model).predicted === null) extra.push("chatgpt|thinking_extended has a reference and must be predicted");
if (eco.predict("hi", "deepseek", "thinking_extended", model).predicted !== null) extra.push("deepseek|thinking_extended has no dataset reference: predicted must be null");
// loaded the way the extension loads them: as classic scripts that define globals (no `module`), in this order
const ctx = require("vm").createContext({ self: {} });
for (const f of ["classifier.js", "engine_logic.js"]) require("vm").runInContext(fs.readFileSync(path.join(ROOT, "extension", f), "utf8"), ctx, { filename: f });
if (!ctx.self.EcoClassifier || !ctx.self.EcoLogic) extra.push("classic-script load must define the globals EcoClassifier and EcoLogic");
else {
  const first = expected.predict[0], viaGlobals = ctx.self.EcoLogic.create(tables, ctx.self.EcoClassifier).predict(first.text, first.site, first.mode, model);
  const d = diff(first.result, viaGlobals, TOL_EXACT);
  if (d.length) extra.push("predict through the classic-script globals differs: " + d.slice(0, 2).join("; "));
}
const N_EXTRA = 6;
failures += extra.length;
sections.push(`${extra.length ? "FAIL" : "ok  "} ${"browser-only".padEnd(11)} ${N_EXTRA - extra.length}/${N_EXTRA} checks${extra.length ? "\n  " + extra.join("\n  ") : ""}`);

console.log(sections.join("\n"));
console.log(failures ? `\nPARITY FAILED (${failures} problem${failures > 1 ? "s" : ""})` : "\nPARITY OK: the browser logic gives the same answers as the Python engine");
process.exit(failures ? 1 : 0);
