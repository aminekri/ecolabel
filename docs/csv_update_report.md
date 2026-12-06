# EcoLabel — Dataset Update Report (`2026-12-06`)

Documents the migration of EcoLabel's derived tables (`data/derived/*.json`), figures (`docs/figures/*.png`), extension data (`extension/extension_tables.json`), parity fixtures (`tests/parity/expected.json`), and test suite from the original organisers' environmental dataset to the updated Artificial Analysis cumulative dataset.

- **Old CSV (retained):** `data/raw/master_environmental_dataset.csv` (75.3 MB, UTF-8, 59,921 usable rows × 109 columns, 82 models, `2025-09-10`–`2026-11-18`)
- **Old derived tables backup:** `data/derived_prev/` (exact pre-migration snapshot)
- **New CSV:** `data/raw/artificialanalysis_cumulative_this_is_the_new_updated_data.csv` (71.3 MB, UTF-8, 210,997 raw rows × 129 columns, 884 models, 191 dates `2026-05-18`–`2026-12-06`)
- **Adapter & builder:** `scripts/dataset_adapter.py` + `scripts/build_tables.py`
- **Unaffected:** `extension/model.json` (prompt task classifier + answer-length regressor trained on WildChat) and `data/derived/equivalents.json` (real-world equivalence factors from `master_environmental_dataset.csv`, since the new CSV has no equivalence columns).

---

## 1. Schema changes & adapter validation

1. **Raw Artificial Analysis scrape (no environmental/hardware columns):** The new CSV contains latency, pricing, and benchmark columns only — no `Host`, `Hardware`, `Size`, `PUE`, `CIF`, `WUE`, `GPUs Power Draw`, `Mean Combined Energy/Carbon/Water`, or `Equiv.` columns.
   - `scripts/dataset_adapter.py` maps **only** the 6 providers whose datacenter factors are verified in `master_environmental_dataset.csv` (`OpenAI`/`Microsoft Azure` → `Azure`, `Anthropic` → `Anthropic`, `Google`/`Google Vertex`/`Google (AI Studio)` → `Google`, `Amazon Bedrock` → `AWS`, `DeepSeek` → `DeepSeek`, `xAI`/`SpaceXAI` → `xAI`), preferring each model's first-party creator when listed across multiple clouds. Third-party API hosts without verified PUE/CIF/WUE factors (e.g. DeepInfra, Novita, Fireworks, Groq, Together AI) are excluded — **zero host factors were invented**.
   - Physical energy, carbon, and water are computed using Jegham et al. (arXiv:2505.09598) Eq. 1–2 with the verified `host_factors.json` parameters.
2. **Four schema eras coalesced:** Column headers drifted across 4 periods (`May 18–Jul 7`, `Jul 18–Oct 26`, `Oct 27–Nov 3`, `Nov 4–Dec 6`): space variations (`APIProvider` vs `API Provider`), appended benchmark descriptions (`GPQA DiamondScientific reasoning`), and non-ASCII columns (`τ²-Bench Telecom`, `τ³-Banking`) looked up strictly by substring.
3. **Query sizes & ranges:** Only Era 1 contains `medium`/`long`/`extra_long`; Eras 2–4 contain `long` only, and Era 4 (`Nov 4–Dec 6`) reports daily `FirstToken (s)` and `Averagetok/s` without per-day `P5–P95` percentile columns. For Era-4-only models, `seconds_range` uses the P25–P75 interquartile range across daily snapshots in the 30-day window.
4. **Extended model-name parser:** Covers all **381** known-host models with **0 unknown parenthetical tags** (supports `non-reasoning`, `minimal`, `low`, `medium`, `high`, `xhigh`, `max`, `<level> with fallback`, `Low Effort`, quantization/speed tags, and month-year tags; zero hand-picked model lists).
5. **Regression & overlap checks:**
   - **OLD CSV regression:** Running `scripts/dataset_adapter.py` on `master_environmental_dataset.csv` reproduced **8/9** JSON files in `data/derived_prev/` identically (`ml_report.json` matched on every key except unseeded GBM `r2_unseen_models`: `0.68` vs `0.69`).
   - **NEW CSV physical formula cross-check:** Across **7,162** overlapping `(date, model, length)` rows (46 models) shared with `master_environmental_dataset.csv`, computed energy ÷ dataset energy has median **`1.0011`** (IQR `[0.8873, 1.1379]`); on the **6,280** same-host rows, median = **`0.9997`** (IQR `[0.8939, 1.1030]`). Carbon identity (`E × CIF == CO₂`) = **`100.0 %`**.

---

## 2. Old vs New key quantities

### Dataset unit & host per-second factors

| Quantity | Old (`master_environmental_dataset.csv`) | New (`artificialanalysis_cumulative`, 6 verified hosts) |
|---|---|---|
| Date range | `2025-09-10` .. `2026-11-18` (402 dates) | `2026-05-18` .. `2026-12-06` (191 dates) |
| Unique days (deduped) | 230 / 402 (42,400 unique-day rows) | **184 / 191** (**66,219** unique-day canonical rows) |
| Models / active models | 82 total / 65 active | **381** known-host / **136** active (last 30 days) |
| ChatGPT per-second (`Azure`, Large) | `0.2027 Wh` · `0.0689 g CO₂` · `0.936 mL` | **Unchanged** (same verified Jegham et al. host factors) |
| DeepSeek per-second (`DeepSeek`, Large) | `0.2298 Wh` · `0.1379 g CO₂` · `1.600 mL` | **Unchanged** |
| Claude per-second (`Anthropic`, Large) | `0.2063 Wh` · `0.0619 g CO₂` · `1.089 mL` | **Unchanged** |

### Grade thresholds (quintiles across active `(model, length)` pairs)

| Metric | Old (`n = 191` pairs) | New (`n = 408` pairs) | Alt-window robustness (new) |
|---|---|---|---|
| `co2_g` cut-offs (`A\|B\|C\|D\|E`) | `[0.257, 0.704, 1.336, 2.438]` | **`[0.463, 0.939, 1.840, 4.894]`** | `[0.414, 0.907, 1.834, 5.091]` |
| `water_ml` cut-offs (`A\|B\|C\|D\|E`) | `[3.17, 9.36, 19.50, 38.07]` | **`[3.83, 13.02, 28.26, 67.21]`** | `[3.67, 12.82, 27.14, 72.99]` |

> Thresholds shifted upward because 2026 frontier models add `xhigh`/`max` reasoning tiers (40–350 s TTFT). Relative grading shifts ChatGPT Thinking (39.2 s, 2.70 g) from **E** to **D** while keeping `thinking_extended` (`max`, 177.3 s, 12.22 g) at **E**.

### Site reference rows & grades (P1-approved Option A)

| Site \| Mode | Old model (Short / Medium / Long) | New model (Short / Medium / Long) |
|---|---|---|
| `chatgpt\|no_thinking` (Instant) | `GPT-5 (minimal)`: `0.39 g · 5.7 s · B` / `1.11 g · 16.1 s · C` / `1.52 g · 22.1 s · D` | **`GPT-6.1 Terra (non-reasoning)`**: **`0.49 g · 7.1 s · B (B–B)`** / **`1.26 g · 18.3 s · C (C–C)`** / **`1.82 g · 26.3 s · C (C–D)`** |
| `chatgpt\|thinking` | `GPT-5 (medium)`: `2.96 g · 43.0 s · E` / `3.81 g · 55.3 s · E` / `4.96 g · 71.9 s · E` | **`GPT-6.1 Terra (xhigh)`**: **`2.70 g · 39.2 s · D (D–D)`** / **`3.42 g · 49.6 s · D (D–D)`** / **`3.92 g · 56.8 s · D (D–D)`** |
| `chatgpt\|thinking_extended` | `GPT-5 (high)`: `6.25 g · 90.6 s · E` / `7.47 g · 108.4 s · E` / `7.48 g · 108.5 s · E` | **`GPT-6.1 Terra (max)`**: **`12.22 g · 177.3 s · E (E–E)`** / **`12.90 g · 187.2 s · E (E–E)`** / **`13.38 g · 194.2 s · E (E–E)`** |
| `deepseek\|no_thinking` | `DeepSeek V3 (DeepSeek)` | **`DeepSeek V4 Pro 0813 (non-reasoning)`**: `0.90 g · 6.5 s · B` / `2.14 g · 15.5 s · D` / `3.03 g · 22.0 s · D` |
| `deepseek\|thinking` | `DeepSeek V3.2` (`8.5 g · 61.7 s · E` Short) | **`DeepSeek V4 Pro 0813 (high)`**: `8.22 g · 59.6 s · E` / `9.50 g · 68.9 s · E` / `10.36 g · 75.1 s · E` |
| `claude\|no_thinking` | `Claude 4.5 Sonnet` | **`Claude Sonnet 5.5 (low)`**: `0.30 g · 4.9 s · B` / `0.62 g · 10.1 s · B` / `0.85 g · 13.7 s · C` |
| `claude\|thinking` | *(none)* | **`Claude Sonnet 5.5 (high)`**: `0.77 g · 12.5 s · C` / `1.08 g · 17.5 s · C` / `1.31 g · 21.1 s · C` |
| `claude\|thinking_extended` | *(none)* | **`Claude Sonnet 5.5 (xhigh)`**: `1.89 g · 30.5 s · D` / `2.21 g · 35.6 s · D` / `2.43 g · 39.2 s · D` |

### Mode tip savings & time-before-first-word split

| Metric | Old (`GPT-5`) | New (`GPT-6.1 Terra`) |
|---|---|---|
| ChatGPT mode tip, Short | `−87 % CO₂, ~7× faster` (`43.0 → 5.7 s`) | **`−82 % CO₂, ~5× faster`** (`39.2 → 7.1 s`) |
| ChatGPT mode tip, Medium | `−71 % CO₂, ~3× faster` (`55.3 → 16.1 s`) | **`−63 % CO₂, ~2× faster`** (`49.6 → 18.3 s`) |
| ChatGPT mode tip, Extended Short | `−94 % CO₂, ~15× faster` (`90.6 → 5.7 s`) | **`−96 % CO₂, ~24× faster`** (`177.3 → 7.1 s`) |
| Share of time before first word (Medium) | `7 %` (minimal), `64 %` (low), `83 %` (medium), `90 %` (high) | **`12 %`** (non-reasoning), **`15 %`** (low), **`24 %`** (medium), **`44 %`** (high), **`70 %`** (xhigh), **`93 %`** (max) |
| Top vs lowest level CO₂ (Medium) | `GPT-5` 6.8× · `mini` 9.2× · `nano` 13.1× | **`GPT-6.1 Terra` 10.2×** · `GPT-6 Luna` 5.9× · `GPT-6.2 Sol` 6.4× · `GPT-6.2 Astra` 7.4× · `Claude Sonnet 5.5` 26.2× · `Claude Opus 5.5` 24.7× · `DeepSeek V4 Pro 0813` 5.0× |

### Thinking value & ML validation (`ml_report.json`)

Because Artificial Analysis retired `AIME 2025`, `GPQA Diamond`, `LiveCodeBench`, `IFBench`, and `τ²-Bench Telecom` on 2026 frontier models (`<NA>` for GPT-6/6.1/6.2 and Claude 5.5), `thinking_value.json`, `model_table.json`, and `ml_report.json` now use the active 2026 10-benchmark suite (`HLE-Unified`, `CritPt-Unified`, `Terminal-Bench-Unified`, `FrontierCode 2.0`, `SciCode`, `AA-OmniscienceAccuracy`, `AA-LCR`, `AutomationBench-AA`, `Terminal-Bench-Science 0.1`, `GDP.pdf`).

| Component | Old (`master_environmental_dataset.csv`) | New (`artificialanalysis_cumulative`, 2026-12-06) |
|---|---|---|
| **Instant retention vs Thinking** | `GPT-5 (minimal÷medium)`: math 35 % (AIME), long context 34 %, IF 65 %, knowledge 72 %, tools 77 %, science 80 % (GPQA), coding 86 % | **`GPT-6.1 Terra (non-reasoning÷xhigh)`**: HLE **34 %**, science_reasoning **46 %**, CritPt physics/math **55 %**, coding **72 %**, long_context **83 %**, knowledge **85 %** (Omniscience v1.1), agentic_tools **85 %**, document_reasoning **87 %** |
| **Skill imputer (15 % masked MAE)** | `n = 65` (79 missing / 21 models): Iterative+BR **6.47** vs KNN **6.30**, two-way **10.91**, col mean **15.85**; LOO **5.33** vs KNN **6.00**, two-way **10.40** | **`n = 135`** (75 complete, 215 missing / 60 models): Iterative+BR **4.42** / KNN **4.05** vs two-way **8.45**, col mean **13.30**; LOO **3.92** / KNN **3.71** vs two-way **8.12** |
| **Model grouping (k-means)** | `n = 51`: best `k = 2` (sil `0.44`, ARI `1.0` boot); 21/21 reasoning in Thinking-type, 5/30 non-reasoning | **`n = 102`**: best `k = 2` (sil **`0.321`**, boot median ARI **`0.85`**); **46/46 (100 %)** of Thinking-type are reasoning models; **7/7 (100 %)** of non-reasoning models fall in Instant-type alongside 49 fast low/medium-effort variants |
| **Greener-models finder** | Coverage **84.4 %**, median top saving **63.9 %**, estimated **21.2 %** | Coverage **92.2 %** (`945` pairs), median top saving **56.4 %**, estimated **22.8 %** |
| **Honest checks (GBM)** | `R²` random **0.89** vs unseen **0.69**; median error **43 %** vs baseline **52 %** | `R²` random **0.86** vs unseen **0.78** (`66,219` rows, `381` models); median error **37 %** vs baseline **57 %** |

---

## 3. Claims to update across docs, slides, and demo script

1. **`CLAUDE.md` & `.agents/rules/ecolabel-reference.md`:** Updated from this report (Sections 1, 3, 4.3, 4.4).
2. **Demo script & mode tip wording:** Short ChatGPT Thinking → Instant tip now reads **`Switch to Instant: −82 % CO₂, ~5× faster`** (was `−87 % CO₂, ~7× faster`), grade **`D`** → **`B`** (was `E` → `B`); `thinking_extended` (`max`) is **`E`** (`−96 % CO₂, ~24× faster`).
3. **Slides & T50 ("AI on the dataset" panel) & README:**
   - Cite **both** the organisers' dataset (`master_environmental_dataset.csv`, source of verified Jegham et al. datacenter factors and equivalence factors) **and** the 2026-12-06 Artificial Analysis update (`381` known-host models, `136` active, `0.9997` same-host energy validation ratio).
   - Use the updated ML metrics (`4.42` / `3.92` LOO imputer MAE vs `8.45` two-way; `46/46` Thinking-type cluster purity; `92.2 %` greener-finder coverage / `56.4 %` median saving; `R² 0.86` random vs `0.78` unseen / `37 %` error).
   - Update policy evidence citations from `AIME 2025` / `GPQA` to **`CritPt`** (`55 %`), **`HLE`** (`34 %`), **`FrontierCode 2.0 & Terminal-Bench 4.0`** (`72 %`), and **`Omniscience v1.1`** (`85 %`).
   - State honestly that Era-4 (`Nov 4–Dec 6`) latency ranges use the 30-day daily IQR (since per-day `P5–P95` columns were dropped by Artificial Analysis on Nov 4).
