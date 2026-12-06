# EcoLabel: handoff to Antigravity

Written on Dec 6, 2026 (about 03:30 local) by Claude Code, which built everything marked ✅ below. The human is **P1, the team lead**. P1 controls git. P2 tests the extension on chatgpt.com. P3 does product and pitch.

Read in this order: this file, then `CLAUDE.md` (the audited build brief; **where files disagree, CLAUDE.md wins**), then `TASKS.md` (backlog and statuses). `docs/SPECIFICATION.md` and `docs/PLAYBOOK.md` are older background; `EcoLabel_Team_Playbook.md` is obsolete.

## 1. What the project is

**EcoLabel is a real-time Nutri-Score (A to E) for prompts on chatgpt.com**: a Chrome Manifest V3 extension (plain JavaScript, no bundler, no npm dependencies) plus a local FastAPI + SQLite engine (`localhost:8000`) plus a dashboard page. Event: MindShift 3.0 (GDSC ENET'Com), a 24-hour hackathon at IIT Sfax, Dec 5-6, 2026. The deadline line in `TASKS.md` is still blank (P1 fills it in).

Jury: usefulness 15, innovation 20, technical choices 15, **implementation and demo 25**, storytelling 10, slides 5, presence 10. Pre-selection needs a public repo, a README with run instructions, `requirements.txt`, `LICENSE`, a working prototype, a recorded demo, slides, and use of the organisers' dataset.

Non-negotiable rules (full list in CLAUDE.md section 2): never invent or tune numbers (every number comes from `data/derived/*.json`, a live measurement, or our own evaluation; unknown shows "—"); never block sending and never click the site's controls; prompt text never leaves the browser; extension = plain JS, engine = FastAPI + stdlib sqlite3; the extension must work without the engine; validate by model, never by random rows; read the CSV as UTF-8 and look the tau-squared column up by the substring "Bench Telecom"; small tested increments; **ask P1 before adding a dependency**.

## 2. Set the repo up for Antigravity (do this first)

The project was set up for Claude Code. Please:

1. **Check Antigravity's current conventions** (project rules, workflows, skills, `AGENTS.md` / `GEMINI.md`, `.agent/` folders) in its docs or settings. Claude Code could not verify them, so do not trust any guess here.
2. Create the supported instruction files **from CLAUDE.md** without deleting it. Keep an always-on rule short (the non-negotiable rules, the Windows and command notes below, the report format). Put the long reference facts (CLAUDE.md sections 3 to 4.7) where they load on demand, so the context is not flooded.
3. Add workflows or equivalents for: run the tests (`pytest` + parity + sync check); sync extension data; start the engine; send P1 a task report in the format of CLAUDE.md section 10 (files built, how to check, test results, assumptions and anything unverified, next task id; keep it short).
4. Replace the Claude-only pieces: `.claude/launch.json` (two dev-server entries: the engine on port 8000 and a demo database on port 8001) becomes documented commands; the Claude task-list and wrap-up tools have no equivalent, so use Antigravity's own task list.
5. Run the checks in section 7 to confirm the environment works before touching anything else.

## 3. Status of the work

Tests now: `pytest -q` gives **243 passed, 2 xfailed**; `node tests/parity/parity.js` gives **PARITY OK** (classifier 210/210 identical labels, max probability difference 1.4e-15); `python scripts/sync_extension_data.py --check` is OK. The two xfails are deliberate and documented (see T20).

### Done ✅
| Task | What exists |
|---|---|
| T10-T14 | `engine/`: `config.py` (loads every `data/derived/*.json`), `footprint.py`, `grading.py` (CLAUDE.md 4.1), `store.py` (SQLite event store, `stats()`; env `ECOLABEL_DB` overrides the file), `measure.py`, `api.py` (`/health`, `/api/predict`, `/api/measure`, `/api/stats` incl. `scale_up`, `/api/ml`, `/dashboard`, `/docs`) |
| T15 | `policy.py` (thinking policy, length rules), `tips.py`, `classifier.py` (Python runner of `extension/model.json`), `predict.py` |
| T19 | WildChat sample: `scripts/get_wildchat.py` writes `data/external/wildchat_sample.parquet` (git-ignored, 20,000 first-turn prompts with answer lengths); licences in `DATA_DISCLOSURE.md` |
| T21 | `extension/classifier.js` and `extension/engine_logic.js`: the browser twin of the engine; `tests/parity/` proves the answers are identical |
| T22 | `scripts/sync_extension_data.py` copies `extension_tables.json` and `model.json` into `extension/` |
| T40 | `engine/static/dashboard.html`: polls `/api/stats` every second; grade strip, totals, one Chart.js chart, event table, scale-up box. Checked in a browser against a demo database |

### Built but not closed 🔄
- **T19L, labels.** All 1,800 WildChat prompts are labelled by Claude (`data/external/wildchat_labels.csv`, rules in `data/external/LABELING_GUIDE.md`). A human spot-check of 100 is still owed: P2 or P3 fill the `your_label` column of `data/external/wildchat_spotcheck_blank.csv`, then run `python scripts/check_labels.py FILLED.csv` (target 90 % agreement).
- **T20, prompt models** (`notebooks/03_train_prompt_models.ipynb`, report `data/derived/prompt_models_report.json`, model `extension/model.json`, 2.03 MB, 7 task labels). **The accuracy target was missed:** held-out WildChat 400 = **69.0 %** (95 % CI 64-73; always-commonest-label = 44.8 %; target was 80 %). The 56 hand-written French prompts score 41.1 %. When the model is at least 70 % confident, which is the only time a tip shows, it covers 31 % of prompts and is right 94.4 % of the time (Thinking/Instant group 100 % right). Weak classes: math (recall 1 of 9) and `factual_hard` (1 of 17), because they have 30 and 50 training rows; only 100 of the 1,800 labelled prompts are French. The public datasets and our templates lost in cross-validation, so the shipped model uses only the WildChat labels. P1 chose to move on rather than label more (the lever that the ablation supports). Length model: median error 150 tokens (a constant guess gives 238), but bucket accuracy 77.6 % equals always answering "Short" (77.9 %). **Open decision for P1:** the CLAUDE.md 4.5 rule that forces "Long" for cues such as "detailed / essay / step-by-step / comprehensive" is right on only 15 % of 127 test prompts (real answers there: median 790 tokens; 35 % Short, 50 % Medium, 15 % Long); the model alone is right on 48 %. The rule was not changed. The 2 xfail tests record the missed 80 % target and the math prompt "Solve 3x + 5 = 20 for x" (predicted `factual_simple` at 0.40 confidence, below the 0.70 gate).

### Blocked ⛔ on T02 (ChatGPT selectors), then not started ⬜
- **T02** (P2 plus a helper): confirm the real chatgpt.com selectors. What is known: on the **logged-out** page the hints in CLAUDE.md section 6 do **not** exist (no `#prompt-textarea`, no `data-testid="send-button"`); the composer was `<textarea id="mobile-composer-prompt" name="prompt">` and the send button `button[aria-label="Send message"][type=submit]`. The signed-in page, the Instant / Thinking / Auto picker and "Thought for N s" are **unverified**. `scripts/t02_probe.js` is a paste-into-DevTools probe (instructions in its header; it reads only element names, button labels and timings, never prompt or reply text; tested on a mock page only). It was never run on the real signed-in site: P1 started signing in to ChatGPT in Claude's built-in browser pane, unfinished. An Antigravity browser agent with a signed-in Chrome profile could do it. Output goes to `extension/SELECTORS.md`.
- **T30 to T34, the extension itself** (nothing exists yet: no manifest, background, content script or popup): T30 MV3 skeleton and badge, T31 prediction while typing, T32 live meter and measured grade, T33 the two tips, T34 popup. Build in this order after T02.
- **T00** (public GitHub repo; this folder is **not a git repository yet**), **T01** (setup on P2/P3 machines), **T03** (ask the organisers for the deadline, pitch length, submission method and demo-video rules), **T50** (dashboard panel "AI on the dataset" from `/api/ml`), **T51** (evaluation), **T52** (calibrate `site_reference` with measured medians), **T53** (README), **T54** (demo video), **T55** (slides), **T56** (fresh-laptop install test).

### Gotchas
- `data/derived/model_names.json`, `model_table.json` and `time_split.json` contain bare `NaN` tokens: Python reads them, JavaScript `JSON.parse` does not. The popup subset (T34) must be sanitised.
- The unseen-model R² printed by notebook 02 is 0.69, while CLAUDE.md quotes 0.70: check before the slides.
- Obsolete v1 files, not yet deleted (ask P1): `notebooks/03_train_classifier.ipynb`, `data/derived/classifier_report.json`, `eval/prompts.jsonl`, `EcoLabel_Team_Playbook.md`.
- Never claim what CLAUDE.md section 9 withdrew ("R² 0.96", "writing costs the same per word", "4 ML models", "4 eco-profiles").
- `jupyter nbconvert --execute` can return exit code 0 in a background wrapper even when a cell failed: check the output and the files.

## 4. The updated dataset (this must be assimilated before the numbers are trusted)

**Problem:** the models in `data/raw/master_environmental_dataset.csv` (82 models, newest GPT-5 family) are older than what people now use in ChatGPT and Claude. P1 will provide an **updated CSV with newer models and a slightly different structure**. Claude Code has **not seen it**, so nothing below about its columns is known.

**Everything derived from the CSV will change.** The CSV feeds notebooks 01 and 02, all of `data/derived/*.json`, `extension/extension_tables.json` (via the sync script), the parity fixtures, many hard-coded numbers in `tests/`, the numbers in CLAUDE.md sections 3 to 4.3, the README, the figures and the slides. It does **not** feed the prompt models (`model.json` comes from WildChat). Examples of values that will move: ChatGPT = Azure / Large = 0.2027 Wh, 0.0689 g CO₂, 0.936 mL per second; grade cut-offs `co2_g = [0.257, 0.704, 1.336, 2.438]`; the site reference (`chatgpt|no_thinking` = GPT-5 minimal, `thinking` = medium, `thinking_extended` = high; Instant Short 0.39 g = B, Thinking Short 2.96 g = E); the thinking-value numbers (Instant keeps math 35 % of Thinking, and so on); the imputer, grouping and greener-finder validation numbers. Grade cut-offs are relative to the dataset's models, so newer models can shift today's grades: that is expected, not a bug, but P1 must approve any change to a public claim, tip wording or demo script.

**Suggested method:**
1. **Back up first** (there is no git yet): copy `data/derived/` to `data/derived_prev/`. Keep the old CSV; put the new one beside it under a different name. Ask P1 for its path and name.
2. **Profile the new CSV** (encoding, shape, columns added / removed / renamed, units, model names and families, date range, duplicate snapshots, missing values, any new reasoning-level or host naming) and write the findings down.
3. **Add one adapter**: a single schema map from new or old columns to the canonical names notebook 02 uses, in one place (a script or the first notebook cell). Look up awkward columns by substring, never by retyping them. **Regression test:** the adapter applied to the OLD CSV must reproduce today's `data/derived/*.json` exactly. Only then run the new CSV.
4. **Extend the model-name parser** (`family`, `reasoning_level`, `host_tag`, `version_tag`, `variant_tag`, `context_tag`, `is_reasoning_model`) to the new names without hand-picked lists. Re-check the unit of analysis (duplicate daily snapshots, benchmark rescales, how many models are active).
5. **Re-validate before trusting:** the footprint formula check (the paper's Eq. 1-2; median ratio to the dataset's own energy was 1.004; if it fails, investigate, do not tune), host and hardware factors for any new hardware, the percentile-average expected seconds, then the imputer, grouping and greener-finder numbers.
6. **Decide the ChatGPT mode mapping with evidence, then confirm with P1** before regenerating anything that changes a claim: which dataset models stand for ChatGPT Instant, Thinking and Thinking-extended today (current ChatGPT is newer than GPT-5; CLAUDE.md section 8 says the measurement only needs time plus host factors). If the new CSV covers Claude models, a `claude` site reference becomes possible: mention it to P1, do not build it unasked.
7. **Regenerate and re-verify**: run notebook 02, `python scripts/sync_extension_data.py`, `python tests/parity/make_fixtures.py`, `node tests/parity/parity.js`, `pytest -q`. Replace hard-coded expected numbers in tests by values read from the derived tables where possible, otherwise update them with a comment saying where the number comes from.
8. **Write `docs/csv_update_report.md`**: old versus new for the key quantities (thresholds, per-second factors, site-reference rows and grades, mode tip savings, thinking value, ML validation numbers), what changed in the schema, and every claim in CLAUDE.md / README / slides that must be updated. Update CLAUDE.md and the Antigravity instruction files from that report, not from memory.

Suggested order: T02 (human, in parallel) and the CSV work first, because the extension reads `extension_tables.json` and all example numbers come from it; then T30 to T34 against the new tables.

## 5. Working agreements
- Work through `TASKS.md` in the order on its "Order for CC" line. Do not start a later task while an earlier one is open unless it is blocked and P1 agrees.
- Report after each task in the CLAUDE.md section 10 format. Say plainly what failed or is unverified; never hedge a verified result and never overstate an unverified one.
- Do not commit or push, and do not delete files P1 has not named. Ask before adding dependencies.
- Numbers come from tables or measurements; a number that cannot be sourced shows "—".

## 6. Environment
Windows 11, PowerShell. Python 3.11.9 in `.venv` (use `.venv\Scripts\python.exe`), Node 24 (parity tests). Set `PYTHONIOENCODING=utf-8` when printing non-ASCII from Python. Hugging Face cache: `HF_HOME=C:/Users/bouha/AppData/Local/Temp/hf` (a short path avoids Windows error 206). `data/raw/*.csv`, `data/external/*.parquet`, `engine/*.db` and the spot-check sheets are git-ignored.

## 7. Commands
```powershell
.venv\Scripts\python.exe -m pytest -q                                  # 243 passed, 2 xfailed
node tests/parity/parity.js                                            # PARITY OK
.venv\Scripts\python.exe scripts/sync_extension_data.py --check        # model.json and tables in sync
.venv\Scripts\python.exe -m uvicorn engine.api:app --port 8000         # http://localhost:8000/dashboard and /docs
.venv\Scripts\python.exe -m jupyter nbconvert --to notebook --execute --inplace notebooks/02_build_tables.ipynb
.venv\Scripts\python.exe -m jupyter nbconvert --to notebook --execute --inplace notebooks/03_train_prompt_models.ipynb
```
Load the extension (once it exists): Chrome, `chrome://extensions`, Developer mode, Load unpacked, `extension/`. Opera GX also loads unpacked Chrome extensions.
