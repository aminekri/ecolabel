---
trigger: model_decision
description: >-
  Detailed EcoLabel project reference (from CLAUDE.md sections 1 and 3-9): product
  scope, dataset facts and derived JSON schemas, footprint and grading formulas,
  validated ML metrics, prompt classifier JS runner, thinking policy, answer-length
  predictor, tips, live meter logic, API endpoints, ChatGPT selector hints, README
  limitations, and withdrawn v1 claims. Load when building or verifying engine,
  extension, dashboard, notebooks, tests, or dataset updates.
---

# EcoLabel — Detailed Reference (from `CLAUDE.md` v2, audited)

> **Updated `2026-12-06`:** Numbers below reflect the regenerated `data/derived/*.json` tables from `artificialanalysis_cumulative_this_is_the_new_updated_data.csv` + verified Jegham et al. host factors (full old-vs-new comparison in `docs/csv_update_report.md`; pre-update backup in `data/derived_prev/`).

## 1. Product scope & judging

**EcoLabel is a real-time Nutri-Score (A–E) for prompts on `chatgpt.com`, delivered as a Chrome MV3 extension.** Feature letters: **D** = label, **B** = thinking advice, **E** (Python SDK) = optional.

| Moment | What the user sees | Computed |
|---|---|---|
| While typing (400 ms pause) | Predicted grade with range (e.g. `D (D–D)` / `E (E–E)`), CO₂ / water / seconds, task label; up to 2 tips: **mode tip** (`Switch to Instant: −82 % CO₂, ~5× faster`) and **length tip** (`Keep it under 100 words: −X %`). Show only if length saves ≥ 10 % or mode confidence ≥ 0.70 | In the browser |
| While ChatGPT answers | **Live meter**, every 0.5 s: seconds · Wh · g CO₂ · mL · grade climbing | In the browser |
| After the reply | **Measured** grade (+ `thought for N s` when shown) and `with Instant ≈ B` | Engine (`/api/measure`), offline fallback in JS |
| Toolbar popup | Today's totals and savings; paste-a-prompt tester (stage backup) | In the browser |
| Dashboard tab | Events, totals, savings, scale-up equivalents, **"AI on the dataset" panel** (greener-models finder, grouping, validation numbers) | Engine `/dashboard` |

- **Excluded by decision:** no eco-profile badge; no greener-model suggestion inside the chat (only in popup & dashboard when saving ≥ 30 %).
- **Jury requests (never cut):** "AI working on the dataset we gave you" → validated skill imputer, model grouping recovering reasoning models, greener-models finder, validated physical model, and honest checks.
- **Judging (100 pts):** usefulness 15 · innovation 20 · technical choices 15 · **implementation & demo 25** · storytelling 10 · slides 5 · presence 10.
- **Pre-selection:** public repo, README with run instructions, `requirements.txt` + `LICENSE`, working prototype, recorded demo, slides, theme fit, uses organisers' dataset.

## 2. Dataset facts & derived tables (`2026-12-06` update)

- **Source CSVs:** `data/raw/master_environmental_dataset.csv` (verified Jegham et al. datacenter factors & equivalence factors; backup in `data/derived_prev/`) + `data/raw/artificialanalysis_cumulative_this_is_the_new_updated_data.csv` (210,997 raw rows × 129 columns, 191 dates `2026-05-18`–`2026-12-06`, adapted via `scripts/dataset_adapter.py` and rebuilt via `scripts/build_tables.py`).
- **Unit of analysis:**
  - 7 of 191 snapshots are exact consecutive duplicates → **184 unique days** (**66,219** unique-day canonical rows on the 6 verified hosts).
  - **381** known-host models (**136 active** in the last 30 days ending `2026-12-06`).
  - Benchmarks have 1 value per model (135/136 active models have ≥ 4/10 of the 2026 Artificial Analysis benchmark suite; 75 complete 10/10).
  - Era 4 (`Nov 4–Dec 6`) lacks per-day P5–P95 columns; `seconds_range` uses the 30-day daily P25–P75 IQR.
- **Length categories:** Short 100 in / 300 out tokens · Medium 1k / 1k · Long 10k / 1.5k. Extra Long ignored.
- **Model-name parser** (`scripts/dataset_adapter.py` → `data/derived/model_names.json`, 0 unknown tags across 381 models):
  - `(...)`: reasoning level (`non-reasoning`/`minimal`/`low`/`medium`/`high`/`xhigh`/`max`, plus `with fallback` / `Low Effort`), host, version date, quant/speed tier (`FP8`/`FP4`/`Fast`/`Ultrafast`/`Flex`), or variant.
  - `[...]`: context window.
  - `is_reasoning_model` is data-driven (reasoning name/level or `ReasoningTime (s) > 0`; zero hand-picked model lists).
- **Formula (Eq. 1–2):**
  ```text
  seconds    = time_to_first_token + output_tokens / tokens_per_second   (or measured seconds)
  kW         = (GPU_kW * U + nonGPU_kW * U_non) * PUE                    U = U_min, U_max, or mean ("combined")
  E (Wh)     = seconds / 3600 * kW * 1000
  CO2 (g)    = E * CIF
  water (mL) = E / PUE * WUE_site + E * WUE_source
  ```
  Validated on 7,162 overlapping rows against `master_environmental_dataset.csv`: same-host median ratio **1.000** (`0.9997`, IQR `[0.894, 1.103]`); carbon identity **100 %**.
- **ChatGPT (OpenAI on Azure, Large):** `0.2027 Wh`, `0.0689 g CO₂`, `0.936 mL` per second (unchanged).
- **Updated site reference** (`site_reference.json`; `2026-12-06` active models, P25–P75 range):

| Site and mode | Dataset model | Short | Medium | Long |
|---|---|---|---|---|
| `chatgpt\|no_thinking` (Instant) | GPT-6.1 Terra (non-reasoning) | 0.49 g · 7.1 s · **B** (B–B) | 1.26 g · 18.3 s · C (C–C) | 1.82 g · 26.3 s · C (C–D) |
| `chatgpt\|thinking` | GPT-6.1 Terra (xhigh) | 2.70 g · 39.2 s · **D** (D–D) | 3.42 g · 49.6 s · D (D–D) | 3.92 g · 56.8 s · D (D–D) |
| `chatgpt\|thinking_extended` | GPT-6.1 Terra (max) | 12.22 g · 177.3 s · **E** (E–E) | 12.90 g · 187.2 s · E (E–E) | 13.38 g · 194.2 s · E (E–E) |
| `claude\|no_thinking` / `thinking` / `thinking_extended` | Claude Sonnet 5.5 (low / high / xhigh) | 0.30 g B / 0.77 g C / 1.89 g D | 0.62 g B / 1.08 g C / 2.21 g D | 0.85 g C / 1.31 g C / 2.43 g D |
| `deepseek\|no_thinking` / `thinking` | DeepSeek V4 Pro 0813 (non-reasoning / high) | 0.90 g B / 8.22 g E | 2.14 g D / 9.50 g E | 3.03 g D / 10.36 g E |

### Derived files (`data/derived/`)

| File | Key contents |
|---|---|
| `model_names.json` | parsed name fields for all 381 known-host models (JSON-clean, no bare `NaN`) |
| `host_factors.json` | `hosts[host]`, `power["<hardware>\|<size>"]`, `per_second_large[host]`, `formula_check` (incl. `new_csv_overlap`) |
| `grade_thresholds.json` | `co2_g = [0.463, 0.939, 1.84, 4.894]`, `water_ml = [3.83, 13.02, 28.26, 67.21]`, `rule`, `robustness_alt_window` |
| `site_reference.json` | `sites["site\|mode"].by_length[L] = {ttft_s, tok_s, seconds, seconds_range, co2_g, water_ml, grade, grade_range}` |
| `time_split.json` | per active model × length: `before_s`, `write_s`, `share_before`, `writing_wh_per_100_tokens`, `is_reasoning_model` |
| `thinking_value.json` | `families` (21 active ladders), `instant_vs_thinking_retention`, `co2_top_vs_lowest_level`, `policy`, `task_bench`, `prompt_task_to_bench` |
| `model_table.json` | 136 active models: parsed name, `group`, `footprint[L]`, `task_scores` (imputed flagged), `greener_alternatives[task]` (≥ 95 % quality, ≥ 30 % saving, `estimated` flag) |
| `ml_report.json` | dataset unit, formula check, imputer validation, grouping validation, finder stats, honest checks |
| `extension_tables.json` | `per_second[site]`, `thresholds`, `site_reference`, `writing_s_per_token`, `output_tokens`, `policy`, `policy_evidence`, `rules` |
| `docs/figures/` | `fig_energy_before_first_word.png`, `fig_co2_by_reasoning_level.png` |

## 3. Core logic

### 3.1 Grading (`engine/grading.py` & `extension/engine_logic.js`)

```text
co2_points   = searchsorted(thresholds.co2_g, co2, side="left")        # 0..4
water_points = searchsorted(thresholds.water_ml, water, side="left")   # 0..4
points       = floor((co2_points + water_points) / 2 + 0.5)            # round half up
waste        = +1 if >=95%-quality option saves >=50% CO2; +2 if >=80%; cap at 4
grade        = "ABCDE"[points]
range        = prediction -> grades at seconds_range (P25-P75); measurement -> grades at U_min and U_max
```

### 3.2 Prediction before sending

```text
task, confidence = classifier(prompt)
length           = length_predictor(prompt) with rule overrides
ref              = site_reference[site|mode][length]    # Auto -> range from no_thinking to thinking
seconds          = ref.seconds (range: ref.seconds_range)
footprint        = seconds * per_second[site]
```

- **Mode tip saving:** compare `site|thinking` vs `site|no_thinking` at the same length.
- **Length tip saving:** predicted answer tokens vs cap (100 words ≈ 130 tokens) → `Δseconds = Δtokens * writing_s_per_token` → `× per_second`. Show only if saving ≥ 10 % of predicted footprint.

### 3.3 Validated ML & dataset components (surface, do not rebuild)

| Component | Method | Validated result (`2026-12-06` update) |
|---|---|---|
| Physical model | Eq. 1–2 + host factors | Old CSV ratio 1.004; new CSV overlap (6,280 same-host rows) median ratio **1.000** (`0.9997`); carbon identity 100 % |
| Time before first word | Measured split (no regression) | GPT-6.1 Terra Medium: 12 % (non-reasoning), 15 % (low), 24 % (medium), 44 % (high), 70 % (xhigh), **93 % (max)** |
| Thinking value | Benchmarks per reasoning level (21 active ladders) | GPT-6.1 Terra Instant keeps HLE 34 %, science 46 %, CritPt 55 %, coding 72 %, long context 83 %, knowledge 85 %, tools 85 %, doc reasoning 87 % of `xhigh`; top vs lowest CO₂: 10.2× (Terra), 5.9× (Luna), 26.2× (Claude Sonnet 5.5) |
| Skill imputer | IterativeImputer + BayesianRidge (10 active 2026 benchmarks, 215 missing cells / 60 of 135 models) | Error **4.42 pts** (KNN **4.05**) vs **8.45** two-way additive, **13.30** column mean; LOO **3.92** (KNN **3.71**) vs two-way **8.12** |
| Model grouping | k-means on CO₂, TTFT, speed, intelligence (`n = 102`) | k = 2 (silhouette 0.321, median bootstrap ARI 0.85); **46/46 (100 %)** of Thinking-type are reasoning models; **7/7 (100 %)** non-reasoning models fall in Instant-type |
| Greener-models finder | Cosine similarity on imputed profiles; ≥ 95 % task score & ≥ 30 % CO₂ saving (`n = 135`) | Alternative found for **92.2 %** of (model, task) pairs; median saving **56.4 %**; **22.8 %** flagged `estimated` |
| Honest checks | Gradient boosting on model traits (`66,219` rows, `381` models) | Random rows R² **0.86** vs unseen models **0.78**; median error **37 %** vs **57 %** baseline → justifies live measurement |

### 3.4 Task classifier & thinking policy

- **7 labels:** `math`, `code`, `factual_hard`, `factual_simple`, `rewrite_translate`, `summarize_extract`, `writing_brainstorm`.
- **Model:** `TfidfVectorizer(analyzer="char_wb", ngram_range=(3,5), lowercase=True, sublinear_tf=True, max_features=20000)` + `LogisticRegression(max_iter=2000, class_weight="balanced")`.
- **Export:** `extension/model.json` (< 3 MB; currently 2.03 MB) `{ngram_range, vocabulary, idf, classes, coef, intercept, length:{coef, intercept}}`.
- **Label distinction:** `factual_hard` = multi-step reasoning / expert knowledge / proofs / multi-part analysis; `factual_simple` = direct lookup or straightforward explanation.
- **Policy:**
  - `math` → Thinking
  - `code` → Thinking if cues (code > 15 lines, error trace, `algorithm / optimise / debug`), else Instant
  - `factual_hard` → Thinking
  - `factual_simple`, `rewrite_translate`, `summarize_extract`, `writing_brainstorm` → Instant
  - Show mode tip only if `confidence >= 0.70` and `advice != current_mode` (both directions).
- **Verified JS runner:** `extension/classifier.js` matches Python `engine/classifier.py` (`tests/parity/parity.js` verifies 210/210 labels, max prob diff 1.4e-15).

### 3.5 Answer-length predictor

- Ridge on same TF-IDF features trained on WildChat first-turn answer log-tokens; map to Short / Medium / Long by nearest dataset size (300 / 1,000 / 1,500).
- **Rule overrides:** Long if input > ~6,000 words or `"detailed / essay / full report / complete code"`; Short if `"briefly / one sentence / in N words / yes or no"`. *(Open P1 decision: see `docs/ANTIGRAVITY_HANDOFF.md` §3 T20 regarding the Long-cue override accuracy.)*

### 3.6 Tips

- **Mode tip:** explain where to switch; never click site controls.
- **Length tip:** `"Keep it under 100 words."` when predicted length is Medium/Long, task not `code`/`math`, saving ≥ 10 %. Insert via `box.focus(); document.execCommand("insertText", false, " Keep it under 100 words.")`; fallback to clipboard ("Copied"); dispatch `input` event.

### 3.7 Live meter & end of reply

- Start on Enter (no Shift) in prompt box or send-button click.
- Every 500 ms: `elapsed * per_second.chatgpt` → grade.
- First token = first DOM mutation inside new assistant message.
- End = stop button disappears or 2 s idle (end time = last change).
- Parse `/Thought for (\d+)\s*s/` if present (`thinking_s`, resolves Auto mode).
- `POST /api/measure` via `background.js`, with JS offline fallback.

## 4. API & extension flow

- `GET /health`
- `POST /api/predict {text, site, mode}`
- `POST /api/measure {source, site, mode, ttft_s, total_s, thinking_s?, output_chars, task}` → stores event + returns `{energy_wh, co2_g, water_ml, grade, grade_range, saving_if_instant{co2_g, pct}, tips[]}`
- `GET /api/stats` (includes `scale_up`)
- `GET /api/ml` (`ml_report.json`)
- `GET /dashboard` (`engine/static/dashboard.html`)
- `POST /api/ask` (optional P3)
- Extension flow: `content.js` → `chrome.runtime.sendMessage` → `background.js` → `fetch("http://localhost:8000/...")`.

## 5. ChatGPT selectors (verify in T02 before T30–T34)

Original hints in `CLAUDE.md` §6 (`#prompt-textarea`, `button[data-testid="send-button"]`, `button[data-testid="stop-button"]`, `[data-message-author-role="assistant"]`, `[data-testid="model-switcher-dropdown-button"]`, `/Thought for (\d+)\s*s/`) did **not** match the logged-out page (`<textarea id="mobile-composer-prompt" name="prompt">`, `button[aria-label="Send message"][type=submit]`). Run `scripts/t02_probe.js` on a signed-in `chatgpt.com` session and record confirmed selectors in `extension/SELECTORS.md` and a single `SELECTORS` object.

## 6. Limitations to state in README & withdrawn v1 claims

- **State honestly:** browser timing includes network delay; current ChatGPT models may differ from dataset snapshot (live measurement needs time + host factors only); Auto mode unknown pre-send (shown as range, resolved post-reply); TTFT mixes thinking, queueing, and input reading; grade cut-offs are relative to dataset models; everyday-task quality comes from our own evaluation.
- **Withdrawn in v2 (do not reintroduce):** 3-point cost regression / "R² 0.96"; "writing costs the same per word"; 4-profile badge; unquantifiable "only the translation" and "remove verbosity" tips; hand-picked model-name lists.
