# EcoLabel: project specification for expert review

**Version 2 · Dec 6, 2026, 01:55 · MindShift 3.0 hackathon (GDSC ENET'Com, IIT Sfax), 24 h**

**What we ask of the reviewer:** check that each part is sound (data handling, models, validation, product logic), and answer the open questions in §13. Every number comes from `notebooks/02_build_tables.ipynb` (v2), run on the full dataset. §12 lists the mistakes we found in our own earlier work and how we fixed them.

---

## 1. Context and constraints

| Item | Detail |
|---|---|
| Challenge | Make LLM use more sustainable **without losing the quality users need**. It must use the provided dataset and show improvement **against a clearly defined baseline**. |
| Deliverables | Working prototype, public repo (README, run instructions, `requirements.txt`, licence), recorded demo, slides, list of external data |
| Scoring (100) | Usefulness 15 · innovation 20 · technical choices 15 · **implementation & demo 25** · storytelling 10 · slides 5 · presence 10 |
| Jury's requests | (1) "AI that works on the dataset we provided". (2) An open-source LLM from outside is allowed. |
| Team and time | 3 students, ~18 h of work left, laptops only, AI coding assistants allowed |

## 2. Problem, users, objective

**Problem.** ChatGPT users can't see what a prompt costs in energy, CO₂ and water. Their biggest lever is **Instant vs Thinking mode**: on the same short query, Thinking costs about 7.5× more CO₂ and time (§4).

**Users.**
- **Primary:** students and everyday ChatGPT users (Chrome extension).
- **Secondary:** developers (optional SDK).

**Product: EcoLabel**, a real-time A–E grade for prompts on chatgpt.com.
- **While typing:** a predicted grade + tips.
- **While ChatGPT answers:** a live meter.
- **After the reply:** the measured grade.
- **Everywhere:** a dashboard aggregating everything.

**Target, baseline, metrics.**
- **Target:** CO₂ per prompt (with water and waiting time as co-metrics), under a quality constraint (≥ 95 % of baseline quality per task).
- **Baseline:** Thinking mode for every prompt.
- **Metrics:**
  - % CO₂ / water / time avoided;
  - quality retained;
  - **harmful-advice rate**;
  - prompt-classifier accuracy on real prompts.

## 3. Data

### 3.1 Provenance
The organisers' `master_environmental_dataset.csv` is an export of **"How Hungry is AI? Benchmarking Energy, Water, and Carbon Footprint of LLM Inference"** (Jegham et al., arXiv:2505.09598).
- Latency, speed and benchmarks are scraped daily from Artificial Analysis.
- **The energy, carbon and water columns are computed by the paper's model**, not measured. ML that "learns" them partly re-learns that model.

### 3.2 The real unit of analysis

| Fact | Value | Implication |
|---|---|---|
| Rows | 59,921 (5 without energy dropped) | day × model × length |
| Copied snapshots | 172 of 402 are exact copies of the previous day | Removed: **42,400 rows on 230 unique days** |
| Models | 82; **65 active** after the 2026-01-07 Intelligence Index rescale | |
| Benchmark values per model | **1** | For quality, n ≈ 65 |
| Day-to-day variation (same model and length) | time to first token ±22 %, speed ±15 %, CO₂ ±18 % | Useful for **ranges**, not as new examples |
| Length categories | Short 100 / 300 tokens · Medium 1k / 1k · Long 10k / 1.5k (input / output) | Input and output change together |

**Leakage check:** gradient boosting predicting CO₂ from model traits gives **R² 0.89 with random rows**, but **0.70 on unseen models**. Every validation of ours **groups by model**.

### 3.3 Model-name parsing (all 82 models)
Parentheses mix different kinds of information, so we parse them with whitelists:

| Inside the brackets | Meaning |
|---|---|
| minimal / low / medium / high | **Reasoning level** (17 models: GPT-5 ×4, GPT-5 mini ×3, GPT-5 nano ×3, GPT-5.1, o3-mini, o4-mini, Grok 3 mini Reasoning ×4) |
| DeepSeek, Azure, AWS, Vertex, AI Studio | **Host** (all agree with the `Host` column: 0 mismatches) |
| Nov, Oct, … | **Version date** |
| Vision, ChatGPT | **Variant** |
| `[128k]` | **Context window** |

`is_reasoning_model` = named reasoning (level above minimal, o-series, R1, "Thinking", "Reasoning", "Speciale") + a documented list for models whose names carry no marker but behave as reasoning models: Grok 4, DeepSeek V3.2 (+Exp: ~54 s to first token), GPT-5.1, Gemini 2.5 Pro / Flash.

### 3.4 Cleaning and traps
- **Cleaning (formats only):** `"76%"` → 76, `"--"` → missing, Unicode minus → `-`, `"1,079"` → 1079. The file is read as UTF-8 (the τ² benchmark column has a non-ASCII name).
- **Traps handled:**
  1. the index rescale (quality only from ≥ 2026-01-07);
  2. frozen copies;
  3. benchmarks that exist in one era only, and empty columns (Chatbot Arena, APEX);
  4. a one-time host-factor change (2025-10-26);
  5. lengths measured over different periods per model (we take each model × length pair's own last 30 days);
  6. today's served models being newer than the dataset's.

### 3.5 What each part of the data is used for

| Columns | Used for |
|---|---|
| Host factors, power, utilisation | The formula: seconds → Wh, CO₂, water |
| Time to first token and speed, median **and P5–P95** | Expected seconds (percentile average); P25–P75 ranges; time-before-first-word split |
| Footprint columns | Grade cut-offs (quintiles); formula validation |
| **Reasoning level from `Model`** | Instant / Thinking mapping; the thinking-value table; the CO₂ multipliers per family |
| 10 new-era benchmarks (incl. factual knowledge, AA-Omniscience accuracy) | Task quality per model, the policy evidence, the imputer, the greener finder |
| Projection and equivalence columns | Dashboard scale-ups |
| **Not used:** old-era benchmarks, Chatbot Arena, APEX, MMMU (images), CritPt / GDPval (too sparse), Std columns (replaced by the percentiles they come from), Extra Long | |

## 4. The physical model (not ML), validated

```
seconds = time to first token + output tokens / speed        E = seconds/3600 × (GPU_kW·U + nonGPU_kW·U_non) × PUE × 1000
CO₂ = E × CIF        water = E/PUE × WUE_site + E × WUE_source        "combined" = U averaged between min and max scenarios
expected seconds = average over the 5 latency percentile pairs (P5 time + tokens/P95 speed, …, P95 time + tokens/P5 speed)
```

| Validation (42,400 unique-day rows) | Result |
|---|---|
| Carbon = energy × CIF | 100 % of rows |
| Our energy with medians only | median ratio 0.983 (IQR 0.938–1.004) |
| **Our energy with the percentile average** | **median ratio 1.004** (IQR 1.000–1.017) |

The paper averages over the latency distribution; time = tokens ÷ speed is convex in speed, so medians alone under-estimate slightly.

**ChatGPT = OpenAI on Azure (Large): 0.0689 g CO₂, 0.2027 Wh, 0.936 mL per second.** Reference values (Instant = GPT-5 minimal, Thinking = GPT-5 medium; range = P25–P75):

| | Short | Medium | Long |
|---|---|---|---|
| Instant | 0.39 g · 5.7 s · **B** | 1.11 g · 16.1 s · C | 1.52 g · 22.1 s · D (C–D) |
| Thinking | 2.96 g · 43.0 s · **E** (D–E) | 3.81 g · 55.3 s · E | 4.96 g · 71.9 s · E (D–E) |
| Extended thinking (GPT-5 high) | 6.25 g · 90.6 s · E | 7.47 g · 108.4 s · E | 7.48 g · 108.5 s · E |

## 5. Components derived from the dataset (audited)

### 5.1 A–E grade rule
- **Points:** position of CO₂ and of water among the dataset's **quintiles** over 191 model × length pairs (CO₂ 0.257 / 0.704 / 1.336 / 2.438 g; water 3.17 / 9.36 / 19.5 / 38.07 mL), then round-half-up of their mean.
- **Waste penalty:** +1 grade if a ≥ 95 %-quality option saves ≥ 50 % CO₂, +2 if ≥ 80 %.
- **Range:** P25–P75 times for predictions; min/max utilisation for measurements.
- **Robust:** another window moves the cut-offs by < 2 %.
- **Open:** the reference set is the dataset's models, not real usage (§13).

### 5.2 Time before the first word (measured, no regression)
Share of a query's time (= energy) before the first word, GPT-5, Medium query:

| minimal | low | medium | high |
|---|---|---|---|
| 7 % | 64 % | 83 % | **90 %** |

- For reasoning models this is mostly thinking.
- For others it's queueing, network and input reading. We say "thinking" only when `is_reasoning_model` is true.
- Chart: `fig_energy_before_first_word.png`.

### 5.3 Thinking value by reasoning level (benchmarks, not ML)
Every family with a level ladder (GPT-5, GPT-5 mini, GPT-5 nano). **The CO₂ of the top level ÷ the lowest: ×6.8 / ×9.2 / ×13.1.** ChatGPT's choice is **minimal vs medium**; here's the share of Thinking's score that Instant keeps (GPT-5):

| Math | Long context | Instruction following | Factual knowledge | Tool use | Science (GPQA) | Coding |
|---|---|---|---|---|---|---|
| 35 % | 34 % | 65 % | 72 % | 77 % | 80 % | 86 % |

**Conclusion:** on hard, benchmark-level tasks, Thinking always helps. **The dataset has no benchmark for everyday tasks** (translate, rewrite, summarise, simple questions). Advising Instant for those is backed **only by our evaluation** (§10). Chart: `fig_co2_by_reasoning_level.png`.

### 5.4 Skill imputer: ML, validated ✅
- **Task:** 65 models × 10 benchmarks, 79 missing scores in 21 models.
- **Method:** `IterativeImputer(BayesianRidge)`.
- **Validation:** on the 44 complete models.

| Method | MAE, 15 % hidden × 50 repeats | MAE, leave-one-cell-out |
|---|---|---|
| Column mean | 15.9 ± 1.4 | |
| Model's own mean | 19.0 ± 1.6 | |
| Two-way additive | 10.9 ± 0.9 | 10.4 |
| KNN (k = 5) | 6.3 ± 0.8 | 6.0 |
| **Iterative + BayesianRidge** | **6.5 ± 1.2** | **5.3** |

About 40 % lower error than the strongest simple baseline; on par with KNN (best on leave-one-out).

### 5.5 Model grouping: unsupervised ML ✅
- **Method:** k-means on log CO₂, log time to first token, log speed, intelligence (51 models).
- **Choice of k:** silhouette is best at **k = 2** (0.44, against 0.39 at k = 4). k = 2 is stable (median bootstrap ARI 1.0, 10th percentile 0.58).
- **Validation against the parsed labels:** all **21/21** reasoning models fall in the "Thinking-type" group, along with 5 of 30 non-reasoning models (slow serving). ARI vs labels 0.64.
- **Used for:** a dashboard insight ("clustering on footprint alone rediscovers which models think").

### 5.6 Greener-models finder (similarity search, not trained)
- **Method:** cosine similarity of 10-benchmark profiles.
- **Rules:** a candidate must keep ≥ 95 % of the task score and save ≥ 30 % CO₂.
- **Results:** an alternative is found for **84 %** of (model, task) pairs; median saving **64 %**; **21 %** of picks are flagged "estimated" (they rely on imputed scores).
- **Shown in:** the popup and the dashboard only.

### 5.7 Honest check: predicting unseen models' footprints
- **Gradient boosting** with the parsed reasoning level: **43 %** median error on unseen models.
- **Simple baseline:** 52 %.
- **Conclusion:** better, but far too imprecise for a per-prompt grade. **That's why EcoLabel measures each reply live.**

## 6. Prompt-side ML (to train)

| | Task classifier | Answer-length predictor |
|---|---|---|
| Purpose | 7 labels: `math`, `code`, `factual_hard`, `factual_simple`, `rewrite_translate`, `summarize_extract`, `writing_brainstorm` | Predict the answer length (→ Short / Medium / Long) |
| Training data | Public labelled prompts (Dolly-15k, GSM8K, MBPP, MATH levels 4–5) **+ ~1,400 real ChatGPT prompts from WildChat** (ODC-BY), labelled by Claude Code from written definitions; the team spot-checks 100 (target ≥ 90 % agreement) | **20,000 real ChatGPT first turns from WildChat**: prompt → actual answer length |
| Method | TF-IDF char 3–5-grams + logistic regression; JSON export; plain-JS inference (~5 ms; parity with Python verified) | Ridge on the same features + explicit rule overrides |
| Test | **Held-out WildChat (400)** + ~50 hand-written French prompts; target ≥ 80 % accuracy | Held-out WildChat: median token error, bucket accuracy |
| How it avoids learning dataset style | Real prompts in both training and test; the test set is real prompts only | Real ChatGPT answers, not human-written ones |

## 7. Product features

| # | Feature | Computation | Uses |
|---|---|---|---|
| F1 | **Predicted label** (while typing) | classifier + length → reference seconds (percentile average, P25–P75 range) → formula → grade | §4, §5.1, §6 |
| F2 | **Mode tip (B)**, both directions | policy (§5.3; evaluation for everyday tasks) vs the current mode; shown if confidence ≥ 0.70; saving = Instant vs Thinking reference | §5.3, §6 |
| F3 | **Length tip** ("Keep it under 100 words: −X %") | predicted tokens vs the cap × seconds per token × cost per second; shown only if saving ≥ 10 % (rarely in Thinking mode, where 83–90 % of the energy comes before the first word) | §4, §5.2, §6 |
| F4 | **Live meter** | elapsed seconds × 0.0689 g/s (Azure), grade live | §4, §5.1 |
| F5 | **Measured grade** | measured time → formula → grade; reads "Thought for N s" | §4, §5.1 |
| F6 | **Dashboard** + "AI on the dataset" panel | events, totals, savings, equivalents; §5.2–5.7 results | §5 |
| F7 | **Popup** | totals; prompt tester; greener alternative (≥ 30 %, "estimated" flag) | §5.6 |
| F8 / F9 | Optional: SDK; "Ask EcoLabel" local LLM over the tables | | |

## 8. How everything links

```
  DATASET ─┬─ host factors, power ──────────────► FORMULA (§4) ──────────────┬─► F1 predicted grade
           ├─ latency + speed percentiles ──────► reference seconds, ranges ──┤   F4 live meter
           ├─ footprints (latest values) ───────► GRADE cut-offs (§5.1) ──────┤   F5 measured grade
           ├─ reasoning level (parsed names) ───► thinking table (§5.3) ──────┼─► F2 mode tip
           ├─ time to first token vs writing ───► time split (§5.2) ──────────┼─► F3 length tip
           ├─ 10 benchmarks ─► SKILL IMPUTER (ML) ─► greener finder (§5.6) ───┼─► F7 popup, F6 dashboard
           └─ footprint + speed + intelligence ─► GROUPING (ML, §5.5) ────────┘   F6 AI-on-dataset panel
  WILDCHAT + public prompts ─► TASK CLASSIFIER (ML) + LENGTH PREDICTOR (ML) ─► F1, F2, F3
```

## 9. Architecture
- **Offline notebooks → JSON tables.**
- **Engine:** FastAPI + SQLite on localhost (`/api/measure`, `/api/stats`, `/api/ml`, `/api/predict`, `/dashboard`).
- **Chrome extension:** Manifest V3, plain JS, on chatgpt.com.
  - The content script reads the prompt and mode, runs the classifier, prediction and tips, times the reply (first DOM change = first token; stop button gone or 2 s of silence = end) and runs the live meter.
  - The background script relays to the engine.
  - **Offline fallback:** the same logic in JS.
- **Privacy:** the prompt never leaves the browser.
- **Never blocks sending; never clicks site controls.**

## 10. Evaluation (the results slide)

- **Design:** paired. **Instant vs Thinking** (minimal vs medium) on prompts never used in training:

| Group | Prompts | Quality judged by |
|---|---|---|
| GSM8K math | 20 | auto-graded |
| Simple factual | 20 | blind pairwise judge, order randomised |
| Hard factual | 20 | blind pairwise judge, order randomised |
| Rewrite / translate | 20 | blind pairwise judge, order randomised |
| Summarise | 20 | blind pairwise judge, order randomised |

- **Policies:** always-Thinking (baseline) · EcoLabel advice · always-Instant (control).
- **Option A (API key):** a GPT-5-class API with reasoning effort minimal vs medium.
- **Option B (no key):** 15 prompts by hand on chatgpt.com, measured by the extension and judged by two team members.
- **Metrics:** % CO₂ / water / time saved; quality kept per task; harmful-advice rate (≤ 5 %); classifier accuracy on real prompts. **Paired bootstrap 95 % intervals.** Claims are limited to "on our test set".

## 11. Limitations
1. Footprints are **modelled** by the paper; we inherit its assumptions.
2. For quality, n ≈ 65 models, so only small-data methods.
3. Today's models are newer than the dataset's (the measurement only needs time + host factors; the thinking table describes the GPT-5 generation).
4. Auto mode is unknown before sending (we show a range, then resolve it).
5. Time to first token mixes thinking, queueing and input reading.
6. The grade is relative to the dataset's models.
7. The evaluation is small and partly LLM-judged.
8. **Existing tools:** ChatGPT carbon extensions (InferenceCarbon, AI Wattch, My AI Impact, GreenQuery, Eco Prompt) and EcoLogits estimate after the fact. Our differences:
   - advice **before** sending;
   - benchmark-backed mode advice;
   - live time-based measurement that captures hidden thinking;
   - a validated grade with ranges.

## 12. Corrections log

| v1 claim | Problem | v2 |
|---|---|---|
| "Cost regression, R² 0.96" | A line through 3 points per model | Replaced by the measured time split (§5.2) |
| "Writing costs the same per word" | An artefact of that fit | Withdrawn |
| Policy "Instant for factual questions; low ≈ high" | Compared the wrong levels; ChatGPT offers minimal vs medium | Corrected (§5.3): factual split into hard (Thinking) and simple (Instant, evaluated) |
| Reasoning levels picked by hand | Not systematic; parentheses also hold hosts, dates, variants | Whitelist parsing of all 82 names (§3.3) |
| Prediction from medians, range from utilisation | Medians under-estimate (convexity) | Percentile average (ratio 1.004), P25–P75 range |
| "Imputer halves the error" | Compared with the weakest baseline | 4 baselines; −40 % vs the strongest; on par with KNN |
| "4 eco-profiles" | Silhouette favours k = 2 | k = 2, validated against the reasoning labels (21/21) |
| "Recommender trained" | It's a similarity search | Renamed; ≥ 30 % rule; "estimated" flag |
| "Negative result: no gain on unseen models" | Ran without the parsed level | With levels: 43 % vs 52 %: better but too imprecise, so live measurement |
| Classifier on public datasets only | It could learn dataset style | Real WildChat prompts in training, and as the only test set |
| Length predictor on Dolly | Human answers ≠ ChatGPT answers | Real ChatGPT answer lengths (WildChat) |

## 13. Open questions for the reviewer
1. Is our "AI on the dataset" (imputer, grouping validated against reasoning labels, similarity finder, validated physical model, honest checks) convincing, or should we add the local LLM answering questions over the tables?
2. **Grade reference:** are quintiles over model × length pairs defensible, or should the cut-offs anchor to something else?
3. Is "time before the first word" a fair cost proxy for thinking (it includes queueing for non-reasoning models)?
4. Is Claude-Code labelling of ~1,400 WildChat prompts, with a 100-prompt human spot-check, acceptable training data?
5. Is the evaluation design (100 paired prompts, blind judge, bootstrap CIs) enough for a hackathon claim?
6. What would you cut to make the project simpler and more defensible in 18 hours?

## 14. Status
- **Done:**
  - cleaning, profiling, model-name parsing;
  - physical model + validation;
  - grade cut-offs;
  - reference times;
  - time split;
  - thinking table;
  - imputer, grouping, finder;
  - honest checks;
  - 2 charts.
- **Building now:** engine → WildChat sample + labels → prompt models → extension → dashboard → evaluation.
- **Optional:** SDK, local LLM assistant.
