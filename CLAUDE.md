# CLAUDE.md — EcoLabel project brief for Claude Code (v2, audited)

You are the **implementation engineer** on a 3-person hackathon team. The person talking to you is **P1, the team lead**. Work through **`TASKS.md`** in order unless P1 says otherwise. Background for humans: `docs/PLAYBOOK.md` (older, written for the team) and `docs/SPECIFICATION.md` (the audited project specification). **Where they disagree, this file wins.**

**v2 (Dec 6, 01:50):** facts corrected after an audit; see §9 "What changed in v2". **Event:** MindShift 3.0, GDSC ENET'Com, 24-hour Data Science & AI hackathon, IIT Sfax, Dec 5–6, 2026. **Deadline:** top of `TASKS.md`.

---

## 1. What we are building

**EcoLabel is a real-time Nutri-Score (A–E) for prompts on chatgpt.com, delivered as a Chrome extension.** Feature letters used by the team: **D** = the label, **B** = thinking advice. E (Python SDK) is optional.

| Moment | What the user sees | Computed |
|---|---|---|
| While typing (400 ms pause) | Predicted grade with range (e.g. "D (D–D)" / "E (E–E)"), CO₂ / water / seconds, task label; up to 2 tips: the **mode tip** ("Switch to Instant: −82 % CO₂, ~5× faster") and the **length tip** ("Keep it under 100 words: −X %"). A tip shows only if it saves ≥ 10 % (length) or confidence ≥ 0.70 (mode) | In the browser |
| While ChatGPT answers | **Live meter**, every 0.5 s: seconds · Wh · g CO₂ · mL · grade climbing | In the browser |
| After the reply | **Measured** grade (+ "thought for N s" when shown) and "with Instant ≈ B" | Engine (`/api/measure`), offline fallback in JS |
| Toolbar popup | Today's totals and savings; paste-a-prompt tester (stage backup) | In the browser |
| Dashboard tab | Events, totals, savings, scale-up equivalents, **"AI on the dataset" panel** (greener-models finder, grouping, validation numbers) | Engine `/dashboard` |

**Not in the extension (decided):** no eco-profile badge; no greener-model suggestion inside the chat (it lives in the popup and the dashboard, only when it saves ≥ 30 %).

### Jury requests and how we meet them
1. **"AI working on the dataset we gave you"** → the validated skill imputer, the model grouping that recovers reasoning models, the greener-models finder, the validated physical model, and honest checks (§4.3). Shown on the dashboard panel and the slides. **Never cut.**
2. **"You may bring an open-source LLM"** → optional "Ask EcoLabel" (P3 priority).

### Judging (100 pts)
Usefulness 15 · innovation 20 · technical choices 15 · **implementation & demo 25** · storytelling 10 · slides 5 · presence 10. **Pre-selection:** public repo, README with run instructions, `requirements.txt` + `LICENSE`, working prototype, recorded demo, slides, theme fit, uses `master_environmental_dataset.csv`.

---

## 2. Non-negotiable rules

1. **Never invent or tune numbers.** Every number shown comes from `data/derived/*.json` (built by `notebooks/02_build_tables.ipynb`), a live measurement, or our evaluation results. Unknown → show "—".
2. **Never block sending** (no interception of Enter or the send button).
3. **Never click the site's controls.** Tips only explain, insert text into the prompt box, or copy to the clipboard.
4. **Privacy:** prompt text never leaves the browser. Only labels, timings and numbers go to the engine on `localhost:8000`.
5. **Simple stack:** the extension is plain JavaScript, Manifest V3, no bundler, no framework, no npm deps. The engine is FastAPI + stdlib `sqlite3`. The dashboard is one HTML file + Chart.js from `cdn.jsdelivr.net`.
6. **The extension works without the engine** (the same formula and grade rule in JS).
7. **Validation groups by model**, never random rows (random splits leak model identity across days: R² 0.89 vs 0.70 on unseen models).
8. **Read the CSV as UTF-8.** The τ² benchmark column name is non-ASCII (`𝜏²-Bench Telecom (Agentic Tool Use)`). Look it up by substring (`"Bench Telecom"`), never by retyping it.
9. Small, tested increments; report after each task (§10). Ask P1 before adding dependencies. P1 controls git.

---

## 3. The dataset: facts

- **Files:** `data/raw/master_environmental_dataset.csv` (organisers' dataset: verified Jegham et al. datacenter factors + equivalence factors, 59,921 usable rows × 109 columns, 82 models; pre-update tables backed up in `data/derived_prev/`) + updated Artificial Analysis cumulative scrape `data/raw/artificialanalysis_cumulative_this_is_the_new_updated_data.csv` (210,997 raw rows × 129 columns, 191 dates `2026-05-18`–`2026-12-06`, adapted via `scripts/dataset_adapter.py` and rebuilt via `scripts/build_tables.py`; full diff in `docs/csv_update_report.md`).
- **Origin:** *"How Hungry is AI?"* (Jegham et al., arXiv:2505.09598) physical model applied to daily Artificial Analysis latency and benchmark scrapes on the 6 hosts with verified datacenter factors (`Azure`, `Anthropic`, `Google`, `AWS`, `DeepSeek`, `xAI`).
- **Real unit of analysis (2026-12-06 update):**
  - 7 of 191 snapshots are exact copies of the previous day → **184 unique days** (**66,219** unique-day canonical rows across the 6 verified hosts).
  - **381** known-host models (**136 active** in the last 30 days ending `2026-12-06`).
  - **Benchmarks have 1 value per model** (135/136 active models have ≥ 4/10 of the 2026 Artificial Analysis benchmark suite; 75 complete 10/10).
  - Daily latency varies; for Era 4 (`Nov 4–Dec 6`, where Artificial Analysis dropped per-day P5–P95 columns), `seconds_range` uses the 30-day daily P25–P75 IQR.
- **Length categories:** Short 100 in / 300 out tokens · Medium 1k / 1k · Long 10k / 1.5k. Extra Long is ignored.
- **Model names** (parsed in `data/derived/model_names.json`, 0 unknown tags across 381 models):
  - `( )` holds reasoning level (`non-reasoning` / `minimal` / `low` / `medium` / `high` / `xhigh` / `max`, plus `with fallback` / `Low Effort`), host (`DeepSeek`, `Azure`, `AWS`, `Vertex`, `AI Studio`), version date (`June 2026`, `Nov`, …), quant/speed tier (`FP8`, `FP4`, `Fast`, `Ultrafast`, `Flex`), or variant (`Vision`, `ChatGPT`).
  - `[ ]` holds the context window.
  - Parsed fields: `family`, `reasoning_level`, `has_fallback`, `host_tag`, `version_tag`, `variant_tag`, `quant_tag`, `tier_tag`, `context_tag`, `is_reasoning_model` (data-driven: reasoning name/level or `ReasoningTime (s) > 0`; zero hand-picked model lists).
- **Formula** (the paper's Eq. 1–2):

```
seconds    = time to first token + output tokens / tokens per second         (or measured seconds)
kW         = (GPU_kW × U + nonGPU_kW × U_non) × PUE        U = U_min, U_max, or their mean ("combined")
E (Wh)     = seconds / 3600 × kW × 1000          CO₂ (g) = E × CIF          water (mL) = E / PUE × WUE_site + E × WUE_source
expected seconds = average over the 5 latency percentile pairs where present, else daily TTFT + tokens / speed
```

  On the old CSV, percentile-average energy equals dataset energy (median ratio **1.004**); cross-checked on 7,162 overlapping `(date, model, length)` rows between the new CSV and old CSV, same-host energy ratio median is **1.000** (`0.9997`, IQR `[0.894, 1.103]`).

- **ChatGPT = OpenAI on Azure, size Large:** **0.2027 Wh, 0.0689 g CO₂, 0.936 mL per second** of generation (unchanged).
- **Site reference** (`site_reference.json`; updated 2026-12-06 models, range = P25–P75):

| Site and mode | Dataset model | Short | Medium | Long |
|---|---|---|---|---|
| `chatgpt\|no_thinking` (Instant) | GPT-6.1 Terra (non-reasoning) | 0.49 g · 7.1 s · **B** (B–B) | 1.26 g · 18.3 s · C (C–C) | 1.82 g · 26.3 s · C (C–D) |
| `chatgpt\|thinking` | GPT-6.1 Terra (xhigh) | 2.70 g · 39.2 s · **D** (D–D) | 3.42 g · 49.6 s · D (D–D) | 3.92 g · 56.8 s · D (D–D) |
| `chatgpt\|thinking_extended` | GPT-6.1 Terra (max) | 12.22 g · 177.3 s · **E** (E–E) | 12.90 g · 187.2 s · E (E–E) | 13.38 g · 194.2 s · E (E–E) |
| `claude\|no_thinking` / `thinking` / `thinking_extended` | Claude Sonnet 5.5 (low / high / xhigh) | 0.30 g B / 0.77 g C / 1.89 g D | 0.62 g B / 1.08 g C / 2.21 g D | 0.85 g C / 1.31 g C / 2.43 g D |
| `deepseek\|no_thinking` / `thinking` | DeepSeek V4 Pro 0813 (non-reasoning / high) | 0.90 g B / 8.22 g E | 2.14 g D / 9.50 g E | 3.03 g D / 10.36 g E |

  ChatGPT mode tip, short query: **−82 % CO₂**, 39.2 → 7.1 s (**~5× faster**). Medium: **−63 %**, **~2×**. Extended short: **−96 %**, **~24×**.

### Derived files

| File | Key contents |
|---|---|
| `model_names.json` | parsed name fields for all 381 known-host models |
| `host_factors.json` | `hosts[host]`, `power["<hardware>\|<size>"]`, `per_second_large[host]`, `formula_check` (incl. `new_csv_overlap`) |
| `grade_thresholds.json` | `co2_g = [0.463, 0.939, 1.84, 4.894]`, `water_ml = [3.83, 13.02, 28.26, 67.21]`, `rule`, `robustness_alt_window` |
| `site_reference.json` | `sites["site\|mode"].by_length[L] = {ttft_s, tok_s, seconds, seconds_range, co2_g, water_ml, grade, grade_range}` |
| `time_split.json` | per active model × length: `before_s`, `write_s`, `share_before`, `writing_wh_per_100_tokens`, `is_reasoning_model` |
| `thinking_value.json` | `families` (21 active ladders incl. GPT-6.1 Terra, GPT-6.2, Claude 5.5, DeepSeek V4), `instant_vs_thinking_retention`, `co2_top_vs_lowest_level`, `policy`, `task_bench`, `prompt_task_to_bench` |
| `model_table.json` | per active model (136): parsed name, `group` (Thinking-type / Instant-type), `footprint[L]`, `task_scores` (imputed flagged), `greener_alternatives[task]` (≥ 95 % quality, ≥ 30 % saving, `estimated` flag) |
| `ml_report.json` | dataset unit, formula check, imputer validation, grouping validation, finder stats, honest checks |
| `extension_tables.json` | `per_second[site]`, `thresholds`, `site_reference`, `writing_s_per_token`, `output_tokens`, `policy`, `policy_evidence`, `rules` |
| `docs/figures/fig_energy_before_first_word.png`, `fig_co2_by_reasoning_level.png` | slide charts (updated 2026-12-06) |

---

## 4. The logic, exactly

### 4.1 Grade

```
co2_points = searchsorted(thresholds.co2_g, co2, side="left")   (0..4)     water_points likewise
points     = floor((co2_points + water_points)/2 + 0.5)                     # round half up
waste:     +1 if a ≥95 %-quality option saves ≥50 % CO₂; +2 if ≥80 %; cap 4
grade      = "ABCDE"[points]
range      = prediction → grades at seconds_range (P25–P75); measurement → grades at U_min and U_max
```

### 4.2 Prediction before sending

```
task, confidence = classifier(prompt)            length = length_predictor(prompt) with rule overrides
ref     = site_reference[site|mode][length]     (Auto mode → show the range from no_thinking to thinking)
seconds = ref.seconds   (range ref.seconds_range)       footprint = seconds × per_second[site]
```

- **Mode tip saving:** compare `site|thinking` vs `site|no_thinking` for the same length.
- **Length tip saving:** the predicted answer tokens vs the cap (e.g. 100 words ≈ 130 tokens) → Δseconds = Δtokens × `writing_s_per_token` → × `per_second`. Show only if the saving is ≥ 10 % of the predicted footprint. In Thinking mode it rarely is (the time before the first word dominates); in Instant mode it often is.

### 4.3 What's derived from the dataset (already built, surface it, don't rebuild)

| Component | What it is | Validated result (2026-12-06 update; see `docs/csv_update_report.md`) |
|---|---|---|
| **Physical model** | Formula + host factors | Reproduces `master_environmental_dataset.csv` energy (median ratio 1.004) and overlaps the updated CSV on 6,280 same-host rows at median ratio **1.000** (`0.9997`); carbon identity 100 % |
| **Time before the first word** | Measured split, no regression | GPT-6.1 Terra, Medium query: share of time before the first word = 12 % (non-reasoning), 15 % (low), 24 % (medium), 44 % (high), 70 % (xhigh), **93 % (max)** |
| **Thinking value by level** | Benchmarks per reasoning level, 21 active ladders | GPT-6.1 Terra Instant (`non-reasoning`) keeps HLE 34 %, science_reasoning 46 %, CritPt physics/math 55 %, coding 72 %, long_context 83 %, knowledge 85 %, tools 85 %, document_reasoning 87 % of Thinking (`xhigh`); top vs lowest CO₂ = **10.2×** (GPT-6.1 Terra), 5.9× (GPT-6 Luna), 6.4× (GPT-6.2 Sol), 26.2× (Claude Sonnet 5.5) |
| **Skill imputer (ML)** | IterativeImputer + BayesianRidge, 10 active 2026 benchmarks, fills 215 missing scores in 60 of 135 models | Error **4.42 pts** (KNN **4.05**) vs **8.45** two-way additive, **13.30** column mean. Leave-one-cell-out: **3.92** (KNN **3.71**) vs two-way **8.12** |
| **Model grouping (ML, unsupervised)** | k-means on CO₂, time to first token, speed, intelligence (`n = 102`) | Best k = 2 (silhouette 0.321, median bootstrap ARI 0.85); **46/46 (100 %)** of Thinking-type are reasoning models; **7/7 (100 %)** non-reasoning models fall in Instant-type alongside 49 fast low/medium-effort variants |
| **Greener-models finder** | Cosine similarity on imputed skill profiles; ≥ 95 % task score and ≥ 30 % CO₂ saving (`n = 135`) | Alternative found for **92.2 %** of (model, task) pairs; median saving **56.4 %**; **22.8 %** flagged "estimated" |
| **Honest checks** | Gradient boosting, footprint from model traits (`66,219` rows, `381` models) | Random rows R² **0.86** vs **unseen models 0.78**; unseen-model median error **37 %** vs **57 %** baseline: better, but still too imprecise per prompt, **so we measure live** |

**Never claim:** "R² 0.96", "writing costs the same per word", "4 ML models trained on your dataset", "4 eco-profiles". These were withdrawn (§9).

### 4.4 Task classifier and the thinking policy (B)

- **Labels (7):** `math`, `code`, `factual_hard`, `factual_simple`, `rewrite_translate`, `summarize_extract`, `writing_brainstorm`.
- **Training data:**
  - public labelled prompts: Dolly-15k (CC-BY-SA-3.0, by category), GSM8K (MIT), MBPP (CC-BY-4.0), MATH (MIT) for hard math;
  - **~1,500 real ChatGPT first-turn prompts from WildChat** (`allenai/WildChat-1M`, ODC-BY; English + French), labelled by you (Claude Code) with the definitions below and spot-checked by the team on 100.
- **Test set:** held-out **WildChat** prompts only (realistic), plus ~50 hand-written French prompts.
- **Model:** `TfidfVectorizer(analyzer="char_wb", ngram_range=(3,5), lowercase=True, sublinear_tf=True, max_features=20000)` + `LogisticRegression(max_iter=2000, class_weight="balanced")`.
- **Export:** `extension/model.json` `{ngram_range, vocabulary, idf, classes, coef, intercept, length:{coef, intercept}}`.
- **Label definitions:**
  - `factual_hard` = needs multi-step reasoning or expert knowledge (science, law, "why exactly", proofs, multi-part analysis);
  - `factual_simple` = lookup or explanation a well-read person answers directly.
- **The JS runner below is verified identical to scikit-learn** (labels 8/8, max probability difference 2.6e-7):

```javascript
function charWbNgrams(text, minN, maxN) {
  const words = text.toLowerCase().replace(/\s\s+/g, " ").split(/\s+/).filter(Boolean);
  const out = [];
  for (const raw of words) {
    const w = Array.from(" " + raw + " ");
    for (let n = minN; n <= maxN; n++) {
      let offset = 0;
      out.push(w.slice(offset, offset + n).join(""));
      while (offset + n < w.length) { offset++; out.push(w.slice(offset, offset + n).join("")); }
      if (offset === 0) break;
    }
  }
  return out;
}
function classify(model, text) {
  const [minN, maxN] = model.ngram_range;
  const counts = new Map();
  for (const g of charWbNgrams(text, minN, maxN)) { const idx = model.vocabulary[g]; if (idx !== undefined) counts.set(idx, (counts.get(idx) || 0) + 1); }
  const feats = []; let norm = 0;
  for (const [idx, c] of counts) { const v = (1 + Math.log(c)) * model.idf[idx]; feats.push([idx, v]); norm += v * v; }
  norm = Math.sqrt(norm) || 1;
  const scores = model.coef.map((row, k) => feats.reduce((s, [idx, v]) => s + row[idx] * (v / norm), model.intercept[k]));
  const m = Math.max(...scores); const exps = scores.map(s => Math.exp(s - m)); const z = exps.reduce((a, b) => a + b, 0);
  const probs = exps.map(e => e / z); const best = probs.indexOf(Math.max(...probs));
  return { label: model.classes[best], confidence: probs[best], probs };
}
```

**Thinking policy** (`extension_tables.json → policy`; ChatGPT Instant = `GPT-6.1 Terra (non-reasoning)`, Thinking = `GPT-6.1 Terra (xhigh)`):

| Task | Advice | Evidence |
|---|---|---|
| `math` | Thinking | CritPt physics/math: Instant keeps 55 % of Thinking's score (HLE: 34 %) |
| `code` | Thinking if cues (code > 15 lines, error trace, "algorithm / optimise / debug"), else Instant | Coding (FrontierCode 2.0 & Terminal-Bench 4.0): Instant keeps 72 % |
| `factual_hard` | Thinking | HLE: Instant keeps 34 %; Omniscience v1.1 accuracy: 85 % |
| `factual_simple`, `rewrite_translate`, `summarize_extract`, `writing_brainstorm` | Instant | No dataset benchmark → **our evaluation** is the evidence |

Show the mode tip only if confidence ≥ 0.70 and the advice ≠ the current mode. It works both ways ("hard math: Thinking is worth it").

### 4.5 Answer-length predictor

- **Model:** Ridge on the same TF-IDF features, trained on **WildChat** first turns: target = log(real ChatGPT answer length in tokens). Map to Short / Medium / Long by nearest dataset size (300 / 1,000 / 1,500).
- **Rule overrides (they win):**
  - Long if the input is > ~6,000 words, or "detailed / essay / full report / complete code";
  - Short if "briefly / one sentence / in N words / yes or no".
- **Report:** median absolute error in tokens and bucket accuracy on held-out WildChat.

### 4.6 Tips

| Tip | Trigger | Action |
|---|---|---|
| Mode tip | §4.4 | Explain where to switch (we never click) |
| Length tip: "Keep it under 100 words." | Predicted length Medium/Long, task not `code`/`math`, saving ≥ 10 % | Insert with `box.focus(); document.execCommand("insertText", false, " Keep it under 100 words.")`; if that returns false, copy to the clipboard and say "Copied". Then dispatch an `input` event |

### 4.7 Live meter and end of reply

- **Start** on Enter (no Shift) in the prompt box, or a send-button click.
- **Every 500 ms:** `elapsed × per_second.chatgpt` → grade (§4.1).
- **First token** = first DOM change inside the new assistant message.
- **End** = the stop button disappears, or 2 s with no change. End time = last change.
- **Parse** `/Thought for (\d+)\s*s/` if present (→ `thinking_s`; resolves Auto mode).
- **Then** `POST /api/measure` via `background.js`, with the offline fallback.

---

## 5. Architecture and layout

```
ecolabel/
├── CLAUDE.md  TASKS.md  README.md  LICENSE  requirements.txt  .gitignore  .env.example
├── data/raw/ (CSV, not committed)     data/derived/ (JSON tables, committed)     data/external/ (WildChat sample, labels)
├── notebooks/01_profiling.ipynb  02_build_tables.ipynb (v2, done)  03_train_prompt_models.ipynb  04_evaluation.ipynb
├── scripts/sync_extension_data.py
├── engine/  config.py footprint.py grading.py policy.py tips.py store.py api.py  static/dashboard.html
├── extension/ manifest.json background.js content.js classifier.js engine_logic.js popup.html popup.js styles.css
│              extension_tables.json model.json SELECTORS.md icons/
├── tests/   test_footprint.py test_grading.py test_api.py  parity/
├── eval/    prompts.jsonl run_eval.py results/
└── docs/    PLAYBOOK.md SPECIFICATION.md figures/
```

- **Engine API:**
  - `GET /health`
  - `POST /api/predict {text, site, mode}`
  - `POST /api/measure {source, site, mode, ttft_s, total_s, thinking_s?, output_chars, task}` → `{energy_wh, co2_g, water_ml, grade, grade_range, saving_if_instant{co2_g, pct}, tips[]}`, which also stores the event
  - `GET /api/stats`
  - `GET /api/ml` (= `ml_report.json`)
  - `GET /dashboard`
  - `POST /api/ask` (optional)
- **Extension flow:** `content.js` → `chrome.runtime.sendMessage` → `background.js` → `fetch("http://localhost:8000/...")`.

## 6. ChatGPT selectors: starting hints (verify in task T02)

| Element | Try first |
|---|---|
| Prompt box | `#prompt-textarea` |
| Send button | `button[data-testid="send-button"]` |
| Stop button | `button[data-testid="stop-button"]` |
| Assistant message | `[data-message-author-role="assistant"]` |
| Model / mode picker | `[data-testid="model-switcher-dropdown-button"]` (its text gives the mode) |
| Thinking time | text matching `/Thought for (\d+)\s*s/` |

Record the confirmed ones in `extension/SELECTORS.md`, and keep them in one `SELECTORS` object.

## 7. Commands

```bash
python -m venv .venv && source .venv/bin/activate        # Windows: .venv\Scripts\activate
pip install -r requirements.txt
jupyter nbconvert --to notebook --execute --inplace notebooks/02_build_tables.ipynb
python scripts/sync_extension_data.py
uvicorn engine.api:app --reload --port 8000               # /docs and /dashboard
pytest -q && node tests/parity/parity.js
# Chrome → chrome://extensions → Developer mode → Load unpacked → extension/
```

## 8. Limitations to state in the README

- Browser timing includes network delay, so it slightly over-estimates.
- Today's ChatGPT models are newer than the dataset's GPT-5; the measurement needs only time + host factors.
- Auto mode is unknown before sending, so we show a range and resolve it after the reply.
- Time to first token mixes thinking, queueing and input reading (called "thinking" only for reasoning models).
- Grade cut-offs are relative to the dataset's models.
- No dataset benchmark covers everyday tasks; our evaluation does.

## 9. What changed in v2 (do not reintroduce)

- **Removed:**
  - the 3-point cost regression and its "R² 0.96";
  - the "writing costs the same per word" claim;
  - the 4-profile badge;
  - the "only the translation" and "remove verbosity" tips (their savings can't be quantified).
- **Policy:** now compares **minimal vs medium** (ChatGPT's real choice). `factual_qa` is split into `factual_hard` (Thinking) and `factual_simple` (Instant).
- **Model names** are parsed into proper fields; no hand-picked lists.
- **Expected seconds** use the latency-percentile average; **prediction ranges** use P25–P75.
- **Greener finder:** ≥ 30 % saving rule plus an "estimated" flag.
- **Prompt models** are trained and tested on real ChatGPT prompts and answers (WildChat).

## 10. Reporting back to P1 after each task

1. Files built.
2. How to check: the exact command or click path, and what P1 should see.
3. Test results.
4. Assumptions and anything unverified.
5. The next task ID.

Keep it short.
