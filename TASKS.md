# TASKS.md — EcoLabel backlog (v2, audited)

**Deadline:** `____________` · **Pitch length:** `____ min + ____ min Q&A` · **Submission:** `____________`
*(P1: fill these in. v2 of Dec 6, 01:50: data fixes done in notebook 02; prompt-model and evaluation plans updated. CLAUDE.md §9 lists what changed.)*

**Who:** `CC` = Claude Code · `P1` = team lead · `P2` = extension tester (chatgpt.com) · `P3` = product & pitch.
**Priority:** **P0** = the demo breaks without it · **P1** = needed for scoring · **P2** = strong nice-to-have · **P3** = optional.
**Status:** ⬜ todo · 🔄 in progress · ✅ done · ⛔ blocked. CC updates the status after each task.

## Milestones

| Checkpoint | When | Must be true |
|---|---|---|
| **CP1** | +4 h | Engine T10–T14 ✅ with tests; ChatGPT selectors confirmed (T02); badge visible on chatgpt.com (T30); WildChat sample downloaded (T19a) |
| **CP2** | +8 h | **End-to-end:** type → predicted grade → send → live meter → measured grade → dashboard event (T31, T32, T40). Prompt models trained (T20). **P3 records a rough demo.** Decide evaluation option A or B (T51) |
| **CP3** | +14 h | **Feature freeze:** tips (T33), popup (T34), AI-on-dataset panel (T50), evaluation results (T51), README + disclosure (T53) |
| **Ship** | deadline − 1 h | Pre-selection checklist ✅, submitted |

**Order for CC:** T10 → T11 → T12 → T13 → T14 → T22 → T19 → T20 → T21 → T30 → T31 → T32 → T40 → T33 → T34 → T50 → T15 → T52 → T53

---

## M0 · Setup (humans)

| ID | Pri | Owner | Task | Done when | Status |
|---|---|---|---|---|---|
| T00 | P0 | P1 | Public GitHub repo `ecolabel`; push this folder (CSV excluded); add P2, P3 | Link opens in incognito | ⬜ |
| T01 | P0 | P1 | CSV in `data/raw/`; venv; `pip install -r requirements.txt`; re-run notebook 02 | Same numbers as CLAUDE.md §3–4.3 | ⬜ |
| T02 | P0 | P2 (+CC) | ChatGPT site test in DevTools: prompt box, send, stop, mode picker text (Instant / Thinking / Auto), assistant message, "Thought for N s" | `extension/SELECTORS.md` with confirmed selectors + screenshot | ⬜ |
| T03 | P0 | P1 | Ask organisers: deadline, pitch length, submission, demo video rules | Header filled | ⬜ |

## M1 · Engine (CC), P0

| ID | Pri | Task | Files | Done when | Status |
|---|---|---|---|---|---|
| T10 | P0 | Config + loader for all `data/derived/*.json`; site → host/size map (`chatgpt → Azure/Large`) | `engine/config.py` | Loads the 9 tables | ✅ |
| T11 | P0 | `footprint(seconds, host, size)` with min/mid/max utilisation | `engine/footprint.py`, `tests/test_footprint.py` | `footprint(61.7,"DeepSeek")` ≈ 8.5 g; `footprint(1,"Azure")` ≈ 0.2027 Wh / 0.0689 g / 0.936 mL; percentile-average check on 200 random dataset rows: median ratio ≈ 1.00 | ✅ |
| T12 | P0 | `grade()` + ranges (CLAUDE.md §4.1) | `engine/grading.py`, `tests/test_grading.py` | ChatGPT Instant Short (0.39 g, 5.3 mL) → B; Thinking Short (2.96 g, 40.3 mL) → E; Llama 3.1 8B Short → A; waste +1/+2; cap E | ✅ |
| T13 | P0 | SQLite event store + `stats()` | `engine/store.py` | Totals correct on 3 fake events; DB gitignored | ✅ |
| T14 | P0 | FastAPI: `/health`, `/api/measure`, `/api/stats`, `/api/ml`, `/dashboard`, CORS | `engine/api.py`, `tests/test_api.py` | POST measure `{"source":"sdk","site":"chatgpt","mode":"thinking","ttft_s":36.5,"total_s":43.0,"output_chars":1200}` → ≈ 2.96 g, grade E, saving vs Instant ≈ 87 % | ✅ |
| T15 | P1 | `/api/predict` = the Python twin of the browser logic | `engine/policy.py`, `engine/tips.py`, `engine/classifier.py` | Same outputs as the extension on the parity prompts | ✅ |

## M2 · Prompt models (CC with P1), P0

| ID | Pri | Task | Files | Done when | Status |
|---|---|---|---|---|---|
| T19 | P0 | **WildChat sample:** download `allenai/WildChat-1M` (accept terms on Hugging Face if asked); keep first-turn user prompts + the assistant's answer length; English + French; drop toxic/redacted rows and prompts > 6,000 words. (a) 20,000 rows for the length model; (b) 1,800 rows to label | `data/external/wildchat_sample.parquet`, `scripts/get_wildchat.py` | File exists; licence (ODC-BY) noted in `DATA_DISCLOSURE.md` | ✅ |
| T19L | P0 | **Label the 1,800 prompts** with the 7 labels (CLAUDE.md §4.4 definitions) + `other` (dropped); P2/P3 spot-check 100 random labels; report the agreement % | `data/external/wildchat_labels.csv` | ≥ 90 % agreement on the spot-check (otherwise refine the definitions and relabel) | 🔄 |
| T20 | P0 | Notebook 03: (1) **task classifier** trained on public labelled prompts + WildChat labels (minus a held-out 400), MATH levels 4–5 → `math`, Dolly categories mapped; (2) **length regressor** on WildChat answer lengths. Export `extension/model.json` | `notebooks/03_train_prompt_models.ipynb`, `data/derived/prompt_models_report.json` | Report: accuracy + confusion matrix on the **held-out WildChat 400** (target ≥ 80 %) and on ~50 hand-written French prompts; length: median error in tokens + bucket accuracy; `model.json` < 3 MB | 🔄 **Built and run, target missed.** Held-out WildChat 400: **69.0 %** accuracy (95 % CI 64–73, majority baseline 44.8 %, macro-F1 0.48; target 80 %). French 56: 41.1 %. Tips only show at confidence ≥ 0.70: that covers 31 % of the held-out prompts, with 94.4 % label accuracy and 100 % correct Thinking/Instant group. Weak classes (few labelled examples): math recall 1/9, factual_hard 1/17. Length model: median error 150 tokens (baseline 238) but bucket accuracy 77.6 % = always-"Short" 77.9 %. `model.json` 2.03 MB. Details: `data/derived/prompt_models_report.json` |
| T21 | P0 | `classifier.js` (verified runner) + `engine_logic.js` (footprint, grade, prediction, tips) + node parity tests vs Python | `extension/*.js`, `tests/parity/` | 20/20 same label, prob diff < 0.01; same grades on 10 cases | ✅ Re-verified with the v2 model (T20): classifier 210/210 same label, max probability difference 1.4e-15; all 10 parity groups identical |
| T22 | P0 | `scripts/sync_extension_data.py` copies `extension_tables.json` (+ `model.json`) into `extension/` | script | Running it updates `extension/` | ✅ |

## M3 · Extension on chatgpt.com (CC writes, P2 tests), P0

| ID | Pri | Task | Done when | Status |
|---|---|---|---|---|
| T30 | P0 | MV3 skeleton: manifest (`https://chatgpt.com/*`, `http://localhost:8000/*`, web-accessible tables + model), background relay + offline fallback, `SELECTORS` from T02, badge near the send button | Badge visible, no console errors | 🔄 Built (`extension/manifest.json`, `background.js`, `styles.css`, `icons/`, `SELECTORS.md`); needs live reload test on signed-in `chatgpt.com` |
| T31 | P0 | **While typing:** 400 ms debounce, ≥ 15 chars, classify, length, mode from the picker (Auto → range), predicted grade + range + numbers (CLAUDE.md §4.2). Never blocks Enter | Translation prompt: Thinking → **D (D–D)**, Instant → **B** | 🔄 Built in `extension/content.js`; verify on signed-in `chatgpt.com` |
| T32 | P0 | **Live meter + measured grade** (CLAUDE.md §4.7), "with Instant ≈ …" comparison, offline fallback | Meter climbs during a Thinking reply; final grade; event on the dashboard; works with the engine stopped | 🔄 Built in `extension/content.js` + `background.js`; verify on signed-in `chatgpt.com` |
| T33 | P0 | **Tips:** the mode tip (both directions) + the length tip (≥ 10 % rule, insert or copy); grade recalculates after a change | Translation in Thinking: "Switch to Instant: −82 % CO₂, ~5× faster"; in Instant: the length tip with its % | 🔄 Built in `extension/content.js`; verify on signed-in `chatgpt.com` |
| T34 | P0 | **Popup:** today's totals + savings; paste-a-prompt tester (label, tips); greener alternative from `model_table` (≥ 30 %, "estimated" flag). Works offline | Works with no engine and no internet | ✅ Built (`extension/popup.html`, `popup.js`, sanitized `model_table_compact.json`) |

## M4 · Dashboard (CC + P3), P0

| ID | Pri | Task | Done when | Status |
|---|---|---|---|---|
| T40 | P0 | `engine/static/dashboard.html`: polls `/api/stats` every 2 s; cards (CO₂ / water / energy / saved); event table with Nutri-Score colours (A `#038141`, B `#85BB2F`, C `#FECB02`, D `#EE8100`, E `#E63E11`); scale-up box using the dataset's equivalence columns; one Chart.js chart | An extension event appears within 2 s | ✅ Checked in the browser pane against a demo DB: a posted event shows in 128–893 ms (polls every 1 s); empty state, engine stopped, Chart.js blocked all handled. Added `scale_up` to `/api/stats` (×1,000 / 1 million / 1 billion replies like the measured ones, dataset factors). `.claude/launch.json` has a `ecolabel-demo-db` config (port 8001, `engine/demo.db`) for rehearsals. T50 ("AI on the dataset" panel) is not in this page yet |

## M5 · Scoring (P1)

| ID | Pri | Owner | Task | Done when | Status |
|---|---|---|---|---|---|
| T50 | P1 | CC + P3 | **"AI on the dataset" panel** from `/api/ml`: imputer validation, grouping, greener finder, honest checks, the 2 figures, and Instant-keeps-% table | Every number matches `ml_report.json` / `thinking_value.json` | ✅ Added to `engine/static/dashboard.html` + `/figures/{filename}` route in `engine/api.py` |
| T51 | P1 | P1 (+CC) | **Evaluation (decide at CP2).** Compare **Instant vs Thinking** (minimal vs medium). Prompts never used in training: 20 GSM8K math (auto-graded), 20 **simple factual** + 20 **hard factual** (judged), 20 rewrite/translate, 20 summarise. Policies: always-Thinking baseline vs EcoLabel advice vs always-Instant. **A (API key):** GPT-5-class API with reasoning effort minimal vs medium (check current parameter names). **B (no key):** 15 prompts by hand on chatgpt.com, measured by the extension, judged side by side by 2 team members. Blind pairwise judge with randomised order. **Paired bootstrap 95 % intervals** | Table: % CO₂ / water / time saved, quality kept per task, harmful-advice rate (≤ 5 %), classifier accuracy | ⬜ |
| T52 | P1 | P1 + P2 | Calibrate `site_reference` for chatgpt with our measured medians → `site_reference_calibrated.json`; the extension prefers it | README says "calibrated with our measurements" | ⬜ |
| T53 | P1 | P3 (+CC) | README (incl. limitations, CLAUDE.md §8), `DATA_DISCLOSURE.md` (Dolly CC-BY-SA-3.0, GSM8K MIT, MBPP CC-BY-4.0, MATH MIT, **WildChat ODC-BY**, the paper), `.env.example` | Fresh-laptop test passes (T56) | ⬜ |
| T54 | P1 | P3 | Demo video: rough at CP2, final after CP3 | Link in README + submission | ⬜ |
| T55 | P1 | P3 | ~12 slides with numbers from `ml_report.json`, `thinking_value.json`, the evaluation; PDF export | Rehearsed 3× | ⬜ |
| T56 | P1 | P3 | Fresh-laptop install test from the README only | Works end to end | ⬜ |

## M6 · P2 nice-to-haves (after CP3)

| ID | Task | Status |
|---|---|---|
| T60 | Popup weekly summary + equivalents | ⬜ |
| T61 | Second site (claude.ai) | ⬜ |

## M7 · P3 optional

| ID | Task | Status |
|---|---|---|
| T70 | E: Python SDK + `study_bot.py` (needs an API key) | ⬜ |
| T71 | "Ask EcoLabel": local open-source LLM (Ollama) with tools over `data/derived` | ⬜ |

**Cut order if behind:** T71 → T70 → T61 → T60 → the dashboard chart (keep the table) → length-tip insertion (keep copy) → the length tip → live typing on the site (keep the popup + live meter + measured grade).
**Never cut:** T11, T12, T32, T50, T51 (option B at minimum), README / LICENSE / requirements, the demo video.

## Pre-selection checklist
- [ ] Public repo, link works in incognito
- [ ] README with install / run / reproduce
- [ ] `requirements.txt` + `LICENSE`
- [ ] Prototype runs on a fresh laptop
- [ ] Recorded demo (link in README + submission)
- [ ] Slides (+ PDF)
- [ ] Theme fit obvious
- [ ] README states the dataset use and the AI-on-dataset components
- [ ] No API keys in the repo
- [ ] Submitted ≥ 1 h before the deadline
